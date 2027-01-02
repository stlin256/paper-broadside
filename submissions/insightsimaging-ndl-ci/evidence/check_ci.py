#!/usr/bin/env python3
"""Check the N-DLs AUROC interval mismatch in Insights Imaging 2024."""

import json
from pathlib import Path

POINT = 0.81
TEXT_CI = (0.67, 0.69)
TABLE_CI = (0.67, 0.96)

def contains(point, ci):
    return ci[0] <= point <= ci[1]

def main():
    result = {
        "source": "Insights Imaging 2024;15:225, DOI 10.1186/s13244-024-01809-2",
        "model": "N-DLs",
        "point_estimate": POINT,
        "results_text_ci": list(TEXT_CI),
        "table2_ci": list(TABLE_CI),
        "point_in_text_ci": contains(POINT, TEXT_CI),
        "point_in_table_ci": contains(POINT, TABLE_CI),
        "same_point_and_accuracy": {"accuracy": 0.77, "point": POINT},
        "verdict": "text CI excludes point estimate; table CI includes it",
    }
    Path(__file__).with_name("results.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
