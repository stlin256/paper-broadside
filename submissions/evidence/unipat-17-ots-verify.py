#!/usr/bin/env python3
"""Reproducible denominator check for unipat.ai/ots (60 claimed tasks vs 37.78%).

Primary source: https://unipat.ai/ots
Summary archive: https://bigbenchera.linklyai.page/#p17
"""

CLAIMED_N = 60
TARGET = 37.78

possible_60 = {round(k / CLAIMED_N * 100.0, 2): k for k in range(CLAIMED_N + 1)}
assert TARGET not in possible_60, f"{TARGET}% unexpectedly possible for N={CLAIMED_N}"

k_low = int(TARGET / 100.0 * CLAIMED_N)  # 22
k_high = k_low + 1                       # 23
print(f"Claimed N={CLAIMED_N}: {k_low}/{CLAIMED_N} = {k_low/CLAIMED_N*100:.2f}%, {k_high}/{CLAIMED_N} = {k_high/CLAIMED_N*100:.2f}%")
print(f"Exact numerator for {TARGET}% at N={CLAIMED_N}: {TARGET/100.0*CLAIMED_N:.4f} (non-integer)")

exact_matches = [(k, n) for n in range(1, CLAIMED_N) for k in range(1, n) if round(k / n * 100.0, 2) == TARGET]
assert (17, 45) in exact_matches
print(f"Smallest exact match below 60: 17/45 = {17/45*100:.2f}%")
