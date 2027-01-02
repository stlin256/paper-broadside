"""Minimal examples vs. normal controls through the ORIGINAL ToRA eval.grader.math_equal.

Usage: python -I tora_minimal.py <code_src_dir>
"""
import sys

CODE_DIR = sys.argv[1]
sys.path.insert(0, CODE_DIR)
from eval.grader import math_equal  # noqa: E402

cases = [
    # (label, prediction, reference, kwargs)
    ("control: same integer", "90", "90", {}),
    ("minimal: 100x prediction", "9000", "90", {}),
    ("minimal: 100x prediction, no percentage rule", "9000", "90", {"include_percentage": False}),
    ("minimal: 1/100 prediction", "4", "400", {}),
    ("minimal: 1/100 prediction, no percentage rule", "4", "400", {"include_percentage": False}),
    ("intended use of rule: percent vs fraction", "0.5", "50", {}),
    ("control: same 5-digit integer", "10090", "10090", {}),
    ("minimal: off-by-one at 10090", "10091", "10090", {}),
    ("minimal: off-by-one at 10090, exact only", "10091", "10090", {"is_close": False}),
    ("control: off-by-one at 990 (below 1e-4 window)", "991", "990", {}),
    ("control: off-by-one at 5000 (boundary)", "5001", "5000", {}),
    ("control: off-by-one at 4999 (boundary)", "5000", "4999", {}),
]
for label, p, r, kw in cases:
    print(f"{label:50s} math_equal({p!r:>9}, {r!r:>9}, {kw}) -> {math_equal(p, r, **kw)}")
