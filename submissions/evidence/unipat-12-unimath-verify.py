#!/usr/bin/env python3
"""Reproducible denominator check for UniMath (30 basic + 30 hard = 60 tasks).

Primary source: https://unipat.ai/blog/UniMath & https://github.com/UniPat-AI/UniMath
Summary archive: https://bigbenchera.linklyai.page/#p12
"""

BASIC_N = 30
HARD_N = 30
FABLE5_BASIC = 98.7
FABLE5_HARD = 78.2
REPORTED_OVERALL = 89.0

full_60_mean = (BASIC_N * FABLE5_BASIC + HARD_N * FABLE5_HARD) / (BASIC_N + HARD_N)
dropped_3_hard_mean = (BASIC_N * FABLE5_BASIC + (HARD_N - 3) * FABLE5_HARD) / (BASIC_N + HARD_N - 3)

assert round(full_60_mean, 2) == 88.45
assert round(dropped_3_hard_mean, 2) == 88.99
assert round(dropped_3_hard_mean, 1) == REPORTED_OVERALL

print(f"Full 60-task equal-weight mean:    {full_60_mean:.2f}%")
print(f"Dropping 3 hard tasks (N=57):      {dropped_3_hard_mean:.2f}% (rounds to {dropped_3_hard_mean:.1f}%)")
print(f"Reported leaderboard score:        {REPORTED_OVERALL:.1f}%")
