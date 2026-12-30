#!/usr/bin/env python3
"""Deterministic split-overlap verifier for Meta-World+ ML25_V3 (arXiv:2505.11289v2).

Original script created for Paper Broadside (code/docs license target: MITNC-1.0 (No Claude)).
Embedded task-name lists are derived from Farama-Foundation/Metaworld metaworld/env_dict.py
at commit cb49415fbe2a0fa44e51e20fbc8e22447764125d (Copyright (c) 2019 Meta-World Team,
MIT License).

All runtime checks use explicit raise SystemExit(...) instead of assert so every check
still executes under `python3 -O`.

Usage:
    python3 ./evidence/check_ml25_overlap.py           # offline internal snapshot consistency only
    python3 ./evidence/check_ml25_overlap.py --fetch   # also fetch & AST-parse 3 pinned commits
"""

from __future__ import annotations

import argparse
import ast
import csv
import urllib.request
from pathlib import Path

HEAD_SHA = "cb49415fbe2a0fa44e51e20fbc8e22447764125d"

COMMITS = [
    ("HEAD (2026-12-28)", HEAD_SHA),
    ("tag v3.1.2 (2026-11-30)", "b9839f6210b68c38feb2ad92df33f8fd7c38d689"),
    ("orig ML25 (2025-04-22)", "cc3464c0d1371ff9326ebde091f971ca44755de3"),
]

EXPECTED_HEADER = [
    "split",
    "role",
    "task_name",
    "env_dict_line",
    "overlap_flag",
    "commit_sha",
    "license",
    "note",
]

# MIT-attributed task lists extracted via AST from cb49415fbe2a0fa44e51e20fbc8e22447764125d
EMBEDDED_SPLITS: dict[str, dict[str, list[str]]] = {
    "ML10_V3": {
        "train": [
            "reach-v3",
            "push-v3",
            "pick-place-v3",
            "door-open-v3",
            "drawer-close-v3",
            "button-press-topdown-v3",
            "peg-insert-side-v3",
            "window-open-v3",
            "sweep-v3",
            "basketball-v3",
        ],
        "test": [
            "drawer-open-v3",
            "door-close-v3",
            "shelf-place-v3",
            "sweep-into-v3",
            "lever-pull-v3",
        ],
    },
    "ML25_V3": {
        "train": [
            "reach-v3",
            "push-v3",
            "pick-place-v3",
            "door-open-v3",
            "drawer-open-v3",
            "drawer-close-v3",
            "button-press-topdown-v3",
            "peg-insert-side-v3",
            "window-open-v3",
            "window-close-v3",
            "coffee-pull-v3",
            "pick-out-of-hole-v3",
            "disassemble-v3",
            "pick-place-wall-v3",
            "basketball-v3",
            "stick-pull-v3",
            "button-press-wall-v3",
            "faucet-open-v3",
            "door-lock-v3",
            "lever-pull-v3",
            "sweep-into-v3",
            "faucet-close-v3",
            "coffee-button-v3",
            "button-press-topdown-wall-v3",
            "dial-turn-v3",
        ],
        "test": [
            "basketball-v3",
            "door-close-v3",
            "shelf-place-v3",
            "sweep-v3",
            "button-press-v3",
        ],
    },
    "ML45_V3": {
        "train": [
            "assembly-v3",
            "basketball-v3",
            "button-press-topdown-v3",
            "button-press-topdown-wall-v3",
            "button-press-v3",
            "button-press-wall-v3",
            "coffee-button-v3",
            "coffee-pull-v3",
            "coffee-push-v3",
            "dial-turn-v3",
            "disassemble-v3",
            "door-close-v3",
            "door-open-v3",
            "drawer-close-v3",
            "drawer-open-v3",
            "faucet-open-v3",
            "faucet-close-v3",
            "hammer-v3",
            "handle-press-side-v3",
            "handle-press-v3",
            "handle-pull-side-v3",
            "handle-pull-v3",
            "lever-pull-v3",
            "pick-place-wall-v3",
            "pick-out-of-hole-v3",
            "push-back-v3",
            "pick-place-v3",
            "plate-slide-v3",
            "plate-slide-side-v3",
            "plate-slide-back-v3",
            "plate-slide-back-side-v3",
            "peg-insert-side-v3",
            "peg-unplug-side-v3",
            "soccer-v3",
            "stick-push-v3",
            "stick-pull-v3",
            "push-wall-v3",
            "push-v3",
            "reach-wall-v3",
            "reach-v3",
            "shelf-place-v3",
            "sweep-into-v3",
            "sweep-v3",
            "window-open-v3",
            "window-close-v3",
        ],
        "test": [
            "bin-picking-v3",
            "box-close-v3",
            "hand-insert-v3",
            "door-lock-v3",
            "door-unlock-v3",
        ],
    },
}


def require(cond: bool, msg: str) -> None:
    if not cond:
        raise SystemExit(f"CHECK FAILED: {msg}")


def check_splits(
    label: str,
    splits: dict[str, dict[str, list[tuple[str, int | None]]]],
) -> None:
    print(f"=== {label} ===")
    for name in ("ML10_V3", "ML25_V3", "ML45_V3"):
        train_items = splits[name]["train"]
        test_items = splits[name]["test"]
        train_names = [t for t, _ in train_items]
        test_names = [t for t, _ in test_items]
        overlap = sorted(set(train_names) & set(test_names))
        pct = (len(overlap) / len(test_names)) * 100.0 if test_names else 0.0
        print(
            f"- {name}: train={len(train_names)} (uniq={len(set(train_names))}) | "
            f"test={len(test_names)} (uniq={len(set(test_names))}) | "
            f"overlap={overlap} ({len(overlap)}/{len(test_names)} = {pct:.1f}% of test task types)"
        )
        for task in overlap:
            tr_lines = [ln for t, ln in train_items if t == task and ln is not None]
            te_lines = [ln for t, ln in test_items if t == task and ln is not None]
            if tr_lines or te_lines:
                print(f"  * {task}: train line(s) {tr_lines} | test line(s) {te_lines}")

    require(
        len(splits["ML10_V3"]["train"]) == 10 and len(splits["ML10_V3"]["test"]) == 5,
        "ML10_V3 counts != 10/5",
    )
    require(
        len(splits["ML25_V3"]["train"]) == 25 and len(splits["ML25_V3"]["test"]) == 5,
        "ML25_V3 counts != 25/5",
    )
    require(
        len(splits["ML45_V3"]["train"]) == 45 and len(splits["ML45_V3"]["test"]) == 5,
        "ML45_V3 counts != 45/5",
    )
    require(
        set(t for t, _ in splits["ML10_V3"]["train"]).isdisjoint(
            t for t, _ in splits["ML10_V3"]["test"]
        ),
        "ML10_V3 unexpectedly overlaps",
    )
    require(
        sorted(
            set(t for t, _ in splits["ML25_V3"]["train"])
            & set(t for t, _ in splits["ML25_V3"]["test"])
        )
        == ["basketball-v3"],
        "ML25_V3 overlap != ['basketball-v3']",
    )
    require(
        set(t for t, _ in splits["ML45_V3"]["train"]).isdisjoint(
            t for t, _ in splits["ML45_V3"]["test"]
        ),
        "ML45_V3 unexpectedly overlaps",
    )
    require(
        "soccer-v3"
        not in {t for role in ("train", "test") for t, _ in splits["ML25_V3"][role]},
        "soccer-v3 unexpectedly present in ML25_V3",
    )


def verify_manifest_csv(
    csv_path: Path,
    live_head_splits: dict[str, dict[str, list[tuple[str, int | None]]]] | None = None,
) -> None:
    require(csv_path.is_file(), f"missing CSV file: {csv_path}")
    with csv_path.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        require(reader.fieldnames == EXPECTED_HEADER, f"unexpected CSV header: {reader.fieldnames}")
        rows = list(reader)

    require(len(rows) == 95, f"expected 95 CSV rows, got {len(rows)}")
    for idx, row in enumerate(rows, start=2):
        require(None not in row, f"CSV row {idx} has extra overflow column(s)")
        for col in EXPECTED_HEADER:
            val = row.get(col)
            require(val is not None and val != "", f"CSV row {idx} column {col!r} is missing/empty")
        require(
            row["env_dict_line"].isdigit() and int(row["env_dict_line"]) > 0,
            f"CSV row {idx} invalid source line",
        )
        require(row["license"] == "MIT", f"CSV row {idx} unexpected license")

    expected_rows: list[tuple[str, str, str, str, str | None]] = []
    source_splits = live_head_splits
    for name in ("ML10_V3", "ML25_V3", "ML45_V3"):
        tr_set = set(EMBEDDED_SPLITS[name]["train"])
        te_set = set(EMBEDDED_SPLITS[name]["test"])
        ov = tr_set & te_set
        for role in ("train", "test"):
            if source_splits is not None:
                for task, ln in source_splits[name][role]:
                    flag = "true" if task in ov else "false"
                    expected_rows.append((name, role, task, flag, str(ln)))
            else:
                for task in EMBEDDED_SPLITS[name][role]:
                    flag = "true" if task in ov else "false"
                    expected_rows.append((name, role, task, flag, None))

    require(len(expected_rows) == len(rows), "CSV row count mismatch vs expected snapshot")
    for idx, (row, exp) in enumerate(zip(rows, expected_rows), start=2):
        name, role, task, flag, exp_line = exp
        actual = (row["split"], row["role"], row["task_name"], row["overlap_flag"])
        require(
            actual == (name, role, task, flag),
            f"CSV row {idx} mismatch: got {actual}, expected {(name, role, task, flag)}",
        )
        require(row["commit_sha"] == HEAD_SHA, f"CSV row {idx} unexpected commit_sha")
        if exp_line is not None:
            require(
                row["env_dict_line"] == exp_line,
                f"CSV row {idx} env_dict_line={row['env_dict_line']} != live AST {exp_line}",
            )
    mode = "live HEAD AST" if live_head_splits is not None else "embedded snapshot"
    print(f"- split_manifest.csv check: 95 rows x 8 cols, 0 empty/None fields, matched {mode}.")


def fetch_and_parse(sha: str) -> dict[str, dict[str, list[tuple[str, int | None]]]]:
    url = f"https://raw.githubusercontent.com/Farama-Foundation/Metaworld/{sha}/metaworld/env_dict.py"
    req = urllib.request.Request(url, headers={"User-Agent": "python-urllib/check-ml25-overlap"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        src = resp.read().decode("utf-8")
    tree = ast.parse(src)
    parsed: dict[str, dict[str, list[tuple[str, int | None]]]] = {}
    for node in tree.body:
        if (
            isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
            and node.targets[0].id in ("ML10_V3", "ML25_V3", "ML45_V3")
            and isinstance(node.value, ast.Call)
        ):
            name = node.targets[0].id
            d: dict[str, list[tuple[str, int | None]]] = {}
            for kw in node.value.keywords:
                if kw.arg in ("train_env_names", "test_env_names") and isinstance(
                    kw.value, ast.List
                ):
                    role = "train" if kw.arg == "train_env_names" else "test"
                    d[role] = [(str(ast.literal_eval(el)), el.lineno) for el in kw.value.elts]
            parsed[name] = d
    return parsed


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify Meta-World+ ML25_V3 train/test overlap.")
    parser.add_argument(
        "--fetch",
        action="store_true",
        help="Also fetch raw env_dict.py from 3 pinned GitHub commits and verify live parity.",
    )
    args = parser.parse_args()

    offline_splits: dict[str, dict[str, list[tuple[str, int | None]]]] = {
        name: {role: [(t, None) for t in tasks] for role, tasks in roles.items()}
        for name, roles in EMBEDDED_SPLITS.items()
    }
    check_splits(
        "OFFLINE Snapshot Check (internal consistency only; use --fetch for live GitHub)",
        offline_splits,
    )

    total_entries = sum(
        len(EMBEDDED_SPLITS[n]["train"]) + len(EMBEDDED_SPLITS[n]["test"])
        for n in ("ML10_V3", "ML25_V3", "ML45_V3")
    )
    require(total_entries == 95, f"expected 95 total task entries, got {total_entries}")
    print(f"- Total task entries across ML10_V3/ML25_V3/ML45_V3: {total_entries}")
    print("- soccer-v3 present in ML25_V3 train or test: False")

    csv_path = Path(__file__).with_name("split_manifest.csv")
    live_head: dict[str, dict[str, list[tuple[str, int | None]]]] | None = None

    if args.fetch:
        print()
        for label, sha in COMMITS:
            live = fetch_and_parse(sha)
            check_splits(f"LIVE {label} ({sha})", live)
            for name in ("ML10_V3", "ML25_V3", "ML45_V3"):
                for role in ("train", "test"):
                    live_names = [t for t, _ in live[name][role]]
                    require(
                        live_names == EMBEDDED_SPLITS[name][role],
                        f"Mismatch vs embedded in {sha} {name} {role}",
                    )
            if sha == HEAD_SHA:
                live_head = live
        print("- Parity check: all 3 live commits match embedded task lists verbatim.")

    verify_manifest_csv(csv_path, live_head_splits=live_head)
    print("\nALL CHECKS PASSED.")


if __name__ == "__main__":
    main()
