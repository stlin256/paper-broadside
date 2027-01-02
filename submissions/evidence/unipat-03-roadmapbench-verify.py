#!/usr/bin/env python3
"""Reproducible arithmetic verification for RoadmapBench Table 4 (N=115).

Primary source: NeurIPS 2026 (https://openreview.net/forum?id=ENBv2lHkyZ)
Summary archive: https://bigbenchera.linklyai.page/#p03
"""

N = 115
TARGETS = [20.4, 7.1]

possible = {round(k / N * 100.0, 1): k for k in range(N + 1)}

for t in TARGETS:
    assert t not in possible, f"Unexpected integer match for {t}%"
    k_low = int(t / 100.0 * N)
    k_high = k_low + 1
    print(
        f"Target {t:.1f}% impossible for N={N}: "
        f"{k_low}/{N} = {k_low/N*100:.2f}%, {k_high}/{N} = {k_high/N*100:.2f}%"
    )

print("Verified: neither 20.4% nor 7.1% has an integer numerator for N=115.")
