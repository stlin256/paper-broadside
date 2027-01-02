#!/usr/bin/env python3
"""Independent recomputation for the DRILL §5.3 WM-size scaling claim.

All inputs are numbers printed in the public paper (arXiv:2610.30814v1).
No official code was released with the paper, so this is an independent
verification of the paper's own tables, not a rerun of the experiments.

Usage: python3 repro.py
"""

# --- Table 1 (v1 p.7), pi0-3B, mean success rate (%) -------------------
TABLE1 = {
    "Scratch-GRPO": [18.2, 22.5, 8.1, 21.4, 15.0],
    "Sim-PPO": [28.5, 32.1, 12.4, 31.6, 22.8],
    "WMPO": [64.2, 71.8, 38.5, 67.4, 55.1],
    "VLAW": [65.1, 74.0, 39.6, 68.2, 57.9],
    "RLVR-World": [70.8, 75.3, 42.7, 72.9, 61.6],
    "DRILL-VWI": [76.1, 80.7, 51.8, 75.6, 64.0],
    "DRILL-IMG": [81.3, 83.1, 55.7, 79.4, 63.1],
    "DRILL-IMG+RLVR-WM": [83.9, 85.4, 59.1, 81.8, 67.3],
}
BENCH = ["LIBERO-Long", "CALVIN", "RoboCasa", "MT50", "SimplerEnv"]


def margin(method, base="WMPO", bench=0):
    return TABLE1[method][bench] - TABLE1[base][bench]


def show(label, value, expected=None, tol=0.05):
    if expected is None:
        print(f"  {label:<46} {value}")
        return
    ok = abs(value - expected) <= tol
    print(f"  {label:<46} {value:>8.4f}  paper {expected:<8} {'OK' if ok else 'MISMATCH'}")


print("=" * 78)
print("A. Claim under test (v1 p.8, section 5.3)")
print("=" * 78)
print('  "On LIBERO-Long, the DRILL-IMG margin over WMPO grows with WM size:')
print('   7.9 points at 300M parameters, 13.1 at 1.2B, and 16.4 at 7B."')
print()

print("=" * 78)
print("B. What the paper's own Table 1 gives for the 1.2B slot")
print("=" * 78)
show("Table 1 LIBERO-Long WMPO", TABLE1["WMPO"][0], 64.2)
show("Table 1 LIBERO-Long DRILL-IMG", TABLE1["DRILL-IMG"][0], 81.3)
show("Table 1 LIBERO-Long margin (81.3 - 64.2)", margin("DRILL-IMG"), 17.1)
show("section 5.3 printed value at 1.2B", 13.1, 17.1, tol=0.0)
print("  -> the printed 1.2B slot disagrees with Table 1 by "
      f"{abs(margin('DRILL-IMG') - 13.1):.1f} points")
print()
print("  Section 5.4 (same page) states '11.9 of the 17.1 points between WMPO")
print("  and DRILL-IMG' -> consistent with Table 1, not with 13.1.")
show("DRILL-VWI margin on LIBERO-Long (76.1 - 64.2)", margin("DRILL-VWI"), 11.9)
print()

print("=" * 78)
print("C. Where 13.1 comes from: the five-benchmark mean, not LIBERO-Long")
print("=" * 78)
margins = [margin("DRILL-IMG", bench=i) for i in range(5)]
for bench, value in zip(BENCH, margins):
    print(f"  DRILL-IMG minus WMPO on {bench:<12} {value:>6.1f}")
mean_margin = sum(margins) / len(margins)
show("five-benchmark mean margin", mean_margin, 13.1)
print("  -> 13.1 is the abstract's aggregate ('raises mean success rate by")
print("     13.1 points over WMPO'), placed into a single-benchmark sentence.")
print()

print("=" * 78)
print("D. Monotonicity of the scaling series")
print("=" * 78)
as_printed = [7.9, 13.1, 16.4]
with_table1 = [7.9, round(margin("DRILL-IMG"), 1), 16.4]
print(f"  series as printed      : {as_printed}")
print(f"  series with Table 1 1.2B: {with_table1}")
print(f"  strictly increasing as printed   : {as_printed[0] < as_printed[1] < as_printed[2]}")
print(f"  strictly increasing with Table 1 : "
      f"{with_table1[0] < with_table1[1] < with_table1[2]}")
print()

print("=" * 78)
print("E. Alternative reading: the series was meant to be RoboCasa")
print("=" * 78)
show("RoboCasa DRILL-IMG minus WMPO (55.7 - 38.5)", margin("DRILL-IMG", bench=2), 17.2)
show("RoboCasa DRILL-IMG+RLVR-WM minus RLVR-World",
     TABLE1["DRILL-IMG+RLVR-WM"][2] - TABLE1["RLVR-World"][2], 16.4)
print("  16.4 (the 7B slot) is a RoboCasa cell of Table 1; appendix F.6")
print("  reports +7.9 +/- 1.6 pt on RoboCasa below ~300M (the 300M slot).")
print("  Neither alternative reading yields 13.1 at 1.2B.")
print()

print("=" * 78)
print("F. Cross-checks that DO pass (counter-evidence, no misreading claim)")
print("=" * 78)
rlvr_margins = [TABLE1["DRILL-IMG"][i] - TABLE1["RLVR-World"][i] for i in range(5)]
show("abstract: gain over RLVR-World (5-benchmark mean)",
     sum(rlvr_margins) / len(rlvr_margins), 7.9)
show("abstract: pixel MSE +17%", (9.8 / 8.4 - 1) * 100, 17.0, tol=0.5)
show("Table 6: pi0-3B DRILL-IMG mean SR (3 benchmarks)",
     (81.3 + 83.1 + 55.7) / 3, 73.4, tol=0.2)
show("section 5.4: DRILL-VWI recovers 11.9 of 17.1", margin("DRILL-VWI"), 11.9)
print()
print("=" * 78)
print("G. Scope")
print("=" * 78)
print("  Numbers above are printed in arXiv:2610.30814v1 (v1 is the only")
print("  version; no erratum). No official code was released, so no code")
print("  path could be traced and no training run was repeated.")

print()
print("=" * 78)
print("H. Where could each printed slot have come from?")
print("   (exhaustive scan of every Table 1 cell-pair difference)")
print("=" * 78)
for target in (7.9, 13.1, 16.4, 17.1):
    hits = []
    for a in TABLE1:
        for b in TABLE1:
            if a == b:
                continue
            for i, bench in enumerate(BENCH):
                diff = round(TABLE1[a][i] - TABLE1[b][i], 1)
                if abs(diff - target) < 0.051:
                    hits.append(f"{a} - {b} on {bench} = {diff}")
    print(f"  {target}: " + ("; ".join(hits) if hits else "no Table 1 cell pair gives this"))
print()
print("  13.1 and 16.4 both come from the same row pair (DRILL-IMG+RLVR-WM")
print("  minus RLVR-World), on LIBERO-Long and on RoboCasa respectively.")
print("  7.9 is not any Table 1 cell difference; appendix F.6 reports it on")
print("  RoboCasa below ~300M, and it equals the five-benchmark mean gain")
print("  over RLVR-World (7.86).")
print("  None of the three is the DRILL-IMG-over-WMPO margin on LIBERO-Long:")
print("  that margin is 17.1 in Table 1 and in section 5.4.")
