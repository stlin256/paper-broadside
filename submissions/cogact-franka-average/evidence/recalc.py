# MIT (self-written recomputation for CogACT arXiv:2411.19650v1, Table 6)
# Each task is tested over 11 trials (Sec. 4.3). Rates are percentages as printed.
TRIALS = 11
rows = {
    "Octo-Base": [0.0, 0.0, 27.3, 0.0],
    "OpenVLA": [18.2, 0.0, 9.1, 0.0],
    "Ours": [63.6, 72.7, 72.7, 36.4],
}
printed_avg = {"Octo-Base": 5.8, "OpenVLA": 6.8, "Ours": 61.4}

for name, rates in rows.items():
    mean_of_rates = sum(rates) / len(rates)
    counts = [round(r / 100 * TRIALS) for r in rates]
    pooled = sum(counts) / (TRIALS * len(rates)) * 100
    print(f"{name:10s} counts={counts} mean_of_rates={mean_of_rates:.3f}% "
          f"pooled={pooled:.3f}% printed={printed_avg[name]}%")
