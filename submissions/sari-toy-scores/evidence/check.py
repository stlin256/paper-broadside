"""Run the original SARI examples and counterfactuals. Requires SARI.py as argument."""
import ast
from hashlib import sha256
from pathlib import Path
import runpy
from statistics import mean
import subprocess
import sys


def ngr(sentence, n):
    words = sentence.lower().split()
    return set(zip(*(words[i:] for i in range(n))))


def f(p, r):
    return 2 * p * r / (p + r) if p + r else 0


def ratio(a, b):
    return a / b if b else 0


def recalculate(source, candidate, refs, literal):
    """Equations 4-7 for the example, where no line has duplicate words."""
    scores = []
    for n in range(1, 5):
        s, c = ngr(source, n), ngr(candidate, n)
        refsets = [ngr(r, n) for r in refs]
        all_refs = set.union(*refsets)
        weights = {g: mean(g in ref for ref in refsets) for g in s}
        added = c - s
        eligible = all_refs - s
        matches = len(added & eligible)
        recall_den = len(c & eligible) if literal else len(eligible)
        kept = sum(weights[g] for g in s & c)
        deleted = sum(1 - weights[g] for g in s - c)
        scores.append((ratio(matches, len(added)), ratio(matches, recall_den),
                       ratio(kept, len(s & c)), ratio(kept, sum(weights.values())),
                       ratio(deleted, len(s - c))))
    ap, ar, kp, kr, dp = map(mean, zip(*scores))
    return mean([f(ap, ar), f(kp, kr), dp])


def main():
    script = Path(sys.argv[1]).resolve()
    code = script.read_bytes().replace(b"\r\n", b"\n")
    if sha256(code).hexdigest() != "9cbdfc4a3f0474c140a14350f9e1d117aed9f2639d4689d518411e06f037b1db":
        raise ValueError("Unexpected version of SARI.py")
    expected = [0.2683, 0.7594, 0.5890]
    actual = subprocess.check_output([sys.executable, str(script)], text=True)
    print("Paper p.404", expected)
    print("Published Python main", [round(float(x), 4) for x in actual.splitlines()])
    values = {}
    for item in ast.walk(ast.parse(code)):
        if isinstance(item, ast.Assign) and isinstance(item.targets[0], ast.Name):
            name = item.targets[0].id
            if name in {"ssent", "rsents", "csent1", "csent2", "csent3"}:
                values[name] = ast.literal_eval(item.value)
    score = runpy.run_path(str(script))["SARIsent"]
    source, refs = values["ssent"], values["rsents"]
    for i in (1, 2, 3):
        candidate = values[f"csent{i}"]
        assert all(len(ngr(x, 1)) == len(x.split()) for x in [source, candidate, *refs])
        result = score(source, candidate, refs)
        print(i, "SARIsent", round(result, 8),
              "Eq4 printed g in O", round(recalculate(source, candidate, refs, True), 6),
              "Eq4 all reference additions", round(recalculate(source, candidate, refs, False), 6))
        if i == 3:
            print("3 joined final period", round(score(source, candidate.replace(" .", "."), refs), 6))
        if i == 2:
            for replacement in ("accepted", "known"):
                alternative = candidate.replace("agreed", replacement)
                print("2 change agreed to", replacement, round(score(source, alternative, refs), 8),
                      "equals reference 2", alternative == refs[1])


if __name__ == "__main__":
    main()
