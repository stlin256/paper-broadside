#!/usr/bin/env python3
"""Arithmetic check for the M1-M4 region/feature counts in Nat Commun 2025."""

import json
from pathlib import Path

def c2(n):
    return n * (n - 1) // 2

def main():
    nodes_m1 = 122 + 2 + 1  # MIST + PAG + RVM + brain mean gray matter
    nodes_m2_if_spinal_gm = 14 + 1
    nodes_m2_if_no_spinal_gm = 14
    result = {
        "source": "Nat Commun 2025;17:445, DOI 10.1038/s41467-025-67132-6",
        "regions_total_claimed": 139,
        "regions_composition": "122 MIST + PAG + RVM + 14 cervical horns + 1 average gray matter = 139",
        "M1_nodes": nodes_m1,
        "M1_features_reported": 7750,
        "M1_features_calculated_C125_2": c2(nodes_m1),
        "M2_if_15_nodes_features": c2(nodes_m2_if_spinal_gm),
        "M2_if_14_nodes_features": c2(nodes_m2_if_no_spinal_gm),
        "M2_features_reported": 91,
        "M3_reported": 7841,
        "M3_M1_plus_91": c2(nodes_m1) + 91,
        "M3_M1_plus_105": c2(nodes_m1) + 105,
        "M4_cross_edges_14_to_125": 14 * nodes_m1,
        "M4_cross_edges_if_126_nonspinal": 14 * 126,
        "claimed_region_partition": f"{nodes_m1}+14={nodes_m1 + 14}",
        "verdict": "91 requires 14 M2 nodes; 15 nodes gives 105",
    }
    Path(__file__).with_name("results.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
