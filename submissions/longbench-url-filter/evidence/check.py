"""Replay LongBench v1 RepoBench-P with the unique reference as prediction."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile


def verify(path, expected):
    with path.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != expected:
        raise ValueError(f"Unexpected SHA-256 for {path.name}: {actual}")


def score_file(evaluator, records):
    with tempfile.TemporaryDirectory() as work:
        folder = Path(work) / "pred" / "replay"
        folder.mkdir(parents=True)
        with (folder / "repobench-p.jsonl").open("w", encoding="utf-8") as out:
            for record in records:
                print(json.dumps(record), file=out)
        subprocess.run(
            [sys.executable, "-B", str(evaluator), "--model", "replay"],
            cwd=work, check=True, stdout=subprocess.DEVNULL,
        )
        return json.loads((folder / "result.json").read_text(encoding="utf-8"))["repobench-p"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("code", type=Path, help="Directory containing original eval.py and metrics.py")
    parser.add_argument("archive", type=Path, help="Unmodified LongBench data.zip")
    args = parser.parse_args()
    code = args.code.resolve()
    verify(code / "eval.py", "1a3acfc25d9b053e9bb75c479f7e385d0cb9989f0f7115346b7d632655967721")
    verify(code / "metrics.py", "e22e2a2662e0f7e683137fa3541f64edb6a801e9138d16d2f3459a6ab9941323")
    verify(args.archive, "cb45b11a4133c6bc1d6a44b0f8e701335ff1e543195db1103472e575857f7f64")
    sys.path.insert(0, str(code))
    from metrics import code_sim_score, fuzz

    print("matcher", fuzz.SequenceMatcher.__module__)
    for line in ['s="a/b"', 's="a//b"', 's="a#b"', 's="a\x60b"']:
        print("same input and reference", line, code_sim_score(line, line))
    print("leading comment", code_sim_score("// note\nx=1", "x=1"))
    print("second line selected", code_sim_score('s="a//b"\nx=1', "x=1"))

    records = []
    with zipfile.ZipFile(args.archive) as archive:
        with archive.open("data/repobench-p.jsonl") as stream:
            for raw in stream:
                row = json.loads(raw)
                reference, = row["answers"]
                if not reference or "\n" in reference:
                    raise ValueError("Expected a nonempty single-line reference")
                records.append(dict(pred=reference, answers=[reference],
                                    all_classes=row["all_classes"], length=row["length"]))
    scores = [code_sim_score(r["pred"], r["answers"][0]) for r in records]
    print("count", len(records), "scores", sorted(Counter(scores).items()))
    print("not full", [i for i, s in enumerate(scores, 1) if s != 1])
    print("eval.py percent", score_file(code / "eval.py", records))

    case = records[198]
    gold = case["pred"]
    if gold.count("//") != 1 or '"http://example.org/foo"' not in gold:
        raise ValueError("Unexpected row 199")
    shorter = gold.replace("//", "/", 1)
    for label, prediction in [("exact", gold), ("one slash removed", shorter)]:
        print("row 199", label, "length", len(prediction),
              "raw ratio", fuzz.ratio(prediction, gold),
              "eval.py percent", score_file(code / "eval.py", [dict(case, pred=prediction)]))


if __name__ == "__main__":
    main()
