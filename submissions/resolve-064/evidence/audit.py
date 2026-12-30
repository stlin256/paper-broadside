"""Audit a SQuAD evaluation using stored model predictions and abstention scores."""
from hashlib import sha256
from itertools import groupby
import json
import math
from pathlib import Path
import runpy
import sys


def checked(path, digest):
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError(str(path))
    return data


def audit(root):
    dev = json.loads(checked(root / "dev.json", "80a5225e94905956a6446d296ca1093975c4d3b3260f1d6c8f68bc2ab77182d8"))["data"]
    checked(root / "evaluator.py", "710840ce2c2c61716334c056777032f24660b83eb9869a451036e6a24d8103c4")
    official = runpy.run_path(str(root / "evaluator.py"))
    has = official["make_qid_to_has_ans"](dev)
    pred = json.loads((root / "answers.json").read_bytes())
    raw = json.loads((root / "prob.json").read_bytes())
    if has.keys() != pred.keys() or has.keys() != raw.keys() or len(has) != 11873:
        raise ValueError("Question alignment")
    if not all(0 <= v <= 1 for v in raw.values()):
        raise ValueError("Probability range")
    _, f1 = official["get_raw_scores"](dev, pred)
    print("N, nonempty but perfect on unanswerable:",
          len(has), sum(not has[q] and bool(pred[q]) and f1[q] == 1 for q in has))
    for digits in (None, 4, 2, 1):
        prob = {q: raw[q] if digits is None else round(raw[q], digits) for q in has}

        def replay(t):
            scores = official["apply_no_ans_threshold"](f1, prob, has, t)
            return math.fsum(scores.values()) * 100 / len(has)

        def grouped(official_delta):
            total = sum(not b for b in has.values())
            best = (total, -1.0)
            for p, group in groupby(sorted(has, key=prob.get), key=prob.get):
                # At equality the answer is kept. Start with all abstaining.
                change = []
                for q in group:
                    if official_delta and not has[q]:
                        change.append(-int(bool(pred[q])))
                    else:
                        change.append(f1[q] - float(not has[q]))
                total += math.fsum(change)
                if total > best[0]:
                    best = (total, p)
            return best[0] * 100 / len(has), best[1]

        legacy, t0 = grouped(True)
        exact, t = grouped(False)
        if not math.isclose(exact, replay(t), abs_tol=1e-8):
            raise ValueError("Unreachable grouped score")
        print("digits, distinct, grouped legacy, grouped exact, replay at exact threshold:",
              digits, len(set(prob.values())), (legacy, t0), (exact, t), replay(t))
        for name, ids in [("dev", list(has)), ("asc", sorted(has)), ("desc", sorted(has, reverse=True))]:
            score, threshold = official["find_best_thresh"](pred, f1, {q: prob[q] for q in ids}, has)
            print(name, "search, threshold, replay, search minus max:",
                  score, threshold, replay(threshold), score - exact)
        if digits in (1, 2):
            brute = max(replay(u) for u in {-1, *prob.values()})
            if abs(brute - exact) > 1e-8:
                raise ValueError("Brute-force disagreement")
            print("enumeration", brute)


if __name__ == "__main__":
    audit(Path(sys.argv[1]))
