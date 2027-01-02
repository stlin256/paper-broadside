"""Right padding in xfactlab/orpo. The data pass emits counts, never text.
The optimization pass uses a small causal model and constructed token IDs.
No pretrained model weights, training data in the model, or tracking service.
"""
import argparse
import ast
from collections import Counter
import copy
from hashlib import sha256
import json
import math
import os
from pathlib import Path
from types import SimpleNamespace
from typing import List, Union, Dict
from urllib.request import urlopen

import torch
from torch import nn
from torch.nn import functional as F

REV = "208d2d648068e700cbb1ae0e8320b1dc99b014ec"
ROOT = "https://raw.githubusercontent.com/xfactlab/orpo/" + REV + "/"
TOK = "https://huggingface.co/mistralai/Mistral-7B-v0.1/resolve/27d67f1b5f57dc0953326b2601d68371d40ea8da/"
DATA = "https://huggingface.co/datasets/argilla/ultrafeedback-binarized-preferences-cleaned/resolve/770076f077c4c5e298498fa32f804857f46d5134/data/train-00000-of-00001.parquet"
SOURCES = {
    "orpo_trainer.py": (ROOT + "src/orpo_trainer.py",
                        "c39791faba8ae2f8fcd1db870c82c56ad30cb4c7a3beaea157247bff3bdd765b"),
    "main.py": (ROOT + "main.py",
                "d68207bc60c2970a82dcf1c65152c7e89c56552449663fe9d66e4587fcc466cd"),
    "beta.sh": (ROOT + "scripts/run_mistral_orpo_beta.sh",
                "f04070521a95cc1d1ae7b32e37b8b51e5065e0ba56a5958e0a71f621a402bf0f"),
    "tokenizer/tokenizer.json": (TOK + "tokenizer.json",
                                 "11c08db21487c885d8c792180f0be237f6a261b89a46f128a6a80a3aa4bd1720"),
    "tokenizer/tokenizer_config.json": (TOK + "tokenizer_config.json",
                                        "ddb008229511e51607002ffe28925001c4a9ca4177dc4de3a655d085cc610b99"),
    "tokenizer/special_tokens_map.json": (TOK + "special_tokens_map.json",
                                          "6fa06efa2785e450051989a6f8fb4416b10149ded485ddd3f127a40734f5cfd0"),
    "train.parquet": (DATA, "27dc59041d73654aecfa7685b6f839a0bbb2014d640ee92eefa047b262d1f1ca"),
}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def obtain(cache, name, offline):
    url, digest = SOURCES[name]
    path = cache / name
    if path.exists():
        raw = path.read_bytes()
    else:
        check(not offline, f"Missing {name} in offline mode")
        with urlopen(url, timeout=240) as response:
            raw = response.read()
    check(sha256(raw).hexdigest() == digest, f"Wrong digest for {name}")
    if not path.exists():
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(raw)
    return path


def methods(path, cls):
    target = next(n for n in ast.parse(path.read_text(encoding="utf-8")).body
                  if isinstance(n, ast.ClassDef) and n.name == cls)
    return {n.name: n for n in target.body if isinstance(n, ast.FunctionDef)}


def run(nodes, scope):
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "pinned_ORPO", "exec"), scope)


def profile_data(cache, offline, path):
    import pyarrow.parquet as pq
    from transformers import AutoTokenizer

    files = {k: obtain(cache, k, offline) for k in SOURCES if k != "orpo_trainer.py"}
    shell = files["beta.sh"].read_text(encoding="utf-8")
    check(all(s in shell for s in ("--alpha 0.1", "--response_max_length 2048",
                                   "--prompt_max_length 1792")), "Launcher changed")
    funcs = methods(files["main.py"], "ORPO")
    tok = AutoTokenizer.from_pretrained(str(cache / "tokenizer"), local_files_only=True,
                                       trust_remote_code=False, use_fast=True)
    check(tok.is_fast and tok.chat_template is None, "Use clean base tokenizer files")
    obj = SimpleNamespace(tokenizer=tok, args=SimpleNamespace(response_max_length=2048,
                                                             prompt_max_length=1792))
    scope = dict(self=obj, Union=Union, Dict=Dict, List=List, print=lambda *args: None)
    # Original fallback template, PAD id, padding side and both preprocessing functions.
    setup = [n for n in funcs["__init__"].body if n.lineno in (29, 34, 35)]
    check(len(setup) == 3, "Setup mismatch")
    run(setup + [funcs["preprocess_dataset"], funcs["filter_dataset"]], scope)
    check(tok.padding_side == "right" and tok.pad_token_id == tok.eos_token_id == 2,
          "Right padding and shared ID required")
    counts = Counter()
    sides = {"positive": Counter(), "negative": Counter()}
    table = pq.ParquetFile(files["train.parquet"])
    check(not ({"instruction", "question"} & set(table.schema_arrow.names)), "Wrong branch")
    probe = template_probe(obj, scope["preprocess_dataset"], path)
    for ix, page in enumerate(table.iter_batches(batch_size=64, columns=["chosen", "rejected"])):
        batch = page.to_pydict()
        keep = []
        for j, (a, b) in enumerate(zip(batch["chosen"], batch["rejected"])):
            counts["rows"] += 1
            if not scope["filter_dataset"](obj, {"chosen": a, "rejected": b}):
                continue
            keep.append(j)
            counts["same_context"] += int(a[:-1] == b[:-1])
        if not keep:
            continue
        counts["kept"] += len(keep)
        selected = {k: [arr[j] for j in keep] for k, arr in batch.items()}
        encoded = scope["preprocess_dataset"](obj, selected)
        prompt = encoded["attention_mask"]
        check((prompt[:, 1:] <= prompt[:, :-1]).all(), "Interior prompt padding")
        pair_ok = torch.ones(len(keep), dtype=torch.bool)
        pair_pad = pair_ok.clone()
        pair_full = pair_ok.clone()
        for side, out in sides.items():
            valid = encoded[side + "_attention_mask"]
            ids = encoded[side + "_input_ids"]
            ok = (prompt <= valid).all(1) & ((ids == encoded["input_ids"]) | ~prompt.bool()).all(1)
            length = valid.sum(1)
            pad = length < valid.size(1)
            last = ids.gather(1, (length-1)[:, None]).flatten()
            prev = ids.gather(1, (length-2)[:, None]).flatten()
            check((valid[:, 1:] <= valid[:, :-1]).all(), "Interior branch padding")
            old = valid[:, :-1] - prompt[:, 1:]
            shifted = valid[:, 1:] - prompt[:, 1:]
            check(torch.equal((old-shifted).sum(1), pad.long()), "Not a single right boundary")
            check((ids[valid == 0] == tok.pad_token_id).all(), "Unexpected padding ID")
            positive_len = shifted.sum(1) > 0
            usable = ok & positive_len
            out.update(prefix_match=int(ok.sum()), nonempty=int(positive_len.sum()),
                       aligned_nonempty=int(usable.sum()), padded=int(pad.sum()),
                       aligned_padded=int((usable & pad).sum()),
                       aligned_full=int((usable & ~pad).sum()),
                       aligned_padded_ends_eos=int((usable & pad & (last == tok.eos_token_id)).sum()),
                       aligned_padded_ends_2_13=int((usable & pad & (prev == 2) & (last == 13)).sum()))
            pair_ok &= usable
            pair_pad &= pad
            pair_full &= ~pad
        counts.update(both_aligned=int(pair_ok.sum()),
                      both_aligned_both_padded=int((pair_ok & pair_pad).sum()),
                      both_aligned_one_padded=int((pair_ok & ~(pair_pad | pair_full)).sum()),
                      both_aligned_neither_padded=int((pair_ok & pair_full).sum()))
        if ix % 100 == 0:
            print("Rows processed:", counts["rows"], flush=True)
    check(counts["rows"] == table.metadata.num_rows, "Row count")
    return dict(rows=dict(counts), sides={s: dict(c) for s, c in sides.items()}), probe


class PrefixTable(nn.Module):
    """One trainable row of five logits per prefix in the constructed example."""
    def __init__(self):
        super().__init__()
        dist = [[0.2] * 5, [0.6, 0.3, 1/30, 1/30, 1/30]]
        for mass in (0.8, 0.8, 0.05, 0.8):
            rest = (1.0-mass)/4
            dist.append([rest, rest, mass, rest, rest])
        self.table = nn.Parameter(torch.tensor(dist, dtype=torch.float64).log())

    def forward(self, x):
        # x starts with 3,4. Only select a branch after the first answer token.
        rows = [self.table[0].unsqueeze(0), self.table[1].unsqueeze(0)]
        rows.extend([self.table[2+x[:, 2]], self.table[4+x[:, 2]]])
        return torch.stack(rows + [rows[-1]]*(x.shape[1]-4), dim=1)


class SmallGRU(nn.Module):
    def __init__(self, vocab=5):
        super().__init__()
        self.emb = nn.Embedding(vocab, 8)
        self.cell = nn.GRUCell(8, 12)
        self.out = nn.Linear(12, vocab)

    def forward(self, x):
        state, rows = None, []
        for token in x.unbind(1):
            state = self.cell(self.emb(token), state)
            rows.append(self.out(state))
        return torch.stack(rows, dim=1)


class LM(nn.Module):
    def __init__(self, net):
        super().__init__()
        self.net = net
        self.calls = []

    def forward(self, input_ids, attention_mask, labels, output_hidden_states):
        # Causal network, no left padding. The upstream masks determine which
        # logits are supervised. Right padding cannot change preceding states.
        logits = self.net(input_ids)
        logits.retain_grad()
        self.calls.append(logits)
        nll = F.cross_entropy(logits[:, :-1, :].transpose(1, 2), labels[:, 1:],
                              ignore_index=-100)
        return SimpleNamespace(loss=nll, logits=logits)


def trainer(path, shifted):
    funcs = methods(path, "ORPOTrainer")
    logs = {}
    scope = dict(torch=torch, wandb=SimpleNamespace(log=logs.update))
    if shifted:
        # Change only the left slice of the subtraction at source line 33.
        mask = funcs["compute_logps"].body[0]
        before = "chosen_attention_mask[:, :-1] - prompt_attention_mask[:, 1:]"
        check(mask.lineno == 33 and ast.unparse(mask.value) == before, "Unexpected mask")
        mask.value.left.slice.elts[1] = copy.deepcopy(mask.value.right.slice.elts[1])
    run([funcs["compute_loss"], funcs["compute_logps"]], scope)
    obj = SimpleNamespace(alpha=0.1, pad=2, disable_prompt_loss=False, label_smoother=None)
    obj.compute_logps = scope["compute_logps"].__get__(obj)
    return obj, scope["compute_loss"], logs


def example(pads):
    x = dict(attention_mask=torch.tensor([[1, 1, 0, 0]+[0]*pads]))
    for side, token in (("positive", 0), ("negative", 1)):
        x[side+"_input_ids"] = torch.tensor([[3, 4, token, 2]+[2]*pads])
        x[side+"_attention_mask"] = torch.tensor([[1, 1, 1, 1]+[0]*pads])
    return x


def step(base, runner, pads, shifted):
    obj, compute, logs = runner
    model = LM(copy.deepcopy(base))
    x = example(pads)
    total, positive = compute(obj, model, x, return_outputs=True)
    total.backward()
    neg, pos = model.calls
    check(torch.equal(neg[:, :2], pos[:, :2]), "Unequal shared prefix")
    mask = x["positive_attention_mask"][:, (1 if shifted else 0):(None if shifted else -1)]
    mask = mask - x["attention_mask"][:, 1:]
    target_indices = [1, 2] + ([3] if pads and not shifted else [])
    checked = []
    for logit, side in ((pos, "positive"), (neg, "negative")):
        ids = x[side+"_input_ids"][0]
        values = [logit[0, j].detach().log_softmax(-1)[ids[j+1]].item() for j in target_indices]
        expected = sum(values) / len(values)
        name = side.capitalize() + " Geometric Mean"
        check(abs(expected-logs[name]) < 1e-12, "Unexpected log mean")
        checked.append(math.exp(expected))
    gp, gn = checked
    z = math.log(gp/(1-gp)) - math.log(gn/(1-gn))
    check(abs(z-logs["Log Odds"]) < 1e-12, "Unexpected log odds")
    nll = positive.loss.item()
    exact = nll + obj.alpha*math.log1p(math.exp(-z))
    check(torch.tensor(exact, dtype=torch.float64).bfloat16().item() == total.item(),
          "Final scalar mismatch")
    with torch.no_grad():
        grad = torch.cat([p.grad.flatten() for p in model.parameters()])
        before = pos[0, 1].softmax(-1)[:2].tolist()
        for p in model.parameters():
            p.add_(p.grad, alpha=-0.1)
        after = model.net(x["positive_input_ids"])[0, 1].softmax(-1)[:2].tolist()
        # Index 3 predicts index 4, if present. With no pad it is unused.
        boundary_grad = [t.grad[0, 3, 2].item() for t in (pos, neg)]
    check((boundary_grad[0] < 0 < boundary_grad[1]) if pads and not shifted
          else boundary_grad == [0., 0.], "Unexpected boundary gradient")
    record = dict(mask="".join(map(str, mask[0].tolist())), pos_geom=gp, neg_geom=gn,
                  log_odds=z, nll=nll, loss=total.item(), loss_before_cast=exact,
                  first_before=before, first_after=after, pad_grad=boundary_grad)
    return record, grad


def experiments(path):
    runners = [trainer(path, shifted) for shifted in (False, True)]
    rows, pairs = [], []
    for name, seeds in (("table", range(1)), ("gru", range(5))):
        for seed in seeds:
            torch.manual_seed(seed)
            network = PrefixTable() if name == "table" else SmallGRU().double()
            gradients = {}
            for pads in (0, 1, 4):
                observations = []
                for i, mode in enumerate(("original", "shifted")):
                    result, grad = step(network, runners[i], pads, bool(i))
                    gradients[mode, pads] = grad
                    rows.append(dict(model=name, seed=seed, pads=pads, mode=mode, **result))
                    observations.append(result)
                a, b = observations
                check(a["nll"] == b["nll"] and a["first_before"] == b["first_before"],
                      "Non-mask difference")
                g, h = gradients["original", pads], gradients["shifted", pads]
                delta = (g-h).norm().item()
                delta_first = a["first_after"][0] - b["first_after"][0]
                pairs.append(dict(model=name, seed=seed, pads=pads, gradient_l2=delta,
                                  first_positive_delta=delta_first,
                                  order_flipped=(a["log_odds"] * b["log_odds"] < 0)))
                if not pads:
                    check(a == b and torch.equal(g, h), "No-pad control failed")
                if pads == 4:
                    for mode in ("original", "shifted"):
                        torch.testing.assert_close(gradients[mode, 1], gradients[mode, 4],
                                                   rtol=0, atol=1e-12)
                torch.testing.assert_close(h, gradients["shifted", 0], rtol=0, atol=1e-12)
                pairs[-1]["shifted_vs_unpadded_max"] = (h-gradients["shifted", 0]).abs().max().item()
                if pads == 4:
                    pairs[-1]["four_vs_one_max"] = max(
                        (gradients[m, 4]-gradients[m, 1]).abs().max().item()
                        for m in ("original", "shifted"))
    return rows, pairs


def template_probe(obj, preprocess, path):
    """One invented chat through the original template. No corpus text here."""
    def chat(letter):
        return [{"role": "user", "content": "Pick one."},
                {"role": "assistant", "content": letter}]

    batch = preprocess(obj, {"chosen": [chat("A")], "rejected": [chat("B")]})
    p = int(batch["attention_mask"].sum())
    n = int(batch["positive_attention_mask"].sum())
    check((p, n) == (20, 23) and int(batch["negative_attention_mask"].sum()) == n,
          "Unexpected template lengths")
    check(obj.tokenizer.decode([13]) == "\n", "Expected newline")
    # Keep just the first right pad. Future positions cannot affect earlier
    # logits in this causal model. No change to the original active positions.
    x = {k: v[:, :n+1] for k, v in batch.items()}
    for s in ("positive", "negative"):
        ids = x[s + "_input_ids"][0]
        check(torch.equal(ids[:p], x["input_ids"][0, :p]), "Prompt mismatch")
        check(ids[-3:].tolist() == [2, 13, 2], "Unexpected suffix")
    torch.manual_seed(0)
    base = SmallGRU(len(obj.tokenizer)).double()
    token = int(x["positive_input_ids"][0, p])
    records, grads = {}, []
    for shifted, key in enumerate(("original", "shifted")):
        runner, compute, logs = trainer(path, shifted)
        model = LM(copy.deepcopy(base))
        total, pos = compute(runner, model, x, return_outputs=True)
        total.backward()
        ng, pg = model.calls
        boundary = [t.grad[0, n-1, 2].item() for t in (pg, ng)]
        check(boundary == [0., 0.] if shifted else boundary[0] < 0 < boundary[1],
              "Wrong gradient at newline")
        with torch.no_grad():
            grads.append(torch.cat([v.grad.flatten() for v in model.parameters()]))
            for v in model.parameters():
                v.add_(v.grad, alpha=-0.1)
            after = model.net(x["positive_input_ids"])[0, p-1].softmax(-1)[token]
        records[key] = dict(nll=pos.loss.item(), pad_grad=boundary, log_odds=logs["Log Odds"],
                            first_after=after.item())
    check(records["original"]["nll"] == records["shifted"]["nll"], "NLL changed")
    return dict(prompt_length=p, active_length=n, suffix_with_pad=[2, 13, 2],
                gradient_l2=(grads[0]-grads[1]).norm().item(), **records)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cache", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--offline", action="store_true")
    p.add_argument("--toy-only", action="store_true", help="Skip the separate corpus pass")
    args = p.parse_args()
    os.environ["HF_HUB_OFFLINE"] = "1"
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    path = obtain(args.cache, "orpo_trainer.py", args.offline)
    rows, pairs = experiments(path)
    output = dict(toy=rows, pairs=pairs)
    if not args.toy_only:
        output["data"], output["template_probe"] = profile_data(args.cache, args.offline, path)
    output["sources"] = {k: dict(url=u, sha256=d) for k, (u, d) in SOURCES.items()
                         if not args.toy_only or k == "orpo_trainer.py"}
    raw = (json.dumps(output, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(raw)
    print(sha256(raw).hexdigest())


if __name__ == "__main__":
    main()
