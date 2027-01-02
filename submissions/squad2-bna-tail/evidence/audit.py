"""Audit the archived SQuADRUn dev sweeps (Table 3). Python 3.12.

fetch downloads pinned public inputs only. run uses local inputs only.
Use -I, never -O. See the accompanying README for sizes and commands.
"""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import runpy
import string
import subprocess
import sys
import tempfile
import time
from collections import Counter

BASE = Path(__file__).resolve().parent
INDEX = "892239f9a541e5819352a6c56003ac5c6adc9441ad923b658a573b188787b20f"
TOL = 1e-8  # points on a 100 point scale


def download(row):
    # Fresh buffer on each attempt. Never concatenate partial responses.
    for attempt in range(3):
        transfer = subprocess.run([
            "curl", "--disable", "-fsSL", "--proto", "=https",
            "--connect-timeout", "20", "--max-time", "240",
            "--max-filesize", str(int(row["bytes"]) + 65536), row["url"]],
            stdout=subprocess.PIPE)
        if transfer.returncode == 0 and len(transfer.stdout) == int(row["bytes"]):
            return transfer.stdout
        if attempt < 2:
            time.sleep(2 ** (attempt + 1))
    raise RuntimeError("Incomplete transfer. Repeat fetch to resume at " + row["file"])


def inputs(root, full, fetch):
    index = (BASE / "inputs.csv").read_text(encoding="utf-8")
    if hashlib.sha256(index.encode()).hexdigest() != INDEX:
        raise ValueError("inputs.csv changed")
    if fetch:
        root.mkdir(parents=True, exist_ok=True)
    for row in csv.DictReader(index.splitlines()):
        if not full and row["use"] != "core":
            continue
        path = root / row["file"]
        create = fetch and not path.exists()
        if create:
            print("Fetching", path.name, file=sys.stderr, flush=True)
            raw = download(row)
        else:
            raw = path.read_bytes()
        if len(raw) != int(row["bytes"]) or hashlib.sha256(raw).hexdigest() != row["sha256"]:
            raise ValueError("Input mismatch: " + path.name)
        if create:
            with path.open("xb") as f:
                f.write(raw)


def read(path):
    def unique(items):
        obj = dict(items)
        if len(obj) != len(items):
            raise ValueError("Duplicate JSON key")
        return obj
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def official(script, data, predictions, chances, threshold=None, plots=False):
    """Run an unchanged CLI entry point. Keep all generated files temporary."""
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "eval.json"
        cmd = [sys.executable, "-I", script, data, predictions, "-o", out]
        if chances:
            cmd.extend(["-n", chances])
        if threshold is not None:
            cmd.extend(["-t", str(threshold)])
        if plots:
            cmd.extend(["-p", Path(tmp) / "plots"])
        subprocess.run(cmd, check=True, cwd=tmp)
        return read(out)


def words(text):
    lower = text.lower().translate(str.maketrans("", "", string.punctuation))
    return re.sub(r"\b(?:an|the|a)\b", " ", lower).split()


def grade(text, gold):
    """Independent per-example calculation. Gold may contain several references."""
    guess = words(text)
    exact = f1 = 0
    for label in gold or [""]:
        ref = words(label)
        common = (Counter(ref) & Counter(guess)).total()
        total = len(ref) + len(guess)
        exact = max(exact, int(ref == guess))
        f1 = max(f1, 2 * common / total if total else 1.)
    return exact, f1


def enumerate_cuts(p, rewards, abstain):
    """Exhaust every decision region, with no incremental updates or tie breaks."""
    import numpy as np
    cuts = np.unique(np.r_[0., p])
    # Column 1 uses actual fixed-threshold credit. Column 2 forces a miss on
    # every retained negative, as in the archival search, but moves ties together.
    values = np.stack((rewards, np.where(abstain, 0., rewards)), axis=0)
    results = []
    for scores in values:
        batches = []
        for i in range(0, len(cuts), 96):
            keep = p[None, :] <= cuts[i:i + 96, None]
            batches.append(np.where(keep, scores, abstain).mean(axis=1) * 100.)
        curve = np.concatenate(batches)
        first = int(np.flatnonzero(curve >= curve.max() - TOL)[0])
        results.append((float(curve.max()), float(cuts[first])))
    return results


def close(a, b):
    if not math.isclose(float(a), float(b), abs_tol=TOL, rel_tol=0):
        raise AssertionError((a, b))


def mini(root, full):
    # Every probability is strictly positive and distinct. Change only x's answer.
    questions = [
        dict(id="x", question="Where is the lamp?", answers=[], is_impossible=True),
        dict(id="y", question="What color is the lamp?",
             answers=[dict(text="blue", answer_start=12)], is_impossible=False)]
    para = dict(context="the lamp is blue.", qas=questions)
    result = {}
    with tempfile.TemporaryDirectory() as tmp:
        data, pred, p = (Path(tmp) / f for f in ("dev.json", "pred.json", "p.json"))
        data.write_text(json.dumps({"data": [{"title": "toy", "paragraphs": [para]}]}))
        p.write_text(json.dumps({"x": 0.2, "y": 0.8}))
        for name in (["evaluate.py", "new.py"] if full else ["evaluate.py"]):
            for candidate in ["lamp", "", "the"]:
                pred.write_text(json.dumps({"x": candidate, "y": "blue"}))
                runs = [official(root / name, data, pred, p, t) for t in [0, .2, .8]]
                actual = [r["f1"] for r in runs]
                assert actual == ([50, 0, 50] if candidate == "lamp" else [50, 50, 100])
                assert all(r["exact"] == r["f1"] and r["best_exact"] == r["best_f1"]
                           and r["best_f1"] == runs[0]["best_f1"] for r in runs)
                result.setdefault(name, {})[candidate or "(empty)"] = {
                    "fixed_at_0_0.2_0.8": actual, "search": runs[0]["best_f1"],
                    "search_cut": runs[0]["best_f1_thresh"]}
    return result


def audit(root, key, gold, full, plots, alternate=None):
    import numpy as np
    dev = root / "dev.json"
    script = root / "evaluate.py"
    name = "pred.json" if key == "bna" else "pred_alwaysAnswer.json"
    path = alternate or root / (key + "-" + name)
    proba = root / (key + "-na_prob.json")
    pred, prob, ref = read(path), read(proba), read(root / (key + "-eval_pr.json"))
    assert prob.keys() == gold.keys()
    extras = {"scores", "na"} if key == "bna" and not alternate else set()
    assert set(pred) == set(gold) | extras and all(isinstance(pred[q], str) for q in gold)
    p = np.array([prob[q] for q in gold])
    assert np.all((0 < p) & (p < 1))
    abstain = np.array([float(not labels) for labels in gold.values()])
    em, f1 = np.array([grade(pred[q], gold[q]) for q in gold], dtype=float).T

    raw = official(script, dev, path, proba, plots=plots)
    if not alternate:
        assert set(raw) == {k for k in ref if plots or not k.startswith("pr_")}
        for k, v in raw.items():
            close(v, ref[k])
    assert raw["total"] == len(gold)
    now = official(root / "new.py", dev, path, proba) if full else {}
    t = ref["best_f1_thresh"]
    changed = [q for q in gold if not gold[q] and prob[q] <= t and pred[q] == ""]
    report = {
        "n": len(gold), "unanswerable": int(abstain.sum()),
        "distinct_p": len(set(p)), "at_f1_cut": int((p == t).sum()),
        "kept_at_f1_cut": int((p <= t).sum()),
        "empty": sum(pred[q] == "" for q in gold),
        "empty_on_unanswerable": sum(not gold[q] and pred[q] == "" for q in gold),
        "kept_empty_on_unanswerable_at_f1_cut": changed,
    }
    for metric, s in (("f1", f1), ("exact", em)):
        field = "best_" + metric
        cut = ref[field + "_thresh"]
        fixed = official(script, dev, path, proba, cut)
        best, grouped = enumerate_cuts(p, s, abstain)
        close(fixed[metric], np.where(p <= cut, s, abstain).mean() * 100.)
        close(raw[field], grouped[0])
        close(best[0], fixed[metric])
        assert cut == best[1] == raw[field + "_thresh"]
        delta = fixed[metric] - raw[field]
        at_cut = [q for q in gold if not gold[q] and prob[q] <= cut and not pred[q]]
        close(delta, len(at_cut) * 100 / len(gold))
        assert at_cut == changed
        row = {"archive_cut": cut, "old_search": raw[field], "old_fixed": fixed[metric],
               "delta_points": 0.0 if abs(delta) < TOL else round(delta, 10),
               "brute_force_best": best[0], "grouped_old_rule": grouped[0]}
        if not alternate:
            row["archived_best"] = ref[field]
        if full:
            close(now[field], best[0])
            assert now[field + "_thresh"] == cut
            row["later_search"] = now[field]
        report[metric] = row
    if key == "bna" and not alternate:
        plain = official(script, dev, path, None)
        assert "best_f1" not in plain
        close(plain["f1"], raw["f1"])
        close(official(script, dev, path, proba, round(t, 6))["f1"], report["f1"]["old_fixed"])
        report["default_no_sweep_f1"] = plain["f1"]
    return report


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions (do not use -O)")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["fetch", "run"])
    parser.add_argument("directory", type=Path)
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--plots", action="store_true", help="Use original -p and compare AP too")
    parser.add_argument("--out", type=Path, help="New directory for results")
    a = parser.parse_args()
    root = a.directory.resolve()
    inputs(root, a.full, a.action == "fetch")
    if a.action == "fetch":
        return
    if a.out is None:
        parser.error("run needs --out NEW_DIRECTORY")
    a.out.mkdir(parents=True, exist_ok=False)
    gold = {}
    for article in read(root / "dev.json")["data"]:
        for para in article["paragraphs"]:
            for q in para["qas"]:
                assert q["id"] not in gold and q["is_impossible"] == (not q["answers"])
                gold[q["id"]] = [x["text"] for x in q["answers"]]
    assert len(gold) == 11873 and sum(not g for g in gold.values()) == 5945
    report = {"mini": mini(root, a.full), "matched_archive_AP": a.plots}
    for key in (["bna", "doc", "elmo"] if a.full else ["bna"]):
        report[key] = audit(root, key, gold, a.full, a.plots)
    if a.full:
        replay = runpy.run_path(str(BASE / "spans.py"))["replay"]
        restored, report["spans"] = replay(
            root, gold, read(root / "bna-pred.json"), read(root / "bna-na_prob.json"),
            report["bna"]["f1"]["archive_cut"], a.out / "tails.csv")
        with tempfile.TemporaryDirectory() as tmp:
            alt = Path(tmp) / "allow_end.json"
            alt.write_text(json.dumps(restored))
            report["bna_allow_end_counterfactual"] = audit(root, "bna", gold, True, False, alt)
    result = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    (a.out / "results.json").write_text(result, encoding="utf-8")
    print(result, end="")


if __name__ == "__main__":
    main()
