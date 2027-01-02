#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""audit_multimatch.py — SonicBench (arXiv 2601.11039v1) answer-extraction audit.

Answers two questions for PIR-2027-000012:
  Q1  How does the original scoring program handle MULTIPLE matches of the SAME
      rule?  The paper (Appendix I) only states "The first pattern to yield a
      match determines the final prediction" — i.e. which RULE wins, not which
      MATCH inside that rule.  We test two variants against the paper's own
      per-cell scores (Tables 13/14, 864 cells x 100 items):
        A = first match of the first matching pattern
        B = last  match of the first matching pattern
      Cells where A != B are the discriminating cells; whichever variant
      reproduces the published value there is what the authors' program did.
  Q2  Which letter is taken for the conflict rows (Gemini counting_comparison
      rows 77, 84 and all other multi-match rows)?

Inputs (all public, versions pinned in the report):
  - paper.md            text extraction of arXiv 2601.11039v1 (Tables 3/13/14)
  - Results/<system>/<attr>_<task>.jsonl   864 files x 100 rows (repo @a8abb0a)

Stdlib only. Usage: python3 audit_multimatch.py [paper.md] [Results_dir]
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

ATTRS = ("pitch brightness loudness velocity duration tempo direction distance "
         "reverberation texture timbre counting").split()
TASKS = ("comparison", "recog")

# Appendix I, step 3 — the five regular expressions, in the paper's order.
PATTERNS = [re.compile(p, re.I) for p in (
    r"^\s*([ab])\s*[.)]?\s*$",          # 1  "A", "a.", "b)"
    r"\boption\s*[:\-]?\s*([ab])\b",    # 2  "Option: A"
    r"\banswer\s*[:\-]?\s*([ab])\b",    # 3  "Answer: a"
    r"^\s*\(?\s*([ab])\s*\)?\s*$",      # 4  "(A)"
    r"\b([ab])\b",                      # 5  fallback: distinct "A" or "B"
)]
PUNCT = re.compile(r"[\[\]().,:;\-]")


def direct(text):
    """Appendix I steps 1-2: exact match, then punctuation normalisation."""
    clean = text.strip().lower()
    for value in (clean, PUNCT.sub(" ", clean).strip()):
        if value in ("a", "b"):
            return value.upper(), None, None
    return None, None, None


def extract(text, which="first"):
    """Return (letter, rule_index, match_span) or ("", None, None).

    which="first": first match of the first matching pattern (variant A)
    which="last":  last  match of the first matching pattern (variant B)
    """
    letter, _, _ = direct(text)
    if letter:
        return letter, 0, None
    for idx, pattern in enumerate(PATTERNS, start=1):
        matches = list(pattern.finditer(text))
        if not matches:
            continue
        m = matches[0] if which == "first" else matches[-1]
        return m.group(1).upper(), idx, (m.start(), m.end(), len(matches))
    return "", None, None


def parse_tables(md_path):
    """Parse Tables 3/13/14 from the text extraction.

    The extraction puts several table rows on one physical line, so we walk the
    token stream: a run of exactly 13 consecutive two-decimal fractions in [0,1]
    is a row, and the non-numeric tokens buffered just before it form the name.
    """
    text = Path(md_path).read_text(encoding="utf-8")
    pages = text.split("<!-- Page ")
    tables = {}
    num = re.compile(r"[01]\.\d\d")
    exact_skip = {"Random Guess", "Human"}
    substr_skip = ("Models Spectral", "Table", "%abstention", "Figure", "Average accuracies")
    headers = (
        "Large Audio Language Models (LALMs)",
        "Large Audio Reasoning Models (LARMs)",
        "Omni Language Models (OLMs)",
    )
    for chunk in pages:
        head = chunk.split("-->", 1)[0].strip()
        if not head.isdigit():
            continue
        page = int(head)
        rows = {}
        buffer = []
        tokens = chunk.split()
        i = 0
        while i < len(tokens):
            if num.fullmatch(tokens[i]):
                run = []
                while i < len(tokens) and num.fullmatch(tokens[i]):
                    run.append(tokens[i])
                    i += 1
                if len(run) == 13 and buffer:
                    name = " ".join(buffer).strip(" #")
                    buffer = []
                    for h in headers:
                        if name.startswith(h):
                            name = name[len(h):].strip()
                    if name and name not in exact_skip and not any(s in name for s in substr_skip):
                        rows[name] = [int(x.replace(".", "")) for x in run]
                continue
            buffer.append(tokens[i])
            i += 1
        if len(rows) == 36:
            tables[page] = rows
    return tables


def load_results(results_dir):
    files = {}
    for path in sorted(Path(results_dir).glob("*/*.jsonl")):
        system = path.parent.name
        stem = path.stem
        rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
        files[(system, stem)] = rows
    return files


def cell_scores(rows, which):
    """Number correct out of len(rows) under variant `which`."""
    correct = 0
    for row in rows:
        letter, _, _ = extract(row["prediction"], which)
        if letter and letter == row["reference"]:
            correct += 1
    return correct


def main():
    md = sys.argv[1] if len(sys.argv) > 1 else "paper.md"
    results_dir = sys.argv[2] if len(sys.argv) > 2 else "Results"
    tables = parse_tables(md)
    # page numbers in the extraction: 7 = Table 3, 39 = Table 13, 40 = Table 14
    overall = tables[7]
    task_tables = {"comparison": tables[39], "recog": tables[40]}
    files = load_results(results_dir)
    systems = sorted({s for s, _ in files})
    print(f"tables: T3={len(overall)} T13={len(task_tables['comparison'])} "
          f"T14={len(task_tables['recog'])}; files={len(files)}; systems={len(systems)}")

    # ---- empirically map directory -> printed name (verified by cell match) ----
    mapping = {}
    for system in systems:
        cells = {}
        for attr in ATTRS:
            for task in TASKS:
                rows = files[(system, f"{attr}_{task}")]
                cells[(attr, task)] = cell_scores(rows, "first")
        hits = []
        for name in task_tables["comparison"]:
            ok = all(cells[(attr, task)] == task_tables[task][name][j]
                     for j, attr in enumerate(ATTRS) for task in TASKS)
            if ok:
                hits.append(name)
        mapping[system] = hits
    ambiguous = {s: h for s, h in mapping.items() if len(h) != 1}
    print(f"mapping: {sum(1 for h in mapping.values() if len(h) == 1)}/36 systems "
          f"resolved to exactly one printed name; ambiguous: {ambiguous}")

    # ---- variant comparison on all 864 cells ----
    stats = Counter()
    discriminating = []
    mismatches = {"first": [], "last": []}
    for system in systems:
        hits = mapping[system]
        if len(hits) != 1:
            continue
        name = hits[0]
        for j, attr in enumerate(ATTRS):
            for task in TASKS:
                rows = files[(system, f"{attr}_{task}")]
                a = cell_scores(rows, "first")
                b = cell_scores(rows, "last")
                published = task_tables[task][name][j]
                stats["cells"] += 1
                stats["A_matches"] += int(a == published)
                stats["B_matches"] += int(b == published)
                if a != b:
                    stats["discriminating_cells"] += 1
                    discriminating.append({
                        "system": system, "printed_name": name,
                        "file": f"{attr}_{task}.jsonl",
                        "published": published, "first": a, "last": b,
                        "first_matches": a == published, "last_matches": b == published,
                    })
                if a != published:
                    mismatches["first"].append((system, attr, task, a, published))
                if b != published:
                    mismatches["last"].append((system, attr, task, b, published))

    print(f"\ncells compared: {stats['cells']}")
    print(f"variant A (first match) reproduces published: {stats['A_matches']}/{stats['cells']}")
    print(f"variant B (last  match) reproduces published: {stats['B_matches']}/{stats['cells']}")
    print(f"discriminating cells (A != B): {stats['discriminating_cells']}")
    if discriminating:
        fa = sum(d["first_matches"] for d in discriminating)
        fb = sum(d["last_matches"] for d in discriminating)
        print(f"  in discriminating cells: A matches {fa}, B matches {fb}, "
              f"neither {len(discriminating) - fa - fb}")
        for d in discriminating[:20]:
            print(f"    {d['system']}/{d['file']}: published={d['published']} "
                  f"A={d['first']}{'*' if d['first_matches'] else ''} "
                  f"B={d['last']}{'*' if d['last_matches'] else ''}")

    # ---- derived-field grouping: prediction != source field (full_prediction/raw_output) ----
    derived_rows = Counter()
    source_fields = Counter()
    for (system, stem), rows in files.items():
        for row in rows:
            src = row.get("full_prediction") or row.get("raw_output")
            if src is None:
                continue
            source_fields[system] += 1
            if row["prediction"] != src:
                derived_rows[system] += 1
    derived_systems = sorted(s for s, n in derived_rows.items() if n >= 100)
    print(f"\nsystems with prediction != source field (>=100 rows): {len(derived_systems)} "
          f"-> {derived_systems}")
    print(f"  rows differing: {sum(derived_rows[s] for s in derived_systems)} "
          f"of {sum(source_fields[s] for s in derived_systems)} rows with a source field")

    # ---- winning-rule distribution over all rows (rules 1/4 dead code check) ----
    rule_hits = Counter()
    for (system, stem), rows in files.items():
        for row in rows:
            letter, rule, _ = extract(row["prediction"], "first")
            rule_hits["abstain" if rule is None else rule] += 1
    print(f"\nwinning-rule distribution over {sum(rule_hits.values())} rows "
          f"(0 = direct steps 1-2, 1-5 = regex rules, abstain = no match): "
          f"{dict(sorted(rule_hits.items(), key=lambda kv: str(kv[0])))}")

    # ---- Table 3 cross-validation (independent second referee) ----
    t3 = {"A": 0, "B": 0, "cells": 0, "A_avg": 0, "B_avg": 0, "systems": 0}
    for system in systems:
        hits = mapping[system]
        if len(hits) != 1:
            continue
        name = hits[0]
        t3name = name.replace("MiMo-Audio-Instruct", "MiMo-Audio")
        if t3name not in overall:
            continue
        t3["systems"] += 1
        for j, attr in enumerate(ATTRS):
            a_pair = sum(cell_scores(files[(system, f"{attr}_{task}")], "first") for task in TASKS)
            b_pair = sum(cell_scores(files[(system, f"{attr}_{task}")], "last") for task in TASKS)
            published = overall[t3name][j]
            t3["cells"] += 1
            # Table 3 reports the mean of the two task cells (2 decimals)
            t3["A"] += int(abs(a_pair / 2 - published) <= 0.5)
            t3["B"] += int(abs(b_pair / 2 - published) <= 0.5)
    print(f"\nTable 3 cross-check ({t3['cells']} attribute cells, {t3['systems']} systems): "
          f"A matches {t3['A']}, B matches {t3['B']}")

    # ---- discriminating power split by derived / non-derived systems ----
    groups = {"derived": [s for s in systems if s in derived_systems],
              "non_derived": [s for s in systems if s not in derived_systems]}
    group_stats = {}
    for gname, members in groups.items():
        cells = disc = a_hit = b_hit = 0
        for system in members:
            hits = mapping[system]
            if len(hits) != 1:
                continue
            name = hits[0]
            for j, attr in enumerate(ATTRS):
                for task in TASKS:
                    rows = files[(system, f"{attr}_{task}")]
                    a = cell_scores(rows, "first")
                    b = cell_scores(rows, "last")
                    published = task_tables[task][name][j]
                    cells += 1
                    if a != b:
                        disc += 1
                        a_hit += int(a == published)
                        b_hit += int(b == published)
        group_stats[gname] = {"systems": len(members), "cells": cells,
                              "discriminating_cells": disc,
                              "A_hits": a_hit, "B_hits": b_hit}
        print(f"  group {gname}: {len(members)} systems, {cells} cells, "
              f"{disc} discriminating, A hits {a_hit}, B hits {b_hit}")

    # ---- conflict enumeration: multi-match inside the winning rule ----
    conflicts = []
    for (system, stem), rows in sorted(files.items()):
        for i, row in enumerate(rows, start=1):
            letter_a, rule_a, span_a = extract(row["prediction"], "first")
            letter_b, rule_b, span_b = extract(row["prediction"], "last")
            if letter_a and letter_b and letter_a != letter_b:
                conflicts.append({
                    "system": system, "file": f"{stem}.jsonl", "row": i,
                    "rule": rule_a, "matches": span_a[2] if span_a else None,
                    "reference": row["reference"],
                    "first_letter": letter_a, "last_letter": letter_b,
                    "first_correct": letter_a == row["reference"],
                    "last_correct": letter_b == row["reference"],
                    "prediction_tail": row["prediction"][-90:],
                })
    print(f"\nrows where first != last match (same rule): {len(conflicts)}")
    rule_dist = Counter(c["rule"] for c in conflicts)
    print(f"  winning-rule distribution: {dict(sorted(rule_dist.items()))}")
    flips = sum(1 for c in conflicts if c["first_correct"] != c["last_correct"])
    print(f"  rows whose correctness would flip under last-match: {flips}")
    gem = [c for c in conflicts
           if c["system"] == "Gemini" and c["file"] == "counting_comparison.jsonl"]
    print(f"  in Gemini counting_comparison.jsonl: {len(gem)}")
    for c in gem:
        print(f"    row {c['row']:3d} rule{c['rule']} matches={c['matches']} "
              f"gold={c['reference']} first={c['first_letter']}"
              f"({'✓' if c['first_correct'] else '✗'}) "
              f"last={c['last_letter']}({'✓' if c['last_correct'] else '✗'})")
    for want in (77, 84):
        hit = [c for c in gem if c["row"] == want]
        if hit:
            c = hit[0]
            print(f"  >>> row {want}: rule{c['rule']} with {c['matches']} matches; "
                  f"gold={c['reference']}; first-match takes {c['first_letter']} "
                  f"({'correct' if c['first_correct'] else 'wrong'}), "
                  f"last-match takes {c['last_letter']} "
                  f"({'correct' if c['last_correct'] else 'wrong'})")
            print(f"      tail: {c['prediction_tail']!r}")

    out = {
        "cells_compared": stats["cells"],
        "variant_A_first_match_matches_published": stats["A_matches"],
        "variant_B_last_match_matches_published": stats["B_matches"],
        "discriminating_cells": discriminating,
        "winning_rule_distribution": {str(k): v for k, v in sorted(rule_hits.items(), key=lambda kv: str(kv[0]))},
        "table3_cross_check": t3,
        "derived_systems": derived_systems,
        "derived_rows": {k: derived_rows[k] for k in derived_systems},
        "group_discriminating_power": group_stats,
        "conflicts_total": len(conflicts),
        "conflict_rule_distribution": dict(sorted(rule_dist.items())),
        "conflict_rows_flipping_correctness": flips,
        "conflicts_gemini_counting_comparison": gem,
        "directory_to_printed_name": {k: (v[0] if len(v) == 1 else v) for k, v in mapping.items()},
    }
    Path(__file__).with_name("stats_multimatch.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\nwritten: stats_multimatch.json")


if __name__ == "__main__":
    main()
