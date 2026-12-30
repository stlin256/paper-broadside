"""ST-VQA threshold audit. Default: exact arithmetic only, standard library.
--inputs DIR: also read the paper and run the five pinned local scorer files.
No network calls. See README.md for provenance, file names and column meanings.
"""
import argparse
import csv
import hashlib
import math
import runpy
import sys
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

HASHES = {
    "v2.pdf": "45d4c29bb6c1e9ddf58af861e2a42d6616a6c64f8e241e3e5ba735ba64b4964d",
    "mmf.py": "e10a99e15c4658f8d0d83a05cc536c835922e701171fce0016718bec021b8c0a",
    "mp.py": "481fe17e8d443a6dcf852b8348fcf06b7973ac1e99336f230a749008e992bf70",
    "pix.py": "375d5970dd3c05f71b27934eabfa3e0a400c0eb459ba540a387e5c7ec6e8cecd",
    "before.py": "631684269665d3d4abf26a624a9e1700bdc2f28cf4f2cd9e8e75b7a64f2310a1",
    "proposed.py": "0456c22f69d0f0c0c7cdb924ef3df8cf65e3c9108cf9645684a23e425587e0ae",
}
HALF = F(1, 2)
# Label, displayed reference(s), output, displayed color, hand-checked best NL.
CASES = [
    ("below", ["abcd"], "abcx", "-", F(1, 4)),
    ("tie", ["abcd"], "abxy", "-", HALF),
    ("above", ["abcd"], "axyz", "-", F(3, 4)),
    ("short", ["ab"], "ax", "-", HALF),
    ("better_ref", ["abcd", "abxd"], "abxy", "-", F(1, 4)),
    ("bus_extra_ref", ["purple route", "purple x"], "purple", "-", F(1, 4)),
    ("poster_B", ["Maxwell Anderson"], "anderson", "-", HALF),
    ("RRC_space", ["Coca Cola", "Coca Cola Company"], "CocaCola", "-", F(1, 9)),
    ("RRC_case", ["Coca Cola", "Coca Cola Company"], "Coca cola", "-", F(0)),
]
METHODS = ["SAN(CNN)+STR", "SAAA+STR", "Scene Image OCR", "STR (bbox)"]
COLORS = {(0, 0, 1): "blue", (1, 0, 0): "red", (0, 1, 0): "green",
          (1, 0.5, 0): "orange"}


def nl(a, b):
    """Unit insert/delete/substitute costs. Every pair has a nonempty side."""
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        row = [i]
        for j, y in enumerate(b, 1):
            row.append(min(row[-1] + 1, prev[j] + 1, prev[j-1] + (x != y)))
        prev = row
    return F(prev[-1], max(len(a), len(b)))


def best(refs, pred, normalize=str.lower):
    return min(nl(normalize(ref), normalize(pred)) for ref in refs)


def scores(d):
    return (1 - d if d < HALF else F(0), 1 - d if d <= HALF else F(0))


def color(score):
    return "green" if score == 1 else "orange" if score else "red"


def figure(pdf):
    """Read only the colored lines in the eight panels, in PDF points from top left."""
    import pdfplumber

    with pdfplumber.open(pdf) as doc:
        page = doc.pages[7]
        for r in range(2):
            for c in range(4):
                x, y = 54 + 125*c, 150 + 164*r
                box = page.crop((x, y, x+124, y+88))
                chars = [ch for ch in box.chars if ch["non_stroking_color"] in COLORS]
                refs, outputs = [], []
                for line in pdfplumber.utils.cluster_objects(chars, "top", 1):
                    shades = {COLORS[ch["non_stroking_color"]] for ch in line}
                    assert len(shades) == 1
                    shade = shades.pop()
                    text = pdfplumber.utils.extract_text(line, x_tolerance=1.5, y_tolerance=1)
                    key, value = text.split(": ", 1)
                    if shade == "blue":
                        assert key == "A"
                        refs.append(value)
                    else:
                        outputs.append((key, value, shade))
                assert len(refs) == (2 if (r, c) == (1, 2) else 1)
                assert [key for key, _, _ in outputs] == METHODS
                for m, (_, pred, shade) in enumerate(outputs, 1):
                    yield (f"F6-r{r+1}c{c+1}-m{m}", refs, pred, shade, None)


def load_scorers(folder):
    for name, expected in HASHES.items():
        if hashlib.sha256((folder / name).read_bytes()).hexdigest() != expected:
            raise ValueError("Unexpected file version: " + name)
    modules = {name: runpy.run_path(str(folder / name))
               for name in HASHES if name.endswith(".py")}
    mmf = modules["mmf.py"]["STVQAANLSEvaluator"]()
    mp = modules["mp.py"]["Evaluator"](case_sensitive=False)

    def measure(rows):
        refs = [row[1] for row in rows]
        preds = [row[2] for row in rows]
        assert all(s and s == s.strip() for group in refs + [preds] for s in group)
        records = [dict(gt_answers=g, pred_answer=p) for g, p in zip(refs, preds)]
        yield mmf.eval_pred_list(records)
        values = mp.get_metrics(refs, preds)["anls"]
        yield sum(values) / len(values)
        # Run only the ANLS branch. Convert 0-100 to 0-1.
        for filename in ("pix.py", "before.py", "proposed.py"):
            module = modules[filename]
            yield module["aggregate_metrics"](refs, preds, module["anls_metric"],
                                              str.lower) / 100
    return measure


def check(actual, strict, inclusive):
    expected = (inclusive, inclusive, strict, strict, inclusive)
    assert len(actual) == len(expected)
    for observed, target in zip(actual, expected):
        assert math.isclose(observed, float(target), rel_tol=0, abs_tol=1e-12), (actual, expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, help="Folder with verified PDF and scorer sources")
    folder = parser.parse_args().inputs
    if not __debug__:
        raise RuntimeError("Use Python without -O to retain the cross-checks")
    rows = list(CASES)
    measure = None
    if folder:
        measure = load_scorers(folder)
        rows.extend(figure(folder / "v2.pdf"))
        assert len(rows) == len(CASES) + 32
    else:
        rows += [("bus", ["purple route"], "purple", "orange", HALF),
                 ("label", ["GemOro"], "genoa", "red", HALF)]
    out = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
    header = "id refs printed best_NL strict inclusive case_NL nospace_NL both_NL"
    if measure:
        header += " MMF MP Pix Pix44_base Pix44_head"
    out.writerow(header.split())
    variants = (str.lower, str, lambda s: s.lower().replace(" ", ""),
                lambda s: s.replace(" ", ""))
    mismatches = [[] for _ in variants]
    counts = Counter()
    for row in rows:
        label, refs, pred, printed, expected = row
        distances = [best(refs, pred, fn) for fn in variants]
        d = distances[0]
        if expected is not None:
            assert d == expected
        strict, inclusive = scores(d)
        cells = [label, len(refs), printed, d, strict, inclusive, *distances[1:]]
        if measure:
            actual = list(measure([row]))
            check(actual, strict, inclusive)
            cells.extend(f"{v:.12g}" for v in actual)
        out.writerow(cells)
        if printed != "-":
            counts[printed] += 1
            for changes, distance in zip(mismatches, distances):
                changes.append([color(v) != printed for v in scores(distance)])
    if measure:
        # One real aggregation over the three synthetic questions, with a known denominator.
        batch = list(measure(rows[:3]))
        check(batch, F(1, 4), F(5, 12))
        print("Synthetic n=3, MMF MP Pix base head:", *batch, file=sys.stderr)
        print("Figure 6:", dict(counts), file=sys.stderr)
        for name, changes in zip(("default", "case", "nospace", "both"), mismatches):
            print(name, "color mismatches (strict, inclusive):",
                  *map(sum, zip(*changes)), file=sys.stderr)


if __name__ == "__main__":
    main()
