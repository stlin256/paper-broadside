#!/usr/bin/env python3
"""Reproducible arithmetic verification for BabyVision Table 1 (20-item categories, 3-run vs 2-run).

Primary source: ICML 2026 / PMLR Vol. 306 (https://proceedings.mlr.press/v306/chen26fj.html)
Summary archive: https://bigbenchera.linklyai.page/#p06
"""

ITEMS = 20
THREE_RUN_TOTAL = ITEMS * 3  # 60 task-tries -> means are 5k/3 % (end in .0, .3, or .7)
TWO_RUN_TOTAL = ITEMS * 2    # 40 task-tries -> means are 2.5k % (include .5)

possible_3_runs = {round(k / THREE_RUN_TOTAL * 100.0, 1) for k in range(THREE_RUN_TOTAL + 1)}
possible_2_runs = {round(k / TWO_RUN_TOTAL * 100.0, 1) for k in range(TWO_RUN_TOTAL + 1)}

reported_values = [52.5, 32.5, 62.5]

for val in reported_values:
    assert val not in possible_3_runs, f"{val} unexpectedly possible in 3 runs"
    assert val in possible_2_runs, f"{val} unexpectedly missing in 2 runs"
    print(f"{val:.1f}% -> impossible for 3 runs (denom {THREE_RUN_TOTAL}), exact for 2 runs (denom {TWO_RUN_TOTAL})")

# Check 52.5 +/- 2.5 exact match for 2 runs: 10/20 (50%) and 11/20 (55%)
r1, r2 = 10 / 20 * 100.0, 11 / 20 * 100.0
mean_2 = (r1 + r2) / 2.0
sd_pop_2 = abs(r1 - r2) / 2.0
assert mean_2 == 52.5 and sd_pop_2 == 2.5
print(f"2-run match: ({r1:.0f}%, {r2:.0f}%) -> mean={mean_2:.1f}%, pop SD={sd_pop_2:.1f}%")
