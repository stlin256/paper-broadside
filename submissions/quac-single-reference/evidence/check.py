"""Usage: python -X utf8 check.py val_v0.2.json scorer.py (original bytes)."""
import argparse
from collections import Counter
from contextlib import redirect_stdout
from hashlib import sha256
import importlib.util
from io import StringIO
import json
from pathlib import Path
from types import SimpleNamespace


def verify(path, expected):
    payload = path.read_bytes()
    if sha256(payload).hexdigest() != expected:
        raise ValueError("File revision differs: " + path.name)
    return payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("scorer", type=Path)
    args = parser.parse_args()
    raw = verify(args.data, "09e622916280ba04c9352acb1bc5bbe80f11a2598f6f34e934c51d9e6570f378")
    verify(args.scorer, "cd9a391bbc93a6e8c62dbbd0b4945d3f915850a9dd07be80a637d9dabff30f84")
    spec = importlib.util.spec_from_file_location("quac_scorer", args.scorer)
    scorer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scorer)
    scorer.args = SimpleNamespace(min_f1=0.4)
    for refs in [["red", "blue"], ["red"], ["red"] * 5]:
        print("control", refs, "human F1", scorer.leave_one_out(refs))

    data = json.loads(raw)["data"]
    dialogs = [p for section in data for p in section["paragraphs"]]
    counts = Counter()
    singleton_dialogs = Counter()
    singleton_scores = []
    selected = 0
    predictions = {}
    for index, dialog in enumerate(dialogs, 1):
        answers = predictions[dialog["id"]] = {}
        for q in dialog["qas"]:
            refs = [r["text"] for r in q["answers"]]
            counts[len(refs)] += 1
            kept = scorer.handle_cannot(refs)
            human = scorer.leave_one_out(kept)
            selected += human >= scorer.args.min_f1
            if len(refs) == 1:
                assert refs == kept and refs[0] != "CANNOTANSWER"
                assert refs[0] == q["orig_answer"]["text"]
                singleton_dialogs[index] += 1
                singleton_scores.append(human)
            answers[q["id"]] = (refs[0], q["yesno"], q["followup"])
    print("dialogs", len(dialogs), "questions", counts.total())
    print("raw references -> questions", sorted(counts.items()))
    print("singletons by 1-based dialog", dict(singleton_dialogs))
    print("singleton human F1", singleton_scores)
    print("above or at threshold", selected)
    with redirect_stdout(StringIO()) as out:
        scorer.eval_fn(data, predictions, False)
    for line in out.getvalue().splitlines():
        if "Human F1 (Questions)" in line:
            print("first reference replay:", line)


if __name__ == "__main__":
    main()
