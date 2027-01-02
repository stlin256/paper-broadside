"""Run the upstream LongBench v1 scorer on generated responses, never a model."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile


def verify(path, digest):
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("Unexpected file: " + path.name)


root = Path(sys.argv[1]).resolve() / "LongBench"
data = Path(sys.argv[2])
verify(root / "eval.py", "1a3acfc25d9b053e9bb75c479f7e385d0cb9989f0f7115346b7d632655967721")
verify(root / "metrics.py", "e22e2a2662e0f7e683137fa3541f64edb6a801e9138d16d2f3459a6ab9941323")
verify(data, "cb45b11a4133c6bc1d6a44b0f8e701335ff1e543195db1103472e575857f7f64")
with ZipFile(data) as archive:
    with archive.open("data/passage_count.jsonl") as rows:
        labels = [json.loads(row)["answers"] for row in rows]
assert len(labels) == 200 and all(len(a) == 1 and str(a[0]).isdigit() for a in labels)
gold = [str(a[0]) for a in labels]
print("PassageCount: 200/200 singleton numeric labels. All responses synthetic.")
column = [4.5, 2.1, 1.0, 2.1, 3.0, 2.5, 1.5, 6.5]
grid = {round(100 * k / 200, 1) for k in range(201)}
print("Table 3 column 5-1 off binary grid:", [s for s in column if s not in grid])
assert sum(x not in grid for x in column) == 2


def score(answers, preds):
    assert len(answers) == len(preds)
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "pred" / "probe"
        folder.mkdir(parents=True)
        with (folder / "passage_count.jsonl").open("w") as dst:
            for y, p in zip(answers, preds):
                print(json.dumps(dict(pred=p, answers=[y], all_classes=None)), file=dst)
        subprocess.run(
            [sys.executable, "-B", str(root / "eval.py"), "--model", "probe"],
            cwd=tmp,
            stdout=subprocess.DEVNULL,
            check=True,
        )
        return json.loads((folder / "result.json").read_text())["passage_count"]


for p, expected in [
    ("7", 100),
    ("8", 0),
    ("7 8", 50),
    ("7 8 7", 66.67),
    ("7 8 8 8 8", 20),
    ("7 7", 100),
    ("none", 0),
]:
    got = score(["7"], [p])
    print("toy, truth=7:", repr(p), got)
    assert got == expected
wrong = [str(int(y) + 1) for y in gold]


def compare(name, pred, want):
    exact = sum(a == p.strip() for a, p in zip(gold, pred)) / 2
    got = score(gold, pred)
    print(name, "whole-string EM %", exact, "upstream %", got)
    assert (exact, got) == want


compare("all single digits or integers", gold, (100, 100))
compare("each correct then one wrong", [a + " " + b for a, b in zip(gold, wrong)], (0, 50))
pred = gold[:4] + wrong[4:]
compare("four correct", pred, (2, 2))
pred[4] = " ".join([gold[4]] + [wrong[4]] * 4)
compare("four correct plus one mixed", pred, (2, 2.1))
print("Alternative: 4/190 rounded to one decimal", round(100 * 4 / 190, 1))
print("No paper model outputs used.")
