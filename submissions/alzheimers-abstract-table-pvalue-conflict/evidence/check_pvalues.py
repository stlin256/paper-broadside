#!/usr/bin/env python3
"""Transcribed values from Alzheimers Res Ther 2025 (DOI 10.1186/s13195-024-01638-x).

No individual-level data are used. This script only checks the paper's own
reported p-values against its stated Bonferroni threshold and compares the
abstract with Table 3.
"""
import json
from pathlib import Path

THRESHOLD = 0.0056

ABSTRACT = {
    "age_GP": 0.018,
    "diabetes_Put": 0.011,
    "smoke_CN": 0.019,
}

TABLE3 = {
    "age_GP": {"p": "<0.001", "upper_bound": 0.001, "region": "GP"},
    "diabetes_Put": {"p": "0.003", "numeric": 0.003, "region": "Put"},
    "smoke_Put": {"p": "0.003", "numeric": 0.003, "region": "Put"},
    "smoke_CN": None,
}

def main():
    summary = {}
    for key, p in ABSTRACT.items():
        summary[key] = {
            "abstract_p": p,
            "below_bonferroni": p < THRESHOLD,
            "table3": TABLE3.get(key),
        }
    result = {
        "source": "Alzheimers Res Ther 2025;17:17, DOI 10.1186/s13195-024-01638-x",
        "stated_threshold": THRESHOLD,
        "abstract_values": ABSTRACT,
        "table3_values": TABLE3,
        "checks": summary,
        "all_abstract_below_threshold": all(p < THRESHOLD for p in ABSTRACT.values()),
        "smoke_region_abstract": "CN",
        "smoke_region_table3": "Put",
    }
    out = Path(__file__).with_name("results.json")
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
