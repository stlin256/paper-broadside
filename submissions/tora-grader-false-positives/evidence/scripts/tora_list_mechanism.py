"""Mechanism check for comma-separated multi-answer grading in the ORIGINAL ToRA grader.

Usage: python -I tora_list_mechanism.py <code_src_dir>
"""
import sys

CODE_DIR = sys.argv[1]
sys.path.insert(0, CODE_DIR)
from sympy.parsing.latex import parse_latex  # noqa: E402
from sympy.parsing.sympy_parser import parse_expr  # noqa: E402
from sympy import simplify, N  # noqa: E402
from eval.grader import math_equal  # noqa: E402
from utils.parser import strip_string  # noqa: E402

print("--- what the parsers return for a comma-separated reference ---")
for s in ["6,-2", "9,-7", "0,\\frac{2\\pi}{3},\\frac{4\\pi}{3},2\\pi", "1,-3"]:
    try:
        pl = parse_latex(s)
    except Exception as e:
        pl = f"ERR {type(e).__name__}"
    try:
        pe = parse_expr(s)
    except Exception as e:
        pe = f"ERR {type(e).__name__}"
    print(f"{s!r:45s} parse_latex -> {pl!r:30s} parse_expr -> {pe!r}")

print("--- original math_equal on list-vs-subset pairs (as they appear in the released outputs) ---")
pairs = [
    ("control: identical two-element list", "6,-2", "6,-2"),
    ("missing one value", "6", "6,-2"),
    ("missing one value (other)", "9", "9,-7"),
    ("two of four solutions", "0,\\frac{2\\pi}{3}", "0,\\frac{2\\pi}{3},\\frac{4\\pi}{3},2\\pi"),
    ("extra complex roots", "-1,-1-i\\sqrt{3},-1+i\\sqrt{3}", "-1"),
    ("order swapped (should be fine)", "x+11", "11+x"),
]
for label, p, r in pairs:
    p2, r2 = strip_string(p), strip_string(r)
    print(f"{label:36s} math_equal({p2!r}, {r2!r}) -> {math_equal(p2, r2)}")

print("--- why: symbolic_equal's first branch simplify(a-b)==0 for ('6', '6,-2') ---")
a = parse_latex("6")
b = parse_latex("6,-2")
try:
    print("parse_latex('6,-2') =", repr(b), "| simplify(a-b) =", repr(simplify(a - b)))
except Exception as e:
    print("simplify raised:", repr(e))
