"""Trace which branch of the ORIGINAL math_equal accepts open/closed-interval mismatches."""
import sys

CODE_DIR = sys.argv[1]
sys.path.insert(0, CODE_DIR)
from eval.grader import math_equal, symbolic_equal  # noqa: E402
from utils.parser import strip_string  # noqa: E402
from sympy.parsing.latex import parse_latex  # noqa: E402
from sympy.parsing.sympy_parser import parse_expr  # noqa: E402
from sympy import simplify, N  # noqa: E402

pairs = [
    ("range endpoint dropped", "(-5,\\sqrt{26})", "(-5,\\sqrt{26}]"),
    ("domain endpoint 0 dropped", "(-\\infty,0)", "(-\\infty,0]"),
    ("k=0 wrongly included", "[-4,0]", "[-4,0)"),
    ("union: both endpoints dropped", "(-\\infty,-5)\\cup(5,\\infty)", "(-\\infty,-5]\\cup[5,\\infty)"),
    ("union: both endpoints dropped", "(-\\infty,-2)\\cup(2,\\infty)", "(-\\infty,-2]\\cup[2,\\infty)"),
    ("control: identical closed interval", "[-2,7]", "[-2,7]"),
]
for label, p, r in pairs:
    p, r = strip_string(p), strip_string(r)
    print(f"{label:34s} math_equal({p!r}, {r!r}) -> {math_equal(p, r)}")

print("--- inside the union case: element-wise and parse behaviour ---")
for a, b in [("-5)\\cup(5", "-5]\\cup[5"), ("-\\infty,-2)\\cup(2,\\infty", "-\\infty,-2]\\cup[2,\\infty")]:
    print(f"element math_equal({a!r}, {b!r}) -> {math_equal(a, b)}")
for s in ["(-\\infty,-5)\\cup(5,\\infty)", "(-\\infty,-5]\\cup[5,\\infty)", "(-5,\\sqrt{26})", "(-5,\\sqrt{26}]"]:
    try:
        pl = repr(parse_latex(s))
    except Exception as e:
        pl = f"ERR {type(e).__name__}"
    try:
        pe = repr(parse_expr(s))
    except Exception as e:
        pe = f"ERR {type(e).__name__}"
    try:
        sl = repr(simplify(parse_latex(s)) if not pl.startswith("ERR") else "n/a")
    except Exception as e:
        sl = f"ERR {type(e).__name__}"
    print(f"{s!r:32s} parse_latex={pl:40s} parse_expr={pe}")
