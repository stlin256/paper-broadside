"""Compare only the ordered-pair geometry with T2I-CompBench, using two local files."""
import argparse
import ast
from collections import defaultdict
import csv
import hashlib
from itertools import product
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sample import DIRECTIONS
from replay import save

ARCHIVED = ("c69eb1c37028f7dd5be6ae91030be7b00e7015f7f9a93cc5a64754eeb23a0e6a",
            "1585ca6043f67de99b561e9e5f356e50d6ddb251c16288f552b32c842c70afee")


def position(path, expected):
    content = path.read_bytes()
    if hashlib.sha256(content).hexdigest() != expected:
        raise ValueError("expected the reviewed local snapshot")
    fn, = [node for node in ast.parse(content).body
           if isinstance(node, ast.FunctionDef) and node.name == "determine_position"]
    assert (fn.lineno,fn.end_lineno) == (23,78) and not fn.decorator_list
    scope = {"__builtins__": {"max": max, "min": min, "abs": abs}}
    exec(compile(ast.Module(body=[fn], type_ignores=[]), "ordered_pair", "exec"), scope)
    return ast.dump(fn), scope["determine_position"]


def read(root, stem):
    for f in sorted(root.glob(stem + ".csv")):
        with f.open(encoding="ascii", newline="") as handle:
            yield from csv.DictReader(handle)


def main():
    assert __debug__
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("early", "current", "tables", "out"):
        p.add_argument(key, type=Path)
    args = p.parse_args()
    a, b = [position(path, sig) for path,sig in zip((args.early,args.current),ARCHIVED)]
    assert a[0] == b[0]
    directions = {int(row["prompt"]): DIRECTIONS[int(row["direction"])-1]
                  for row in read(args.tables, "prompts")}
    objects = defaultdict(list)
    for r in read(args.tables, "boxes-*"):
        rect = dict(zip(("x_min","y_min","x_max","y_max"), [int(r[k]) for k in ("x0","y0","x1","y1")]))
        objects[int(r["id"]),int(r["label"])].append(rect)
    totals = defaultdict(lambda: [0,0,0,0,0,0.])
    for r in read(args.tables, "frames-*"):
        i = int(r["id"])
        d = directions[int(r["prompt"])]
        rectangles = [objects[i,k] for k in (1,2)]
        values = []
        for first, second in product(*rectangles):
            x = a[1](d, first, second)
            y = b[1](d, first, second)
            assert x == y
            values.append(x)
        result = max(values, default=0.)
        official_alternative = float(r["signed"])
        diff = abs(official_alternative-result)
        assert diff < 1e-12
        s = totals[int(r["group"])]
        s[0] += 1
        s[1] += int(bool(values))
        s[2] += len(values)
        s[3] += int(result > 0)
        s[4] += int(bool(values) and result-values[0] > 1e-8)
        s[5] = max(s[5], diff)
    rows = [[key,*values] for key,values in sorted(totals.items())]
    save(args.out, "geometry", "group frames both pairs positive first_lower max_error", rows)
    print("Ordered-pair check", rows)


if __name__ == "__main__":
    main()
