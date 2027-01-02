#!/usr/bin/env python3
"""Recompute Table 3 averages in the BNRM paper (PMLR 306).

Rows are the eight benchmarks listed in Appendix C.3, in table order:
GSM8K, HellaSwag, IFEval, MMLU, RACE, BBH, HumanEval, TriviaQA.
Values are transcribed from the published table; this script does not
rerun any model.
"""

GROUPS = {
    "Llama3.1-8B-Instruct": {
        "Base": ([83.93, 77.21, 72.83, 72.31, 66.50, 64.52, 70.12, 32.64], 62.83),
        "SK": ([84.61, 76.42, 70.06, 72.33, 53.89, 65.69, 68.29, 49.01], 63.31),
        "PoE": ([83.62, 77.08, 71.72, 71.97, 60.03, 60.50, 66.46, 48.41], 63.14),
        "LP": ([75.97, 73.15, 65.47, 65.13, 78.90, 61.10, 60.37, 47.20], 61.36),
        "ALBM": ([84.08, 77.21, 73.55, 72.57, 59.00, 64.84, 65.85, 52.09], 63.92),
        "InfoRM": ([83.78, 76.78, 74.12, 72.22, 65.20, 66.13, 70.12, 30.56], 62.80),
        "Ours": ([82.49, 74.66, 78.20, 70.72, 83.31, 67.72, 70.73, 71.99], 74.98),
    },
    "OpenRLHF-Llama3-8B-SFT": {
        "Base": ([74.83, 72.51, 44.92, 54.45, 79.21, 61.20, 60.98, 48.53], 55.68),
        "SK": ([78.17, 74.76, 45.10, 52.40, 78.82, 62.68, 57.32, 52.86], 56.94),
        "PoE": ([77.79, 72.51, 49.72, 54.77, 81.39, 62.69, 59.76, 52.34], 57.85),
        "LP": ([77.18, 72.51, 46.21, 54.45, 80.30, 62.28, 59.76, 48.32], 56.54),
        "ALBM": ([78.85, 74.63, 46.21, 55.25, 80.69, 61.10, 60.37, 51.52], 57.72),
        "InfoRM": ([76.74, 72.12, 46.21, 54.97, 78.72, 61.62, 57.32, 48.16], 55.34),
        "Ours": ([77.10, 60.68, 52.41, 57.51, 75.68, 55.71, 64.63, 54.30], 62.25),
    },
}


def main() -> None:
    for group, methods in GROUPS.items():
        print(group)
        recomputed = {}
        for method, (scores, reported) in methods.items():
            mean8 = sum(scores) / 8
            recomputed[method] = mean8
            implied_ninth = 9 * reported - sum(scores)
            print(
                f"{method:7s} mean8={mean8:7.4f} reported={reported:6.2f} "
                f"diff={mean8 - reported:+7.4f} implied_9th={implied_ninth:7.2f}"
            )
        ranking = sorted(recomputed, key=recomputed.get, reverse=True)
        print("recomputed ranking:", " > ".join(
            f"{name} {recomputed[name]:.2f}" for name in ranking))
        print(
            "Ours minus Base: reported "
            f"{methods['Ours'][1] - methods['Base'][1]:.2f}, recomputed "
            f"{recomputed['Ours'] - recomputed['Base']:.4f}"
        )
        print()


if __name__ == "__main__":
    main()
