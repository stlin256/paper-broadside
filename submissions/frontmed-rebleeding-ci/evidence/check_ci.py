#!/usr/bin/env python3
"""Check confidence intervals transcribed from Front Med 2021 Table 3/4."""

import json
from pathlib import Path

ROWS = [
    {"table": "Table 4", "group": "Training Low risk", "time": "12 months", "p": 0.090, "lo": 0.080, "hi": 0.010},
    {"table": "Table 4", "group": "Validation High risk", "time": "3 months", "p": 0.189, "lo": 0.172, "hi": 0.106},
    {"table": "Table 3", "group": "EV size validation", "time": "C-index", "p": 0.533, "lo": 0.503, "hi": 0.6322},
]

def main():
    checks = []
    for r in ROWS:
        within = r["lo"] <= r["p"] <= r["hi"]
        ordered = r["lo"] <= r["hi"]
        checks.append({
            **r,
            "lower_le_point_le_upper": within,
            "lower_le_upper": ordered,
            "contains_point": within and ordered,
        })
    result = {
        "source": "Front Med 2021;8:745931, DOI 10.3389/fmed.2021.745931",
        "rows": checks,
        "impossible_intervals": [c for c in checks if not c["contains_point"]],
        "text_table_p_mismatch": {
            "variable": "Portal vein diameter",
            "results_text_p": 0.002,
            "table2_p": 0.022,
            "HR": 1.114,
            "CI": [1.010, 1.220],
        },
    }
    Path(__file__).with_name("results.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
