#!/usr/bin/env python3
"""
Standalone stdlib-only verifier for CALVIN (arXiv:2112.03227v4, Fig. 8 / tab:roboexp)
LH-MTLC integer-count (GRIM) consistency check against the claimed 1000-chain denominator.

Paper: Mees et al., arXiv:2112.03227v4 (v1: 2021-12-06, v2: 2021-12-08,
       v3: 2022-06-23, v4: 2022-07-13; IEEE RA-L DOI 10.1109/LRA.2022.3180108)
Repo:  https://github.com/mees/calvin @ fa03f01f19c65920e18cf37398a9ce859274af76
       calvin_models/calvin_agent/evaluation/evaluate_policy.py:39,101,114
       calvin_models/calvin_agent/evaluation/utils.py:77-84
License: MITNC-1.0 (No Claude) for original script; table values quoted from arXiv:2112.03227v4.
Requires: Python 3.9+ standard library only (no network, no external packages).
"""
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_EVEN, ROUND_HALF_UP

# All 12 rows x 5 LH-MTLC columns (60 cells, 39 non-zero) transcribed from
# arXiv:2112.03227v4 root.tex lines 458-481 (identical across v1, v2, v3, v4).
LH_MTLC_ROWS = [
    ("D->D       static RGB",      ["48.9", "12.9", "2.6",  "0.5",  "0.08"]),
    ("A,B,C,D->D static RGB",      ["28.2", "2.5",  "0.3",  "0",    "0"]),
    ("A,B,C->D   static RGB",      ["20.2", "0.2",  "0",    "0",    "0"]),
    ("D->D       RGB + gripper",   ["34.4", "5.8",  "1.1",  "0.2",  "0.08"]),
    ("A,B,C,D->D RGB + gripper",   ["37.3", "2.7",  "0.17", "0",    "0"]),
    ("A,B,C->D   RGB + gripper",   ["30.4", "1.3",  "0.17", "0",    "0"]),
    ("D->D       RGB + tactile",   ["28.5", "3.2",  "0",    "0",    "0"]),
    ("A,B,C,D->D RGB + tactile",   ["22.7", "2.3",  "0.3",  "0",    "0"]),
    ("A,B,C->D   RGB + tactile",   ["17.3", "0.8",  "0.08", "0",    "0"]),
    ("D->D       RGB-D + gripper", ["28.2", "4.6",  "0.3",  "0.08", "0"]),
    ("A,B,C,D->D RGB-D + gripper", ["14.4", "1.8",  "0.08", "0.08", "0"]),
    ("A,B,C->D   RGB-D + gripper", ["21.1", "1.3",  "0",    "0",    "0"]),
]

# MTLC column (kept separate from the primary LH-MTLC claim; shown only for completeness)
MTLC_VALUES = [
    "53.9", "35.6", "38.6", "51.8", "49.7", "38.0",
    "54.2", "47.9", "43.7", "46.1", "40.7", "30.8",
]

MODES = {
    "half_even": ROUND_HALF_EVEN,
    "half_up": ROUND_HALF_UP,
    "floor": ROUND_FLOOR,
    "ceil": ROUND_CEILING,
}


def format_pct(k: int, n: int, decimals: int, mode: str) -> Decimal:
    q = Decimal(1) if decimals == 0 else Decimal("1." + "0" * decimals)
    return ((Decimal(k) * Decimal(100)) / Decimal(n)).quantize(q, rounding=MODES[mode])


def match_any_k(target_str: str, n: int, mode: str):
    target = Decimal(target_str)
    decimals = len(target_str.split(".")[1]) if "." in target_str else 0
    approx_k = int((target * Decimal(n)) / Decimal(100))
    for k in range(max(0, approx_k - 3), min(n, approx_k + 3) + 1):
        if format_pct(k, n, decimals, mode) == target:
            return k, (Decimal(k) * Decimal(100)) / Decimal(n)
    return None


def main() -> None:
    print("=== 1. Normal control (valid integer counts on N=1000) ===")
    for expected_k, target in [(0, "0"), (1, "0.1"), (2, "0.2"), (5, "0.5"), (489, "48.9")]:
        hit = match_any_k(target, 1000, "half_even")
        assert hit is not None and hit[0] == expected_k
        print(f"  target={target:>4}% | N=1000 -> MATCH k={hit[0]} (exact={hit[1]:.4f}%)")

    print("\n=== 2. Minimal counterexample (0.08% and 0.17% on N=1000) ===")
    for target in ["0.08", "0.17"]:
        results = {mode: match_any_k(target, 1000, mode) for mode in MODES}
        assert all(v is None for v in results.values())
        k_lo = int(Decimal(target) * 10)
        print(f"  target={target:>4}% | N=1000 -> {results}")
        print(f"    adjacent integer counts: k={k_lo} -> {k_lo/10:.2f}%, k={k_lo+1} -> {(k_lo+1)/10:.2f}%")

    nonzero = [
        (row_name, step_idx, val)
        for row_name, vals in LH_MTLC_ROWS
        for step_idx, val in enumerate(vals, start=1)
        if val != "0"
    ]
    print(f"\n=== 3. Full LH-MTLC audit ({len(nonzero)} non-zero cells / 60 total) ===")
    for n in [1000, 1158, 1200, 2000, 3000, 4000, 5000]:
        parts = [f"N={n:4d}"]
        for mode in MODES:
            misses = sum(1 for _, _, v in nonzero if match_any_k(v, n, mode) is None)
            parts.append(f"{mode}={misses:2d} miss")
        print("  " + " | ".join(parts))

    print("\n=== 4. Exact small counts for N=1000, 1158 (v1/v2), 1200 ===")
    for n in [1000, 1158, 1200]:
        print(f"  N={n}: " + ", ".join(f"{k}/{n}={k*100/n:.4f}%" for k in range(1, 7)))

    print("\n=== 5. All 8 LH-MTLC cells impossible under N=1000 (any rounding mode) ===")
    impossible = [
        (r, s, v)
        for r, s, v in nonzero
        if all(match_any_k(v, 1000, m) is None for m in MODES)
    ]
    for r, s, v in impossible:
        print(f"  {r} | step {s}/5 | {v}% (implies {Decimal(v)*10:.1f} / 1000 chains)")
    print(f"  Total impossible: {len(impossible)} / {len(nonzero)}")

    print("\n=== 6. Denominator compatibility sweep N in [1..5000] ===")
    for mode in ["half_even", "half_up", "floor"]:
        compat = [n for n in range(1, 5001) if all(match_any_k(v, n, mode) is not None for _, _, v in nonzero)]
        print(
            f"  mode={mode:9s}: {len(compat):3d} compatible N | "
            f"1000={1000 in compat}, 1158={1158 in compat}, 1200={1200 in compat} | "
            f"first={compat[:5]}"
        )

    print("\n=== 7. Separate context note: MTLC column (not part of primary claim) ===")
    for n in [320, 340]:
        misses = sum(1 for v in MTLC_VALUES if match_any_k(v, n, "half_even") is None)
        print(f"  MTLC N={n}: half_even={misses} miss / {len(MTLC_VALUES)}")


if __name__ == "__main__":
    main()
