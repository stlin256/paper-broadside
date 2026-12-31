"""τ-Knowledge Table 2 audit. Python 3.12+, no dependencies for paper math or JSON.

Run with no options for the six published rows. 'fetch' is the only network step.
'run' reads pinned input files. Only --code imports the separate upstream project.
"""
import argparse
import csv
from collections import Counter, defaultdict
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations
import json
from math import comb
from pathlib import Path
import re
import runpy
import subprocess
import tarfile
import time

HERE = Path(__file__).resolve().parent
PINS = "2eb46bd2025413bf2369f70ad0ce66b4a2b2c1640a4c95bcf2801437cd58b22d"
NAMES = ["gpt-high", "gpt-none", "opus", "sonnet", "pro", "flash"]
COLS = ["gold", "text", "qwen", "bm25", "terminal"]
TERMINAL = [r for r in NAMES if r != "gpt-none"]
KCOLS = ["terminal", "terminal_p2", "terminal_p3", "terminal_p4"]
DEEPSEEK = ["initial-deepseek-enabled", "initial-deepseek-none"]
ORIGINAL = ["initial-" + name for name in NAMES] + DEEPSEEK


def digest(path):
    with path.open("rb") as f:
        h = sha256()
        for chunk in iter(lambda: f.read(2**20), b""):
            h.update(chunk)
        return h.hexdigest()


def pin_inputs(root, groups, fetch=False):
    data = (HERE / "sources.csv").read_text(encoding="utf-8")
    if sha256(data.encode()).hexdigest() != PINS:
        raise ValueError("Wrong sources.csv")
    if fetch:
        root.mkdir(parents=True, exist_ok=True)
    for row in csv.DictReader(data.splitlines()):
        if row["group"] not in groups:
            continue
        path = root / row["name"]
        n = int(row["bytes"])
        if fetch and not path.exists():
            for attempt in range(3):
                print("Fetching", path.name, flush=True)
                res = subprocess.run([
                    "curl", "--disable", "-fsSL", "--proto", "=https",
                    "--connect-timeout", "25", "--max-time", "360",
                    "--max-filesize", str(n + 65536), row["url"]],
                    stdout=subprocess.PIPE)
                if res.returncode == 0 and len(res.stdout) == n:
                    if sha256(res.stdout).hexdigest() != row["sha256"]:
                        raise ValueError("Changed bytes: " + path.name)
                    with path.open("xb") as f:
                        f.write(res.stdout)
                    break
                time.sleep(2 ** attempt)
        if path.stat().st_size != n or digest(path) != row["sha256"]:
            raise ValueError("Mismatched input: " + path.name)


def mean(values):
    return sum(values, F(0)) / len(values)


def rounded(value, digits=6):
    return round(float(value), digits)


def compatible(x, shown, digits=2):
    # Include both half-step endpoints. This is deliberately conservative.
    return abs(x - shown) * (2 * 10**digits) <= 1


def count_if_unique(percent, denominator):
    center = percent * denominator / 100
    k = int(center)
    if denominator >= 10000:
        raise ValueError("This small-denominator check needs N < 10000")
    hits = [i for i in (k, k + 1) if i <= denominator
            and compatible(F(100*i, denominator), percent)]
    return hits[0] if len(hits) == 1 else None


def implied_hist(row):
    # Conditional on n=4 in every task. M[k] counts successful subsets, not trials.
    M = [97] + [count_if_unique(row[c], 97 * comb(4, k))
                for k, c in enumerate(KCOLS, 1)]
    assert None not in M
    h = [sum((-1)**(k-j)*comb(k, j)*M[k] for k in range(j, 5)) for j in range(5)]
    assert min(h) >= 0 and sum(h) == 97
    return h


def check_papers(root, rows):
    """Check data cells against two PDFs and the TeX source. Figure read by eye."""
    def nums(line):
        return [F(v) for v in re.findall(r"\b\d+\.\d{2}\b", line)]

    cells = [rows[n][c] for n in NAMES + ["paper-avg"] for c in COLS]
    app_order = ["opus", "sonnet", "gpt-high", "gpt-none", "flash", "pro"]
    for file in ("icml.pdf", "v1.pdf"):
        def page(i):
            return subprocess.check_output(["pdftotext", "-layout", "-f", str(i),
                                             "-l", str(i), root / file, "-"], text=True)
        main = [nums(line) for line in page(7).splitlines()
                if re.search(r"\b(High|None|Average)\b", line) and len(nums(line)) == 5]
        assert [v for line in main for v in line] == cells
        appendix = [nums(line)[:4] for line in page(27).splitlines()
                    if "Terminal" in line and len(nums(line)) >= 4]
        assert appendix == [[rows[n][c] for c in KCOLS] for n in app_order]
    with tarfile.open(root / "arxiv-source", "r:gz") as archive:
        src = archive.extractfile("main.tex").read().decode("utf-8")
    assert nums("\n".join(src.splitlines()[308:346])) == cells
    return {"per_pdf_table2_cells": len(cells), "per_pdf_terminal_pass_k_cells": 24,
            "arxiv_tex_table2_cells": len(cells), "sierra_figure": "manual reading, file hash checked"}


def check_original(path, rows):
    """Use the public OpenReview attachment, saved by the reader after any site checks."""
    with (HERE / "sources.csv").open(encoding="utf-8", newline="") as f:
        expected = next(r for r in csv.DictReader(f) if r["name"] == "submitted.pdf")
    assert digest(path) == expected["sha256"]
    def page(n):
        return subprocess.check_output(["pdftotext", "-layout", "-f", str(n),
                                        "-l", str(n), path, "-"], text=True).splitlines()
    def values(line):
        return [F(v) for v in re.findall(r"\b\d+\.\d{2}\b",line)]
    old = [values(l) for l in page(6) if len(values(l)) == 5 and
           re.search(r"GPT-5\.2|Claude-4\.5|Gemini-3-|DeepSeek-V3\.2", l)]
    # In the submission, Gold is LAST, not first.
    assert old == [[rows[key][c] for c in COLS[1:] + ["gold"]] for key in ORIGINAL]
    app = [values(l)[0] for l in page(26) if "DeepSeek-V3.2" in l and values(l)]
    order = ["terminal","bm25","text","qwen","gold"]
    assert app == [rows[key][c] for key in DEEPSEEK for c in order]
    return {"submitted_table2_cells": 40, "submitted_table10_deepseek_cells": 10}


def original_pairs(rows):
    # Post-hoc numerical check. Do not assume that trials match between versions.
    def with_pair(pair):
        return [mean([rows[n][c] for n in NAMES + list(pair)]) for c in COLS]
    target = [rows["paper-avg"][c] for c in COLS]
    hits = []
    for pair in combinations(ORIGINAL,2):
        out = with_pair(pair)
        direct = sum(compatible(x,y) for x,y in zip(out,target))
        possible = sum(abs(x-y) <= F(1,100) for x,y in zip(out,target))
        hits.append([*pair, direct, possible])
    return {
        "initial_eight_means": [rounded(mean([rows[n][c] for n in ORIGINAL])) for c in COLS],
        "changed_cells_first_six_same_position": sum(
            rows[n][c] != rows["initial-"+n][c] for n in NAMES for c in COLS),
        "final_six_plus_initial_deepseek_means": list(map(rounded, with_pair(DEEPSEEK))),
        "pairs_tried": len(hits), "all_5_match": [h[:2] for h in hits if h[2] == 5],
        "all_5_with_rounding_allowance": [h[:2] for h in hits if h[3] == 5],
        "best_other_pair_matches": max(h[2] for h in hits if h[:2] != DEEPSEEK),
        "single_denominator_388_supports_initial_ds_enabled_terminal":
            count_if_unique(rows[DEEPSEEK[0]]["terminal"],388) is not None}


def table_math(rows):
    avg, chart = rows["paper-avg"], rows["sierra-figure"]
    vals = {c: [rows[m][c] for m in NAMES] for c in COLS}
    report = {}
    for c, col in vals.items():
        m = mean(col)
        # The means and the underlying printed entries can EACH have 0.005 pp error.
        gap = abs(m - avg[c])
        fields = {
            "six_row_sum": rounded(sum(col)),
            "equal_mean": rounded(m),
            "printed": rounded(avg[c]),
            "equal_minus_printed_pp": rounded(m - avg[c]),
            "rounding_overlap": gap <= F(1, 100),
            "average_five_model_names": rounded(mean([mean(col[:2])] + col[2:])),
            "with_table13_older_models": rounded(mean(col + [
                rows["older-4.1"][c], rows["older-4o"][c]]))}
        if c in chart:
            fields["sierra_label"] = rounded(chart[c])
            fields["agrees_at_one_decimal"] = compatible(m, chart[c], 1)
        report[c] = fields

    # A common set of nonnegative weights would preserve each linear combination.
    # Both sides have uncertainty of ||coeff||_1 * 0.005 percentage points.
    def witness(coeff):
        def dot(row):
            return sum(w*row[c] for c, w in zip(COLS, coeff, strict=True))
        scores = [dot(rows[m]) for m in NAMES]
        radius = F(sum(map(abs, coeff)), 200)
        return dict(coeff=coeff, rows=list(map(rounded, scores)), average_row=rounded(dot(avg)),
                    minimum_after_rounding=rounded(min(scores)-radius),
                    average_upper_after_rounding=rounded(dot(avg)+radius),
                    impossible=dot(avg)+radius < min(scores)-radius)

    t = vals["terminal"]
    q = vals["qwen"]
    inferred = [count_if_unique(x, 388) for x in t]
    need = count_if_unique(avg["terminal"], 6*388)
    other_five = sum(v for key,v in zip(NAMES,inferred) if key in TERMINAL)
    possible = [n for n in range(1, 12) if all(
        count_if_unique(avg[c], n*388) is not None for c in COLS)]
    return {
        "row_order": NAMES, "method_order": COLS, "percent": report,
        "version_comparison": original_pairs(rows),
        "terminal_over_qwen_pp": {
            "printed": rounded(avg["terminal"]-avg["qwen"]),
            "six_equal": rounded(mean(t)-mean(q))},
        "terminal_wins_among_four": sum(
            rows[m]["terminal"] > max(rows[m][c] for c in COLS[1:4]) for m in NAMES),
        "common_weights_all_columns": witness([1, -6, 4, 1, 1]),
        "common_weights_retrieval_only": witness([0, -14, 1, 11, 4]),
        "conditional_on_97_times_4": {
            "terminal_counts_from_cells": inferred,
            "terminal_0_to_4_histograms_from_cells": {m: implied_hist(rows[m]) for m in NAMES},
            "successes_for_printed_mean": need,
            "gpt_none_needed_for_printed_mean": need-other_five,
            "gpt_none_needed_pct": rounded(F(100*(need-other_five), 388)),
            "compatible_group_counts_1_to_11_for_all_columns": possible}}


def enumerate_scores(groups):
    # Independent direct subset enumeration, using exact rational arithmetic.
    out = []
    for k in range(1, min(map(len, groups))+1):
        ratios = []
        for outcomes in groups:
            indicators = [int(all(part)) for part in combinations(outcomes, k)]
            ratios.append(mean(indicators))
        out.append(100*mean(ratios))
    return out


def trajectory(root, key, rows, official=None):
    path = root / (key+".json")
    meta = json.loads((root / ("submission-"+key+".json")).read_bytes())
    data = json.loads(path.read_bytes())
    info, sims = data["info"], data["simulations"]
    assert info["environment_info"]["domain_name"] == "banking_knowledge"
    assert info["num_trials"] == 4 and len(data["tasks"]) == 97
    assert info["user_info"]["llm"] == "gpt-5.2"
    cfg = info["retrieval_config"]
    assert (key in TERMINAL) == (cfg == "terminal_use")
    tids = {t["id"] for t in data["tasks"]}
    assert len(tids) == 97 and tids == {s["task_id"] for s in sims}
    assert len(set((s["task_id"],s["trial"]) for s in sims)) == len(sims)
    per_task = defaultdict(list)
    reasons = Counter()
    for s in sims:
        reasons[s["termination_reason"]] += 1
        if s["termination_reason"] == "infrastructure_error":
            continue
        value = s["reward_info"]["reward"]
        assert value in (0, 1)
        per_task[s["task_id"]].append(int(value))
    assert len(per_task) == 97
    groups = list(per_task.values())
    pts = enumerate_scores(groups)
    record = {
        "retrieval": cfg, "model": info["agent_info"]["llm"],
        "stored_commit": info.get("git_commit"), "stored_seed": info.get("seed"),
        "metadata_retrieval": meta["results"]["banking_knowledge"]["retrieval_config"],
        "trials": len(sims), "termination": dict(sorted(reasons.items())),
        "successes": sum(map(sum,groups)), "tasks": len(groups),
        "n_per_task": dict(sorted(Counter(map(len,groups)).items())),
        "pass_k_pct": list(map(rounded, pts))}
    if key in TERMINAL:
        hist = [sum(sum(g) == k for g in groups) for k in range(5)]
        assert all(len(g)==4 for g in groups) and len(sims)==388
        assert hist == implied_hist(rows[key])
        assert all(compatible(p, rows[key][c]) for p,c in zip(pts, KCOLS, strict=True))
        assert all(compatible(p, F(str(meta["results"]["banking_knowledge"][f"pass_{k}"])))
                   for k,p in enumerate(pts,1))
        record.update(hist=hist, paper_cells_matched=4)
    if official:
        record["official"] = official(path, data, pts, key)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", nargs="?", choices=["paper", "fetch", "run"], default="paper")
    parser.add_argument("root", nargs="?", type=Path)
    parser.add_argument("--all", action="store_true", help="Include the three excluded controls")
    parser.add_argument("--papers", action="store_true", help="Also fetch/check versions and figure")
    parser.add_argument("--original", type=Path, help="Local OpenReview original PDF, with pdftotext")
    parser.add_argument("--code", type=Path, help="Import the pinned tau2 checkout for a second pass")
    a = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Do not disable assertions")
    with (HERE / "cells.csv").open(encoding="utf-8",newline="") as f:
        rows = {r["row"]: {k:F(v) for k,v in r.items() if k!="row" and v}
                for r in csv.DictReader(f)}
    answer = {"table": table_math(rows)}
    if a.original and a.step != "fetch":
        answer["original"] = check_original(a.original, rows)
    if a.step != "paper":
        if a.root is None:
            parser.error("supply a directory")
        groups = {"terminal","metadata"}
        if a.all:
            groups.add("other")
        if a.papers:
            groups.add("paper")
        pin_inputs(a.root, groups, fetch=a.step=="fetch")
        if a.step=="fetch":
            return
        if a.papers:
            answer["source_checks"] = check_papers(a.root, rows)
        official = None
        if a.code:
            official = runpy.run_path(str(HERE/"official.py"))["loader"](a.code)
        labels = TERMINAL + (["gpt-none","glm","qwen"] if a.all else [])
        answer["records"] = {key:trajectory(a.root,key,rows,official) for key in labels}
        files = [answer["records"][key] for key in TERMINAL]
        answer["terminal_only"] = {"total": sum(x["trials"] for x in files),
                                   "successes": sum(x["successes"] for x in files),
                                   "matched_cells": sum(x["paper_cells_matched"] for x in files)}
    print(json.dumps(answer, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
