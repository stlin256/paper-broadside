#!/usr/bin/env python3
"""Reproducible cost lower-bound verification for SPU Tables 3 & 7 (Kimi-K3.1-Pro).

Primary source: arXiv:2611.15049v1 (https://arxiv.org/abs/2611.15049)
Summary archive: https://bigbenchera.linklyai.page/#p07
"""

# Table 7 unit prices (USD per 1M tokens)
PRICE_UNCACHED = 2.00
PRICE_CACHED = 0.20
PRICE_OUTPUT = 10.00

# Table 3 reported values for Kimi-K3.1-Pro
INPUT_M = 15.9
OUTPUT_M = 0.15
CACHE_RATE = 0.96
REPORTED_COST = 4.61

# 1. Exact nominal calculations
cost_100_cache_nominal = INPUT_M * PRICE_CACHED + OUTPUT_M * PRICE_OUTPUT
cost_96_cache_nominal = (
    INPUT_M * ((1.0 - CACHE_RATE) * PRICE_UNCACHED + CACHE_RATE * PRICE_CACHED)
    + OUTPUT_M * PRICE_OUTPUT
)

# 2. Most favorable downward rounding bound (15.9M >= 15.85M, 0.15M >= 0.145M)
cost_100_cache_rounding_lb = 15.85 * PRICE_CACHED + 0.145 * PRICE_OUTPUT

assert round(cost_100_cache_nominal, 3) == 4.680
assert round(cost_100_cache_rounding_lb, 3) == 4.620
assert round(cost_96_cache_nominal, 3) == 5.825
assert cost_100_cache_rounding_lb > REPORTED_COST

print(f"Reported cost:               USD {REPORTED_COST:.3f}")
print(f"100% cache rounding floor:   USD {cost_100_cache_rounding_lb:.3f} (> {REPORTED_COST:.2f})")
print(f"100% cache nominal floor:    USD {cost_100_cache_nominal:.3f}")
print(f"96% cache nominal cost:      USD {cost_96_cache_nominal:.3f}")
