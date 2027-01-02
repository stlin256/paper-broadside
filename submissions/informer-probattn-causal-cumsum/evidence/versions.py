"""Read named local files as syntax trees, without executing upstream code."""
import argparse
import ast
import csv
import hashlib
from pathlib import Path

MODULE = "models/attn.py"
REPOSITORY = "Informer2020"
COMMITS = (
    "89aca081af3792e9a85f51866fa1f4116d97ed23",
    "366f31bfe363b72d6007d145f265f507449de166",
    "70524e942cdc80a07ea1caffa907d92544701cc5",
    "c5fe10d19dfed6625b085c7733fee3abebb26de1",
    "f55a50eec7349931e9482515d1217bb8417b0158",
    "b1db53f5dcd6b4a420216ac78433258d03d49456",
    "7f8b80c95f2dc2a37a16909d441df0aa62bf7a8e",
    "7b737c30e8de81056de09fc0a22b2f80f278a47b",
    "cf58e4493f7ddc966fc85ccc72a5b811f01fb05e",
    "90e080593e9c345f5f9676359bb3d1618e9aa735",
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

HEADER = "revision start end unmasked_mean causal_axis causal_line same_init same_update"


def trace(index, module, main):
    first = function(module, "_get_initial_context")
    branch, = [x for x in first.body if isinstance(x, ast.If)]
    expected = "not attn_mask" if index == 1 else "not self.mask_flag"
    assert ast.unparse(branch.test) == expected

    def calls(body, choices):
        return [c for stmt in body for c in ast.walk(stmt)
                if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute)
                and c.func.attr in choices]

    full, = calls(branch.body, {"mean","sum"})
    masked, = calls(branch.orelse, {"cumsum"})
    dim, = [ast.literal_eval(k.value) for k in masked.keywords if k.arg == "dim"]
    return [index, first.lineno, first.end_lineno, int(full.func.attr == "mean"), dim, masked.lineno,
            equivalent(module, main, first.name), equivalent(module, main, "_update_context")]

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
