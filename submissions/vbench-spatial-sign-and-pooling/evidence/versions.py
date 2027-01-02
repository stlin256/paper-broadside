"""Read named local files as syntax trees, without executing upstream code."""
import argparse
import ast
import csv
import hashlib
from pathlib import Path

MODULE = "vbench/spatial_relationship.py"
REPOSITORY = "VBench"
COMMITS = (
    "fed99821796c304bb99a176cecaf1fafeac7c64b",
    "5efbef71695763a1ec393f80a1496224613defc6",
    "f4ca516065c73fccf3e15abd1d9c3bf51fc5f1a8",
    "d50d102e5435e600dc0580772b3504df719295f3",
    "eff4d125e63e100c592c9cef5a07b55336abe227",
    "c42a17cdf26a8c381f42cb4bc184879c1ea42bf6",
    "82019b9c831960d6dc32b8b0fd10bb876c2f2574",
    "fc4620b4d620114b77842c336f7a193c37e8e12e",
    "6b1f1347914b070235bd0d73b4944c65dc1cdf65",
    "eaa8578ff2c58990e62e69d6f171729b0868302f",
)
ROOT = Path(__file__).resolve().parent


def tree(path, key, checks):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != checks[key]:
        raise ValueError(key)
    return ast.parse(data)


def function(module, name):
    f, = [node for node in ast.walk(module)
          if isinstance(node, ast.FunctionDef) and node.name == name]
    return f


def equivalent(a, b, name):
    return int(ast.dump(function(a, name)) == ast.dump(function(b, name)))

HEADER = "revision position_start position_end check_start check_end same_position same_check frames returns"


def trace(index, module, main):
    score = function(module, "get_position_score")
    check = function(module, "check_generate")
    body = function(module, "spatial_relationship")
    loader, = [node for node in ast.walk(body)
               if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
               and node.func.id == "load_video"]
    values = {k.arg: ast.literal_eval(k.value) for k in loader.keywords}
    assert len(loader.args) == 1 and values in ({}, {"num_frames":16})
    outer = function(module, "compute_spatial_relationship")
    saved = any(isinstance(x, ast.Return) for x in ast.walk(outer))
    return [index, score.lineno, score.end_lineno, check.lineno, check.end_lineno,
            equivalent(module, main, score.name), equivalent(module, main, check.name),
            values.get("num_frames", 0), int(saved)]

def main():
    if not __debug__:
        raise SystemExit("Run without -O")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path, help="reviewed current source root")
    p.add_argument("earlier", type=Path, help="ten local files named <full commit>.py")
    p.add_argument("output", type=Path, help="create new CSV")
    a = p.parse_args()
    manifest = (ROOT/"sources-sha256.txt").read_text(encoding="ascii").splitlines()
    checks = {key:value for value,key in (line.split("  ", 1) for line in manifest)}
    base = tree(a.source/MODULE, REPOSITORY+"/"+MODULE, checks)
    rows = []
    for j, c in enumerate(COMMITS, 1):
        obj = tree(a.earlier/(c+".py"), "history/"+c+"/"+MODULE, checks)
        row = trace(j, obj, base)
        print(j, c[:8], *row[1:])
        rows.append(row)
    with a.output.open("x", encoding="ascii", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(HEADER.split())
        w.writerows(rows)


if __name__ == "__main__":
    main()
