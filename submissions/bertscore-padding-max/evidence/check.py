"""Compare scoring batch sizes with both fixed vectors and two local CPU models."""

import ast
from collections import defaultdict
from hashlib import sha256
from math import sqrt
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

import torch
from torch.nn.utils.rnn import pad_sequence

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["MPLBACKEND"] = "Agg"
torch.set_num_threads(1)
root, mini, distil = map(Path, sys.argv[1:])
master = "19e7f551fe4fa43fdd07b8129ae947015b902b2d"
pr = "549b393d4ea9a312cb9c3e2e44b52a81841d1f2d"


def git(*args):
    return subprocess.check_output(["git", "-C", str(root), *args])


assert git("rev-parse", "HEAD").strip().decode() == master
for name, digest in [
    ("utils.py", "e6126c5697aaa8f075fd30cdf907c38f8892668d20c086d5cd56995216438798"),
    ("score.py", "f75b54e95de81109fd351362db3c29c663ecaf6c94c711fdbbe853e944abeec5"),
]:
    assert sha256((root / "bert_score" / name).read_bytes()).hexdigest() == digest
sys.path.insert(0, str(root.resolve()))
import bert_score as bs  # noqa: E402
from bert_score import utils as u  # noqa: E402

source = git("show", pr + ":bert_score/utils.py")
assert (
    sha256(source).hexdigest()
    == "f26b8b2c60f921ddb5e3f06d818aa41a80269983ea19552c7d52c44e8420c747"
)
fn = next(
    n
    for n in ast.parse(source).body
    if isinstance(n, ast.FunctionDef) and n.name == "greedy_cos_idf"
)
scope = vars(u).copy()
exec(compile(ast.Module(body=[fn], type_ignores=[]), "PR209", "exec"), scope)
rules = {"master": u.greedy_cos_idf, "PR209": scope["greedy_cos_idf"]}


def fmt(xs):
    return " ".join(f"{x:.6f}" for x in xs)


def check(x, want):
    torch.testing.assert_close(x, torch.as_tensor(want, dtype=x.dtype), rtol=0, atol=0.00001)


def provider(bank):
    def encode(batch, *args, **kwargs):
        rows = [bank[s] for s in batch]
        return tuple(pad_sequence(items, batch_first=True) for items in zip(*rows))

    return encode


def fixed(bank, refs, cands, b, rule):
    with (
        patch.object(u, "get_bert_embedding", provider(bank)),
        patch.object(u, "greedy_cos_idf", rule),
    ):
        model = torch.nn.Linear(1, 1)
        return u.bert_cos_score_idf(model, refs, cands, None, None, device="cpu", batch_size=b)[0]


def pack(content):
    n = len(content)
    return (
        torch.tensor([A, *content, A]),
        torch.ones(n + 2, dtype=torch.long),
        torch.tensor([0.0] + [1.0] * n + [0.0]),
    )


A = (1.0, 0.0)
B = (-0.5, sqrt(0.75))
C = (-0.5, -sqrt(0.75))
toy = {"ref": pack([A, B]), "hyp": pack([A, C]), "long": pack([A, A, A])}
print("P R F1 for first pair, raw scores")
for name, rule in rules.items():
    for r, c, b, target in [
        ("long", "long", 1, [0.25] * 3),
        ("long", "long", 2, [0.5] * 3),
        ("long", "ref", 2, [0.5, 0.25, 1 / 3]),
        ("ref", "long", 2, [0.25, 0.5, 1 / 3]),
        ("ref", "ref", 2, [0.25] * 3),
    ]:
        v = fixed(toy, ["ref", r], ["hyp", c], b, rule)
        check(v, target if name == "master" else [0.25] * 3)
        print("toy", name, b, r, c, fmt(v))
    check(fixed(toy, ["ref", "long"], ["ref", "long"], 2, rule), [1.0] * 3)
    print("toy", name, "identical, padded", fmt([1.0] * 3))

samples = (
    "A dog sleeps.",
    "The cat is here.",
    "My cup is empty.",
    "Close the door.",
    "I love you.",
    "Try again.",
    "Music",
    "Birds fly.",
    "Heavy rain",
    "cloud",
    "April",
    "quiet",
    "green",
    "red",
    "one",
    "zero",
    "two",
    "Data",
    "Yes",
    "No",
    "He reads.",
    "A new road",
    "Turn left",
    "Sunset",
    "Thank you.",
    "Is it cold?",
    "Call me",
    "Play chess",
    "Good morning",
    "The train left",
    "apple",
    "three",
    "city",
    "nothing",
    "car",
)
ref, cand = "A dog sleeps.", "Thank you."
long = "A family of five are having dinner in the garden."
refs, cands = [ref, long], [cand, long]
for label, path, layers, digest in [
    ("MiniLM", mini, 6, "53aa51172d142c89d9012cce15ae4d6cc0ca6895895114379cacb4fab128d9db"),
    ("DistilBERT", distil, 5, "5e3f1108e3cb34ee048634875d8482665b65ac713291a7e32396fb18f6ff0063"),
]:
    assert sha256((path / "model.safetensors").read_bytes()).hexdigest() == digest
    tok = u.get_tokenizer(str(path), False)
    mod = u.get_model(str(path), layers)
    weights = defaultdict(lambda: 1.0)
    weights[tok.sep_token_id] = weights[tok.cls_token_id] = 0.0
    emb, masks, idfs = u.get_bert_embedding(samples, mod, tok, weights, device="cpu")
    norm = torch.nn.functional.normalize(emb, dim=-1)
    hits = []
    for i, r in enumerate(samples):
        for j, c in enumerate(samples):
            sim = norm[j, : masks[j].sum()] @ norm[i, : masks[i].sum()].T
            p = sim[1:-1].amax(1)
            rec = sim[:, 1:-1].amax(0)
            if min(p.min(), rec.min()) < -0.001 and min(p.mean(), rec.mean()) > 0.04:
                hits.append((round(float(p.mean() - p.clamp(min=0).mean()), 5), r, c))
    print(
        label,
        "selected by exploratory filter",
        len(hits),
        "/",
        len(samples) ** 2,
        "first:",
        min(hits, default=None),
    )
    texts = [ref, cand, long]
    bank = {}
    for text in texts:
        em, mask, w = u.get_bert_embedding([text], mod, tok, weights, device="cpu")
        bank[text] = (em[0], mask[0], w[0])
    x, y = [torch.nn.functional.normalize(bank[k][0], dim=-1) for k in (cand, ref)]
    s = x @ y.T
    print(label, "target P maxima", fmt(s[1:-1].amax(1)), "R maxima", fmt(s[:, 1:-1].amax(0)))
    print(label, "first content token vs all reference positions", fmt(s[1]))
    for name, rule in rules.items():
        vals = []
        for b in (1, 2):
            frozen = fixed(bank, refs, cands, b, rule)
            with patch.object(u, "greedy_cos_idf", rule):
                raw = bs.score(
                    cands,
                    refs,
                    model_type=str(path),
                    num_layers=layers,
                    device="cpu",
                    batch_size=b,
                    idf=False,
                    rescale_with_baseline=False,
                )
            full = torch.stack(raw)[:, 0]
            check(full, frozen)
            print(label, name, b, "fixed", fmt(frozen), "full", fmt(full))
            vals.append(frozen)
        if label == "MiniLM" and name == "master":
            check(vals[1] - vals[0], [0.02013333, 0.0, 0.018280])
        else:
            check(vals[1], vals[0])
