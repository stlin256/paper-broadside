"""Run the fixed v2 scoring program on local files and one-site readout controls.

No downloads or API calls. Requires the packages listed in the evidence guide.
The source and data are separately obtained by the reader. Only hash-checked
modules are staged. Use a clean environment and inspect them before running.
"""
import argparse
import contextlib
import csv
import glob
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
from unittest.mock import patch

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
MANIFEST = "3ab113065437238c500b0d8377c58f4e218ce5783648b522541322fad1f69f9c"
BASE = "o3-mini-2025-01-31"
JUDGES = {1: "gemini-2.5", 2: "gpt-4.1"}
ROOT = "data/arena-hard-v2.0/"
STYLE = ["token_len", "header_count", "list_count", "bold_count"]
LABEL = {"A>>B": 2, "B<<A": 2, "A>B": 1, "B<A": 1, "A=B": 0, "B=A": 0,
         "A<B": -1, "B>A": -1, "B>>A": -2, "A<<B": -2, None: 9}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def manifest():
    txt = (HERE / "v2.sha256").read_bytes()
    if digest(txt) != MANIFEST:
        raise ValueError("wrong manifest")
    return {name: h for h, name in (line.split("  ") for line in txt.decode().splitlines())}


def checked(root, prefix, name, pins):
    path = root / name
    with path.open("rb") as f:
        got = hashlib.file_digest(f, "sha256").hexdigest()
    if got != pins[prefix + "/" + name]:
        raise ValueError("wrong input: " + name)
    return path


def verified_data(root, prefix, pins, judge):
    order = []
    for key in pins:
        if key.startswith(prefix + "/" + ROOT):
            name = key.split("/", 1)[1]
            if "model_judgment/" in name and "/" + judge + "/" not in name:
                continue
            checked(root, prefix, name, pins)
            if name.endswith(".jsonl") and name != ROOT + "question.jsonl":
                order.append(name)
    return order


def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        for line in f:
            yield json.loads(line)


def board(repo, jid, pins):
    text = checked(repo, "arena", "README.md", pins).read_text().splitlines()
    off = {1: 40, 2: 73}[jid]
    issued = {}
    for i, line in enumerate(text[off:off+28]):
        n, name, value, *_ = line.split()
        assert int(n) == i and name not in issued
        issued[name] = float(value)
    return issued


def emit(path, header, rows):
    with path.open("x", encoding="ascii", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header.split())
        w.writerows(rows)


def extract(root, order, judge, names):
    # q is the ordinal among the 500 hard questions, never an upstream UID.
    questions = [r["uid"] for r in read_jsonl(root / ROOT / "question.jsonl")
                 if r["category"] == "hard_prompt"]
    q = {uid: i for i, uid in enumerate(questions, 1)}
    assert len(q) == len(questions) == 500
    answers, texts, pairs, seen = {}, {}, [], set()
    for name in order:
        if "model_answer/" not in name:
            continue
        models = set()
        for rec in read_jsonl(root / name):
            models.add(rec["model"])
            md = rec["metadata"]
            assert list(md) == STYLE
            if rec["uid"] in q:
                key = rec["model"], q[rec["uid"]]
                assert key not in answers
                texts[key] = rec["messages"][-1]["content"]["answer"]
                answers[key] = [v if type(v) is int else sum(v.values()) for v in md.values()]
        assert len(models) == 1
    for name in order:
        if "model_judgment/" not in name:
            continue
        mids = set()
        for rec in read_jsonl(root / name):
            u = rec["uid"]
            assert (rec["category"] == "hard_prompt") == (u in q)
            if u not in q:
                continue
            assert rec["judge"] == judge and rec["baseline"] == BASE
            model = rec["model"]
            mid = names.index(model.split("/")[-1]) + 1
            mids.add(mid)
            assert (mid, q[u]) not in seen
            seen.add((mid, q[u]))
            ab, ba = (LABEL[g["score"] if g else None] for g in rec["games"])
            for j, game in enumerate(rec["games"]):
                if not game:
                    continue
                prompt = game["prompt"][-1]["content"]
                for side, key in zip("AB", (BASE, model) if not j else (model, BASE)):
                    pattern = "<|The {} of Assistant " + side + "'s Answer|>"
                    part = prompt.split(pattern.format("Start") + "\n", 1)[1]
                    assert part.split("\n" + pattern.format("End"), 1)[0] == texts[key, q[u]]
            pairs.append([mid, q[u], ab, ba, *answers[model, q[u]], *answers[BASE, q[u]]])
        assert len(mids) == 1
    for mid in sorted({r[0] for r in pairs}):
        for i in range(1, 501):
            if (mid, i) not in seen:
                # Missing record, different from a null result (9).
                pairs.append([mid, i, 8, 8] + [0] * 8)
    return pairs


def expand(pairs):
    for mid, q, ab, ba, *md in pairs:
        if max(ab, ba) >= 8:
            continue
        for s in (ba, -ab):
            for _ in range(3 if abs(s) == 2 else 1):
                yield mid, q, float(s > 0) if s else 0.5, *md


def staged(directory, repo, pins, mode, proposal):
    # The first run uses the exact original bytes. No repository file is edited.
    for name in ("show_result.py", "utils/math_utils.py", "utils/judge_utils.py"):
        use_pr = mode == "proposal" and name == "utils/math_utils.py"
        src = checked(proposal if use_pr else repo, "proposal" if use_pr else "arena", name, pins)
        raw = src.read_bytes()
        target = directory / name
        target.parent.mkdir(exist_ok=True)
        if name == "show_result.py" and mode in ("zero", "refit"):
            if mode == "zero":
                # Only change how a fitted row is read, never the fit or the draws.
                old = b"_coefs = coefs[:, :-num_features]"
                new = old + b""".clone()
    zmean = final_feature_tensor.mean(0) / final_feature_tensor.std(0)
    b = unique_models.index(JUDGE_SETTINGS[category]["baseline"])
    _coefs[:, b] += coefs[:, -num_features:] @ zmean"""
            else:
                old = b"final_feature_tensor - torch.mean(final_feature_tensor, axis=0)"
                new = b"final_feature_tensor"
            if raw.count(old) != 1:
                raise ValueError("source mismatch")
            raw = raw.replace(old, new)
        target.write_bytes(raw)


def execute(root, order, directory, judge, seed, native):
    seen = {}
    normal_glob = glob.glob

    def listing(pattern, *args, **kwargs):
        got = normal_glob(pattern, *args, **kwargs)
        if not pattern.startswith(ROOT):
            return got
        expected = [p for p in order if os.path.dirname(p) == os.path.dirname(pattern)]
        if sorted(expected) != sorted(got):
            raise ValueError("extra or missing files")
        if native and got != expected:
            raise ValueError("filesystem enumeration differs, omit --native")
        return got if got == expected else expected

    # A return-event observer. No tensors or local variables of the upstream fit are modified.
    def observe(frame, event, result):
        if event != "return":
            return
        code = frame.f_code
        if code.co_name == "bootstrap_pairwise_model" and result is not None:
            loc = frame.f_locals
            seen["draws"] = loc["boot_idxs"]
        if code.co_name == "print_leaderboard_with_style_features":
            loc = frame.f_locals
            for field in ("coefs", "unique_models", "table", "_leaderboard",
                          "final_feature_tensor", "normalized_feature_tensor", "outcomes",
                          "model_feature_tensor", "baseline_feature_tensor", "all_features"):
                if field in loc:
                    seen[field] = loc[field]

    saved_path, saved_dir, saved_args = sys.path[:], os.getcwd(), sys.argv
    capture = io.StringIO()
    np.random.seed(seed)
    torch.manual_seed(seed)
    try:
        os.chdir(root)
        paths = [ROOT + "model_answer/*.jsonl", ROOT + "model_judgment/" + judge + "/*.jsonl"]
        for pattern in paths:
            listing(pattern)
        sys.path.insert(0, str(directory))
        sys.argv = ["show_result.py", "--judge-names", judge, "--control-features", "markdown", "length"]
        with contextlib.ExitStack() as stack:
            if not native:
                stack.enter_context(patch.object(glob, "glob", listing))
            stack.enter_context(contextlib.redirect_stdout(capture))
            stack.enter_context(contextlib.redirect_stderr(io.StringIO()))
            sys.setprofile(observe)
            runpy.run_path(str(directory / "show_result.py"), run_name="__main__")
    finally:
        sys.setprofile(None)
        sys.path[:], sys.argv = saved_path, saved_args
        os.chdir(saved_dir)
        # Force a fresh import when switching from the release to the proposal.
        for key in ("utils", "utils.math_utils", "utils.judge_utils"):
            sys.modules.pop(key, None)
    seen["stdout"] = capture.getvalue()
    return seen


def unpack(res, names, seed, pairs):
    model = res["unique_models"]
    assert sorted(model) == model and len(model) == len(pairs)//500 + 1 and BASE in model
    ids = [names.index(m)+1 for m in model]
    expanded = np.asarray(list(expand(pairs)))
    n = len(expanded)
    assert np.array_equal(res["draws"], np.random.RandomState(seed).randint(n, size=(100, n)))
    assert np.array_equal(res["outcomes"].numpy(), expanded[:, 2])
    md = np.column_stack([res[k + "_feature_tensor"].numpy() for k in ("model", "baseline")])
    assert np.array_equal(md, expanded[:, 3:])
    onehot = res["all_features"][:, :-4].numpy()
    assert np.array_equal(np.asarray(ids)[onehot.argmax(1)], expanded[:, 0])
    assert (onehot[:, model.index(BASE)] == -1).all() and (abs(onehot).sum(1) == 2).all()
    d = res["final_feature_tensor"]
    mu, sd = d.mean(0), d.std(0)
    assert (sd > 0).all()
    return ids, n, mu, sd


def values(z):
    return z["table"].quantile(.5).to_numpy() * 100


def fit_diagnostics(z):
    coefs = z["coefs"].double()
    x = z["all_features"].double()
    y = z["outcomes"].double()
    out = []
    for i, (idx, c) in enumerate(zip(z["draws"], coefs), 1):
        margin = x @ c
        w = torch.bincount(torch.as_tensor(idx), minlength=len(y)).double()
        grad = x.T @ ((margin.sigmoid() - y) * w)
        loss = torch.nn.functional.binary_cross_entropy_with_logits(margin, y, weight=w, reduction="sum")
        out.append([i, loss.item(), grad.abs().max().item()])
    return out


def check_and_save(folder, runs, names, issued, pairs, seed):
    z = runs["original"]
    fixed = runs["zero"]
    ids, n, mu, sd = unpack(z, names, seed, pairs)
    model = z["unique_models"]
    bi = model.index(BASE)
    assert torch.equal(z["coefs"], fixed["coefs"])
    for run in runs.values():
        assert model == run["unique_models"] and np.array_equal(z["draws"], run["draws"])
        assert torch.equal(z["outcomes"], run["outcomes"])
        assert torch.equal(z["final_feature_tensor"], run["final_feature_tensor"])
        assert torch.equal(z["all_features"][:, :-4], run["all_features"][:, :-4])
    assert torch.equal(z["all_features"], fixed["all_features"])
    params = z["coefs"]
    shift = -(params[:, -4:] @ (mu / sd))
    centered = params[:, :-4] - params[:, bi:bi+1]
    counter = centered + shift[:, None]
    counter[:, bi] = 0.
    for run, logits in ((z, centered), (fixed, counter)):
        error = abs(logits.double().sigmoid().numpy() - run["table"].to_numpy()).max()
        assert error < 2e-7
    print("pairs, used, expanded", len(pairs), sum(max(r[2:4]) < 8 for r in pairs), n)
    print("identical coefficients & draw indices; mean delta (log odds)", float(shift.mean()))
    print("SHA256 of 100 x N int64 little-endian indices", digest(z["draws"].astype("<i8").tobytes()))
    for i, start in enumerate(range(0, len(pairs), 3500), 1):
        emit(folder / f"pairs{i:02d}.csv", "model q first second length header list bold bl bh bt bb",
             pairs[start:start+3500])
    emit(folder / "moments.csv", "rows m1 m2 m3 m4 s1 s2 s3 s4", [[n, *mu.tolist(), *sd.tolist()]])
    cols = "draw " + " ".join("b"+str(i) for i in ids) + " g1 g2 g3 g4"
    emit(folder / "fits.csv", cols, ([i, *c] for i, c in enumerate(params.tolist(), 1)))
    out = [[j, issued[m]] for m, j in zip(model, ids)]
    header = "model published"
    for key in ("original", "zero"):
        run = runs[key]
        printed = run["_leaderboard"].set_index("Model")["Scores (%)"].to_dict()
        assert all(printed[m] == round(p, 1) for m, p in zip(model, values(run)))
        for i, m in enumerate(model):
            p = run["table"][m]
            out[i].extend([float(p.quantile(t))*100 for t in (.05, .5, .95)])
            out[i].extend([printed[m], 1 + sum(s > printed[m] for s in printed.values()),
                           1 + sum(s > printed[m] and k != BASE for k, s in printed.items())
                           if m != BASE else 0])
        header += " " + " ".join(key+"_"+c for c in ["p05","p50","p95","print","rank","candidate"])
    emit(folder / "scores.csv", header, out)
    diags = fit_diagnostics(z)
    head = "draw loss grad"
    extra = [[i] for i in ids]
    names_ex = "model"
    for key in ("refit", "proposal"):
        if key not in runs:
            continue
        run = runs[key]
        other = run["coefs"].double()
        d = other[:, :-4] - other[:, bi:bi+1]
        if key == "proposal":
            d -= (other[:, -4:] @ (mu / sd).double())[:, None]
            d[:, bi] = 0.
        else:
            assert torch.equal(run["all_features"][:, -4:], z["final_feature_tensor"] / sd)
        medians = np.median(d.sigmoid().numpy(), axis=0)*100
        names_ex += " " + key + "_printed_path " + key + "_at_zero"
        for i, (a, b) in enumerate(zip(values(run), medians)):
            extra[i].extend([float(a), float(b)])
        head += " " + key + "_loss " + key + "_grad"
        for a, b in zip(diags, fit_diagnostics(run)):
            a.extend(b[1:])
    if len(runs) > 2:
        emit(folder / "sensitivity.csv", names_ex, extra)
        emit(folder / "gradient.csv", head, diags)
    print("id, name, published, original, zero, original rank, zero rank")
    for i, m in enumerate(model):
        r = out[i]
        print(ids[i], m, r[1], r[5], r[11], r[6], r[12])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("arena", type=Path)
    ap.add_argument("archive", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--judge", type=int, choices=(1, 2), required=True)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--proposal", type=Path, help="also run PR 104 as a separate numerical control")
    ap.add_argument("--bundle", action="store_true", help="use the two candidates included on GitHub")
    ap.add_argument("--refit", action="store_true")
    ap.add_argument("--native", action="store_true", help="require original filesystem glob order")
    a = ap.parse_args()
    if not __debug__:
        raise RuntimeError("run without -O")
    torch.set_num_threads(1)
    pins = manifest()
    issued = board(a.arena, a.judge, pins)
    names = sorted(issued)
    root = (a.arena if a.bundle else a.archive).resolve()
    judge = JUDGES[a.judge]
    order = verified_data(root, "arena" if a.bundle else "archive", pins, judge)
    pairs = extract(root, order, judge, names)
    a.out.mkdir(parents=True, exist_ok=True)
    modes = ["original", "zero"]
    if a.refit:
        modes.append("refit")
    if a.proposal:
        modes.append("proposal")
    runs = {}
    print("judge", judge, "seed", a.seed, "bundle", a.bundle, "native", a.native, flush=True)
    for mode in modes:
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            staged(directory, a.arena, pins, mode, a.proposal)
            result = execute(root, order, directory, judge, a.seed, a.native)
            runs[mode] = result
            print("completed", mode, digest(result["stdout"].encode()), flush=True)
    check_and_save(a.out, runs, names, issued, pairs, a.seed)


if __name__ == "__main__":
    main()
