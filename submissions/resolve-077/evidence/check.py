"""Offline check for the optional trace produced by run.py. No model or image library required."""
import csv
import hashlib
import io
import json
import math
import random
from pathlib import Path
import subprocess
import sys

REV = "37eafecab8a3940c50c2ade5b36de69dbc99a8cf"
raw = subprocess.check_output(["git", "--git-dir", sys.argv[1], "show", REV+":Questions.csv"])
assert hashlib.sha256(raw).hexdigest() == "f10b751410b678f8c922124c2b6dd0d6370d78d3dffc9e83458d109b0746e12f"
gold = [r["Correct Answer"] for r in csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))]
assert gold == ["(a)", "(b)"] * 150
rows = Path(sys.argv[2]).read_text().splitlines()
assert len(rows) == 900
shuffled = list(range(300))
random.Random(20261230).shuffle(shuffled)
by_id = {}
for t, name in enumerate(("original", "shuffled", "explicit_id")):
    pred = {}
    for j, row in enumerate(rows[300*t:300*(t+1)]):
        label, step, index, answer, left, right = row.split()
        i, a, b = int(index), float(left), float(right)
        assert label == name and int(step) == j and i == (shuffled[j] if t == 1 else j)
        assert math.isfinite(a) and math.isfinite(b) and i not in pred
        assert answer == ("(a)" if a >= b else "(b)")
        pred[i] = (answer, a, b)
    assert set(pred) == set(range(300))
    by_id[name] = pred


def whole(records):
    right = {i for i in records if records[i][0] == gold[i]}
    return {j for j in range(150) if {2*j, 2*j+1} <= right}


base = by_id["original"]
paired = whole(base)
out = {}
for name, pred in by_id.items():
    chosen = [pred[i][0] for i in range(300)]
    ok = whole(pred)
    out[name] = dict(
        rows=sum(a == b for a, b in zip(chosen, gold)),
        digest=hashlib.sha256("".join(chosen).encode()).hexdigest(),
        first=chosen.count("(a)"), pairs=len(ok), gains=len(ok-paired), losses=len(paired-ok),
        same_choices_within_pair=sum(a == b for a, b in zip(chosen[::2], chosen[1::2])),
        different_choices=sum(pred[i][0] != base[i][0] for i in pred),
        different_score_vectors=sum(pred[i][1:] != base[i][1:] for i in pred),
        ties=sum(a == b for _, a, b in pred.values()),
        pairs_excluding_two=len(ok - {49, 139}),
    )
control = {i: ("(a)" if j%2 == 0 else "(b)",) for j, i in enumerate(shuffled)}
out["shuffled_request_parity"] = {"pairs": len(whole(control)),
                                  "rows": sum(control[i][0] == gold[i] for i in control)}
print(json.dumps(out, indent=2))
