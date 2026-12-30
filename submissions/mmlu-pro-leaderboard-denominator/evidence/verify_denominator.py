#!/usr/bin/env python3
"""Verify MMLU-Pro leaderboard denominator claims.

Paper locations verified on arXiv:2406.01574v6 PDF:
  - p.5, Section 4 (`Experimental Setup`), `Answer Extraction` paragraph (no sub-numbering);
    p.5 also has Table 1 (`Distribution of Issues Identified during the Expert Review Process`).
  - p.6, Table 2 (`Models Performance on MMLU-Pro, CoT`) - main model results table.
  - p.14, Table 5 (`Distribution of Question Origin Across Different Disciplines`,
    `subjects_src_distribution_table`) - 14 category question totals summing to 12,032.

Pure Python 3 standard library (tested on 3.9.6 and 3.11). No GPU, no network calls to
model APIs. All external inputs are pinned to immutable commit URLs and checked by SHA-256.

Usage (from submissions/mmlu-pro-leaderboard-denominator/):
    python3 evidence/verify_denominator.py
    python3 evidence/verify_denominator.py --cache-dir /path/to/cache --offline
    python3 evidence/verify_denominator.py --proxy socks5h://127.0.0.1:13659

Default cache directory is <system temp>/mmlupro-denominator-cache so running this script
never writes untracked files inside the repository.
"""

import argparse
import ast
import collections
import contextlib
import csv
import hashlib
import io
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import types
import urllib.request
import zipfile

REPO_SHA = "f418b116db00b065c2aea046518d8fcf74d39872"
LB_HF_SHA = "4623b7c68d2276218d487464b0608dc978f4b301"
DATA_HF_SHA = "b189ec765aa7ed75c8acfea42df31fdae71f97be"
DATA_PARQUET_SHA256 = "0e24a191921c2f453518a537a8b2117bd137e7714d4ef1565e9ba06c1ecb9ad8"

GH_RAW = "https://raw.githubusercontent.com/TIGER-AI-Lab/MMLU-Pro/{sha}/{path}"

SOURCES = {
    "results.csv": (
        "https://huggingface.co/datasets/TIGER-Lab/mmlu_pro_leaderboard_submission/resolve/"
        + LB_HF_SHA + "/results.csv",
        "3ba62dcde6605128d0bef50042c23bec8bf420943b678c362ef74e0904cf6db8",
    ),
    "evaluate_from_api.py": (
        GH_RAW.format(sha=REPO_SHA, path="evaluate_from_api.py"),
        "6e00c0d57ed307b9e707b712ea796fbd2286c6d21889cd63bb58090fa72c5a99",
    ),
    "model_outputs_DeepSeek-Coder-V2_5shots.zip": (
        GH_RAW.format(sha=REPO_SHA, path="eval_results/model_outputs_DeepSeek-Coder-V2_5shots.zip"),
        "7a1cb6f4f2dbb89c98d42c339f1b4008e8c33c5d48370822beef6826016a13d0",
    ),
    "model_outputs_gemini-1.5-pro-002_5shots.zip": (
        GH_RAW.format(sha=REPO_SHA, path="eval_results/model_outputs_gemini-1.5-pro-002_5shots.zip"),
        "7d95c116e999dc15012d753e871bbbc8fd4e74b9feb49b992ea55247576af370",
    ),
    "model_outputs_gemini-1.5-flash-002_5shots.zip": (
        GH_RAW.format(sha=REPO_SHA, path="eval_results/model_outputs_gemini-1.5-flash-002_5shots.zip"),
        "fed3caed9a9c1bfc7da74e5116f70ffdb9023794d1677eb2f7d48a2a4adec2e7",
    ),
    "model_outputs_claude-3.5-sonnet_5shots.zip": (
        GH_RAW.format(sha=REPO_SHA, path="eval_results/model_outputs_claude-3.5-sonnet_5shots.zip"),
        "75694e83610ffa500531a34d28a82fa93062eaa284b134427ea69055e816ca60",
    ),
    "model_outputs_claude-3-5-haiku-20241022_5shots.json.zip": (
        GH_RAW.format(sha=REPO_SHA, path="eval_results/model_outputs_claude-3-5-haiku-20241022_5shots.json.zip"),
        "35691b87e241a159894feb754a6ff6102d9c21c6dc99d2fbd3b34a371daf0e29",
    ),
}

# (lowercase category key, CSV column name, Total Number printed in paper Table 5
# (`subjects_src_distribution_table`), arXiv:2406.01574v6 PDF p.14)
CATEGORY_SPEC = [
    ("biology", "Biology", 717),
    ("business", "Business", 789),
    ("chemistry", "Chemistry", 1132),
    ("computer science", "Computer Science", 410),
    ("economics", "Economics", 844),
    ("engineering", "Engineering", 969),
    ("health", "Health", 818),
    ("history", "History", 381),
    ("law", "Law", 1101),
    ("math", "Math", 1351),
    ("philosophy", "Philosophy", 499),
    ("physics", "Physics", 1299),
    ("psychology", "Psychology", 798),
    ("other", "Other", 924),
]

ARCHIVES_TO_CHECK = [
    ("DeepSeek-Coder-V2-Instruct", "model_outputs_DeepSeek-Coder-V2_5shots.zip"),
    ("Gemini-1.5-Pro-002", "model_outputs_gemini-1.5-pro-002_5shots.zip"),
    ("Gemini-1.5-Flash-002", "model_outputs_gemini-1.5-flash-002_5shots.zip"),
    ("Claude-3.5-Sonnet (2024-06-20)", "model_outputs_claude-3.5-sonnet_5shots.zip"),
    ("Claude-3-5-Haiku-20241022", "model_outputs_claude-3-5-haiku-20241022_5shots.json.zip"),
]


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def ensure_sources(cache_dir, offline, proxy):
    cache_dir.mkdir(parents=True, exist_ok=True)
    for name, (url, expected) in sorted(SOURCES.items()):
        path = cache_dir / name
        if path.exists() and sha256_bytes(path.read_bytes()) == expected:
            continue
        if offline:
            raise SystemExit("Offline cache miss or SHA-256 mismatch for: " + name)
        print("[download] " + url)
        if proxy:
            subprocess.run(
                ["curl", "-fL", "--retry", "3", "--max-time", "120",
                 "--proxy", proxy, url, "-o", str(path) + ".part"],
                check=True,
            )
            os.replace(str(path) + ".part", path)
        else:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=120) as resp:
                data = resp.read()
            path.write_bytes(data)
        got = sha256_bytes(path.read_bytes())
        if got != expected:
            raise SystemExit("SHA-256 mismatch for {}: got {}, expected {}".format(name, got, expected))
    # Final check over all inputs (including pre-existing cache files).
    for name, (_, expected) in sorted(SOURCES.items()):
        got = sha256_bytes((cache_dir / name).read_bytes())
        assert got == expected, (name, got, expected)
    print("[ok] All {} pinned inputs verified by SHA-256 (cache files named in script header)."
          .format(len(SOURCES)))
    print("     HF test.parquet source for evidence/hf_test_index.csv:")
    print("       https://huggingface.co/datasets/TIGER-Lab/MMLU-Pro/resolve/{}/data/test-00000-of-00001.parquet"
          .format(DATA_HF_SHA))
    print("       SHA-256(test.parquet) = " + DATA_PARQUET_SHA256)


def load_hf_index(index_path):
    by_qid = {}
    cat_counts = collections.Counter()
    with open(index_path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            qid = int(row["question_id"])
            assert qid not in by_qid, "duplicate qid in index"
            by_qid[qid] = (
                row["category"], row["answer"], row["q_sha256_16"],
                row["q_ws_sha256_16"],
                row["opt_ws_sha256_16_list"].split(";") if row["opt_ws_sha256_16_list"] else [],
            )
            cat_counts[row["category"]] += 1
    assert len(by_qid) == 12032, len(by_qid)
    paper_n = {k: n for k, _, n in CATEGORY_SPEC}
    assert dict(cat_counts) == paper_n, (dict(cat_counts), paper_n)
    assert sum(paper_n.values()) == 12032
    print("[ok] evidence/hf_test_index.csv: 12,032 unique question_ids; all 14 per-category counts "
          "match paper Table 5 (`subjects_src_distribution_table`, v6 PDF p.14) exactly.")
    return by_qid, paper_n


def load_archive(zip_path):
    with zipfile.ZipFile(str(zip_path)) as zf:
        names = [n for n in zf.namelist()
                 if n.endswith(".json") and "__MACOSX" not in n
                 and not os.path.basename(n).startswith("._")
                 and os.path.basename(n) != "summary.json"]
        rows = []
        non_dict = []
        for nm in names:
            obj = json.loads(zf.read(nm).decode("utf-8"))
            if isinstance(obj, list):
                for x in obj:
                    if isinstance(x, dict) and "pred" in x and "answer" in x:
                        rows.append(x)
                    else:
                        non_dict.append(x)
    by_qid = {}
    for r in rows:
        by_qid[int(r["question_id"])] = r
    return rows, by_qid, non_dict


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cache-dir", default=None)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--proxy", default=None,
                        help="Optional proxy URL for curl download fallback, e.g. socks5h://127.0.0.1:13659")
    args = parser.parse_args()

    cache_dir = pathlib.Path(args.cache_dir) if args.cache_dir else (
        pathlib.Path(tempfile.gettempdir()) / "mmlupro-denominator-cache"
    )
    here = pathlib.Path(__file__).resolve().parent
    ensure_sources(cache_dir, args.offline, args.proxy)
    hf_by_qid, paper_n = load_hf_index(here / "hf_test_index.csv")

    with open(cache_dir / "results.csv", newline="", encoding="utf-8") as f:
        lb_rows = list(csv.DictReader(f))
    assert len(lb_rows) == 262, len(lb_rows)
    print("[ok] results.csv loaded: {} leaderboard rows (sorted on Space by `Overall` descending, "
          "Space utils.py L101-106).".format(len(lb_rows)))

    print("\n" + "=" * 78)
    print("PART 1. Leaderboard CSV values vs archived per-question `pred` counts")
    print("=" * 78)

    for model_name, zip_name in ARCHIVES_TO_CHECK:
        idx_matches = [i for i, r in enumerate(lb_rows) if r["Models"] == model_name]
        assert len(idx_matches) == 1, (model_name, idx_matches)
        lb_row = lb_rows[idx_matches[0]]
        rows, by_qid, non_dict = load_archive(cache_dir / zip_name)

        # Compute category counts using HF category at matching question_id when available,
        # and verify it agrees with archive's own category field.
        # n_answered ("n_ans") = number of archived entry objects present for the item;
        # it INCLUDES records whose `pred` is null (pred=None is counted in n_ans and is
        # never equal to `answer`, hence counted wrong in `corr`).
        cat_n_ans = collections.Counter()
        cat_corr = collections.Counter()
        null_pred_cnt = 0
        lbl_diff_cnt = 0
        naive_letter_corr = 0
        reorder_same_corr_n = 0
        reorder_old_corr = 0
        reorder_naive_corr = 0
        other_letter_chg_n = 0
        same_q_same_order_opts_n = 0
        same_q_old_corr = 0
        same_q_naive_corr = 0
        rest_nonpure_n = 0
        rest_nonpure_old_corr = 0
        rest_nonpure_naive_corr = 0
        text_mapped_corr = 0
        unmapped_reasons = collections.Counter()
        q_in_hf = 0
        raw_q_match = 0
        ws_q_match = 0
        for qid, r in by_qid.items():
            acat = r["category"].lower()
            a_opts = ast.literal_eval(r["options"]) if isinstance(r["options"], str) else r["options"]
            a_norm_hashes = [sha256_bytes("".join(str(o).split()).encode("utf-8"))[:16] for o in a_opts]
            a_ans_idx = ord(r["answer"]) - ord("A")  # scoring compares answer letters, so use letter index
            if qid in hf_by_qid:
                q_in_hf += 1
                hcat, hans, hqhash, hqws, hopt_hashes = hf_by_qid[qid]
                assert acat == hcat, (model_name, qid, acat, hcat)
                cat = hcat
                if sha256_bytes(r["question"].encode("utf-8"))[:16] == hqhash:
                    raw_q_match += 1
                if sha256_bytes("".join(str(r["question"]).split()).encode("utf-8"))[:16] == hqws:
                    ws_q_match += 1
                h_ans_idx = ord(hans) - ord("A")

                # Cross-version letter comparison metrics (for diagnosis only; NOT label-errata attribution):
                if r["answer"] != hans:
                    lbl_diff_cnt += 1
                    an_list = a_norm_hashes
                    hn_list = hopt_hashes
                    q_ws_same = (sha256_bytes("".join(str(r["question"]).split()).encode("utf-8"))[:16] == hqws)
                    distinct_opts = len(set(an_list)) == len(an_list) and len(set(hn_list)) == len(hn_list)
                    same_multiset = sorted(an_list) == sorted(hn_list)
                    order_differs = an_list != hn_list
                    same_correct_opt_text = a_norm_hashes[a_ans_idx] == hopt_hashes[h_ans_idx]
                    if (q_ws_same and distinct_opts and same_multiset and order_differs and same_correct_opt_text):
                        reorder_same_corr_n += 1
                        reorder_old_corr += int(r["pred"] == r["answer"])
                        reorder_naive_corr += int(r["pred"] is not None and r["pred"] == hans)
                    else:
                        other_letter_chg_n += 1
                        # Count subgroups purely by condition, without inferring any cause:
                        if q_ws_same and a_norm_hashes == hopt_hashes:
                            same_q_same_order_opts_n += 1
                            same_q_old_corr += int(r["pred"] == r["answer"])
                            same_q_naive_corr += int(r["pred"] is not None and r["pred"] == hans)
                        else:
                            rest_nonpure_n += 1
                            rest_nonpure_old_corr += int(r["pred"] == r["answer"])
                            rest_nonpure_naive_corr += int(r["pred"] is not None and r["pred"] == hans)
                if r["pred"] is not None and r["pred"] == hans:
                    naive_letter_corr += 1

                # Option-text mapping of `pred` from archive option list into current HF option list:
                if r["pred"] is None:
                    unmapped_reasons["pred_null"] += 1
                else:
                    pidx = ord(r["pred"]) - ord("A")
                    if not (0 <= pidx < len(a_norm_hashes)):
                        unmapped_reasons["pred_letter_outside_archive_options"] += 1
                    else:
                        ph = a_norm_hashes[pidx]
                        matches = [i for i, hh in enumerate(hopt_hashes) if hh == ph]
                        if len(matches) == 1:
                            if matches[0] == h_ans_idx:
                                text_mapped_corr += 1
                        elif len(matches) == 0:
                            unmapped_reasons["no_match_in_hf_options"] += 1
                        else:
                            unmapped_reasons["multiple_matches_in_hf_options"] += 1
            else:
                cat = acat
            cat_n_ans[cat] += 1
            if r["pred"] is not None and r["pred"] == r["answer"]:
                cat_corr[cat] += 1
            if r["pred"] is None:
                null_pred_cnt += 1

        u = sum(cat_n_ans.values())
        assert u == len(by_qid), (u, len(by_qid))
        tot_corr = sum(cat_corr.values())

        # Verify every one of the 15 published CSV numbers equals round(corr / n_answered, 4)
        exact_overall_ans = (float(lb_row["Overall"]) == round(tot_corr / u, 4))
        exact_15_ans = exact_overall_ans
        max_err_ans = abs(tot_corr / u - float(lb_row["Overall"]))
        for ckey, ccol, _n_paper in CATEGORY_SPEC:
            v_ans = cat_corr[ckey] / cat_n_ans[ckey]
            err = abs(v_ans - float(lb_row[ccol]))
            max_err_ans = max(max_err_ans, err)
            if float(lb_row[ccol]) != round(v_ans, 4):
                exact_15_ans = False

        print("\nModel on leaderboard: {}  (Data Source = {}, Model Size(B) = {})".format(
            model_name, lb_row["Data Source"], lb_row["Model Size(B)"]))
        print("  Archive zip: {} -> {} JSON rows, {} unique question_id, {} non-dict items "
              "(e.g. stray strings); question_id in HF test: {}; raw question SHA-256 match: {}; "
              "ws-stripped question SHA match: {}; stored pred=null rows "
              "(counted in n_answered and wrong in corr): {}".format(
                  zip_name, len(rows), len(by_qid), len(non_dict), q_in_hf, raw_q_match, ws_q_match, null_pred_cnt))
        print("  Leaderboard match to round(corr / n_answered, 4): Overall={}, all 15/15 columns={}, "
              "max |ratio - CSV| = {:.2e}".format(exact_overall_ans, exact_15_ans, max_err_ans))
        assert exact_15_ans, "Expected 15/15 exact 4-decimal match on corr/n_answered"

        if model_name != "DeepSeek-Coder-V2-Instruct":
            full_ov = tot_corr / 12032
            diffs = []
            for ckey, ccol, n_paper in CATEGORY_SPEC:
                v_full_pct = 100.0 * cat_corr[ckey] / n_paper
                v_ans_pct = 100.0 * cat_corr[ckey] / cat_n_ans[ckey]
                diffs.append((abs(v_full_pct - v_ans_pct), ccol, v_ans_pct, v_full_pct,
                              cat_n_ans[ckey], n_paper))
            worst = max(diffs, key=lambda x: x[0])
            print(
                f"  Sensitivity analysis (missing items scored as wrong, denominator 12,032): LB Overall={lb_row['Overall']} vs corr/12032={round(full_ov, 4)} "
                f"({100.0 * full_ov:.4f}%, diff {100.0 * (full_ov - tot_corr / u):+.4f} pp); "
                f"max subject diff = {worst[0]:.4f} pp on {worst[1]} "
                f"(LB col {lb_row[worst[1]]}, answered {worst[4]}/{worst[5]} = {worst[2]:.4f}%, full-denom = {worst[3]:.4f}%)"
            )

        if model_name == "DeepSeek-Coder-V2-Instruct":
            print("\n  Full table for {}:".format(model_name))
            print("  {:<18s} {:>6s} {:>6s} {:>6s} {:>7s} {:>9s} {:>9s} {:>9s} {:>10s}".format(
                "Column", "HF_n", "ans_n", "corr", "miss%", "LB CSV", "corr/ans%", "full/HF%", "full/4dec"))
            assert paper_n and cat_n_ans
            reweighted_expected_corr = 0.0
            for ckey, ccol, n_paper in CATEGORY_SPEC:
                n_ans = cat_n_ans[ckey]
                corr = cat_corr[ckey]
                assert 0 < n_ans <= n_paper
                miss_pct = 100.0 * (n_paper - n_ans) / n_paper
                v_ans_pct = 100.0 * corr / n_ans
                v_full_pct = 100.0 * corr / n_paper
                v_full_r4 = round(corr / n_paper, 4)
                print("  {:<18s} {:>6d} {:>6d} {:>6d} {:>6.2f}% {:>9.4f} {:>8.4f}% {:>8.4f}% {:>10.4f}".format(
                    ccol, n_paper, n_ans, corr, miss_pct, float(lb_row[ccol]),
                    v_ans_pct, v_full_pct, v_full_r4))
                reweighted_expected_corr += (corr / n_ans) * n_paper

            full_overall = tot_corr / 12032
            pub_overall = float(lb_row["Overall"])
            micro_ans = tot_corr / u
            print("  Overall: pub CSV = {}; micro over answered = {} / {} = {:.4f}% -> round4 {}".format(
                lb_row["Overall"], tot_corr, u, 100.0 * micro_ans, round(micro_ans, 4)))
            print("           Sensitivity analysis - full 12,032 denominator (unrecorded items scored wrong; "
                  "historical dropout cause and would-be answers unknown) = {} / 12032 = {:.4f}% -> round4 {}".format(
                      tot_corr, 100.0 * full_overall, round(full_overall, 4)))
            print("           exact difference (full minus answered-micro) = {:+.4f} pp; "
                  "on 4-decimal CSV grid: {} - {} = {:+.4f}".format(
                      100.0 * (full_overall - micro_ans),
                      round(full_overall, 4), round(pub_overall, 4),
                      round(full_overall, 4) - round(pub_overall, 4)))
            reweighted = reweighted_expected_corr / 12032
            print("  Sensitivity analysis - category-size-reweighted estimate (assumes missing items score at "
                  "answered peers' rate within category; not a measured historical result):")
            print("           {:.4f}% -> round4 {}; exact diff vs answered-micro = {:+.4f} pp, "
                  "on 4-decimal CSV grid vs pub = {:+.4f}".format(
                      100.0 * reweighted, round(reweighted, 4),
                      100.0 * (reweighted - micro_ans), round(reweighted, 4) - round(pub_overall, 4)))

            others = [float(r["Overall"]) for i, r in enumerate(lb_rows) if i != idx_matches[0]]

            def comp_rank(v):
                return 1 + sum(1 for ov in others if ov > v + 1e-12)

            rk_pub = comp_rank(pub_overall)
            rk_full = comp_rank(round(full_overall, 4))
            rk_rew = comp_rank(round(reweighted, 4))
            # Rounding to the leaderboard's 4-decimal grid must not itself change the ranks:
            assert comp_rank(full_overall) == rk_full and comp_rank(reweighted) == rk_rew
            n_between = sum(1 for ov in others if round(full_overall, 4) < ov < pub_overall)
            print("  Leaderboard competition rank (1 + count of strictly larger Overall among other {} rows):".format(
                len(others)))
            print("           published {:.4f}: rank {}; full-denominator round4 {:.4f}: rank {}; "
                  "category-reweighted round4 {:.4f}: rank {}".format(
                      pub_overall, rk_pub, round(full_overall, 4), rk_full, round(reweighted, 4), rk_rew))
            print("           models with Overall strictly between {:.4f} and {:.4f}: {}".format(
                round(full_overall, 4), pub_overall, n_between))
            print("  Cross-version comparison on the same {} present items vs current HF test.parquet:".format(u))
            print("    Answer-letter differences: {} (these are NOT all label errata!). Breakdown of letter differences:".format(
                lbl_diff_cnt))
            assert lbl_diff_cnt == reorder_same_corr_n + other_letter_chg_n
            print("      - pure option re-ordering (same question modulo whitespace, distinct options, same option "
                  "multiset, changed order, identical correct option text): {} items; old-label correct = {}, "
                  "naive new-letter comparison correct = {}".format(
                      reorder_same_corr_n, reorder_old_corr, reorder_naive_corr))
            assert same_q_same_order_opts_n + rest_nonpure_n == other_letter_chg_n
            print("      - other answer-letter changes not meeting pure-reorder condition "
                  "(other letter changes, residual group; no cause inferred): {} items; "
                  "old-label correct = {}, naive new-letter correct = {}".format(
                      other_letter_chg_n, same_q_old_corr + rest_nonpure_old_corr,
                      same_q_naive_corr + rest_nonpure_naive_corr))
            print("          subgroup with q_ws_same and an_list == hn_list (identical ws-stripped question "
                  "and ordered option texts): {} items (old-label correct = {}, naive new-letter correct = {})".format(
                      same_q_same_order_opts_n, same_q_old_corr, same_q_naive_corr))
            print("          remaining subgroup not meeting that condition: {} items "
                  "(old-label correct = {}, naive new-letter correct = {})".format(
                      rest_nonpure_n, rest_nonpure_old_corr, rest_nonpure_naive_corr))
            print("    (A) Naive cross-version LETTER comparison (`pred == hf_answer_letter`): correct = {} -> "
                  "answered-micro {:.4f}%, over-12032 {:.4f}% (round4 {}). Do NOT attribute its gap to label errata.".format(
                      naive_letter_corr, 100.0 * naive_letter_corr / u, 100.0 * naive_letter_corr / 12032,
                      round(naive_letter_corr / 12032, 4)))
            total_unmapped = sum(unmapped_reasons.values())
            assert text_mapped_corr + total_unmapped <= u
            print("    (B) OPTION-TEXT mapping of `pred` (normalize option text with ''.join(s.split()), unique match "
                  "into HF options, unmapped treated as wrong): correct = {}; unmapped breakdown = {}".format(
                      text_mapped_corr, dict(sorted(unmapped_reasons.items()))))
            print("          total unmapped = {} (uniquely mapped = {}), where pred=null accounts for {}".format(
                total_unmapped, u - total_unmapped, null_pred_cnt))
            print("          option-text-mapped on answered {u}: {:.4f}%; sensitivity on full 12032 denominator: "
                  "{}/12032 = {:.4f}% (round4 {})".format(
                      100.0 * text_mapped_corr / u, text_mapped_corr, 100.0 * text_mapped_corr / 12032,
                      round(text_mapped_corr / 12032, 4), u=u))

            # Missing question_id contiguous block summary for chemistry and engineering
            missing_qids = sorted(q for q in hf_by_qid if q not in by_qid)
            runs = []
            for q in missing_qids:
                if not runs or q != runs[-1][1] + 1:
                    runs.append([q, q])
                else:
                    runs[-1][1] = q
            top_runs = sorted(runs, key=lambda x: -(x[1] - x[0] + 1))[:4]
            print("           missing question_id count = {}, in {} contiguous runs; top 4 runs (inclusive, "
                  "category mix):".format(len(missing_qids), len(runs)))
            for a, b in top_runs:
                mix = collections.Counter(hf_by_qid[q][0] for q in range(a, b + 1))
                print("             {}..{} ({} qids): {}".format(a, b, b - a + 1, dict(mix)))

        # Sensitivity to re-extracting pred from archived model_outputs via pinned repo extract_answer
        # is computed in PART 2 below for DeepSeek.

    print("\n" + "=" * 78)
    print("PART 2. Execute unmodified pinned evaluate_from_api.py (only network/dataset stubbed)")
    print("=" * 78)
    run_pinned_module_test(cache_dir / "evaluate_from_api.py")


def run_pinned_module_test(py_path):
    src = py_path.read_text(encoding="utf-8")

    # Stub only third-party provider/data imports so the unmodified source executes.
    def stub_pkg(name):
        m = types.ModuleType(name)
        m.__path__ = []
        sys.modules[name] = m
        return m

    g = stub_pkg("google")
    gg = types.ModuleType("google.generativeai")
    g.generativeai = gg
    sys.modules["google.generativeai"] = gg

    ai21 = stub_pkg("ai21")
    ai21.AI21Client = type("AI21Client", (), {})
    ai21m = stub_pkg("ai21.models")
    ai21mc = types.ModuleType("ai21.models.chat")
    for k in ("ChatMessage", "ResponseFormat", "DocumentSchema",
              "FunctionToolDefinition", "ToolDefinition", "ToolParameters"):
        setattr(ai21mc, k, type(k, (), {}))
    ai21m.chat = ai21mc
    sys.modules["ai21.models.chat"] = ai21mc

    for name in ("openai", "anthropic", "datasets", "tqdm", "requests"):
        sys.modules[name] = types.ModuleType(name)
    sys.modules["openai"].OpenAI = type("OpenAI", (), {})
    sys.modules["openai"].api_key = None
    sys.modules["anthropic"].Anthropic = type("Anthropic", (), {})
    sys.modules["datasets"].load_dataset = lambda *a, **k: None
    sys.modules["tqdm"].tqdm = lambda it, **k: it
    sys.modules["requests"].post = lambda *a, **k: None

    ns = {"__name__": "mmlu_pro_api_pinned", "__file__": str(py_path)}
    exec(compile(src, str(py_path), "exec"), ns)

    questions = [
        {"question_id": i, "question": "Q{}".format(i), "options": ["x", "y"],
         "answer": "A", "answer_index": 0, "category": "math", "src": "synthetic",
         "cot_content": "step"}
        for i in range(10)
    ]
    ns["load_mmlu_pro"] = lambda: ({"math": questions}, {"math": questions[:1]})
    ns["get_client"] = lambda: object()
    ns["args"] = argparse.Namespace(output_dir=".", model_name="gpt-4o")

    def scenario(error_qids):
        def fake_call_api(client, prompt, inputs):
            qid = int(re.search(r"^Question: Q(\d+)$", inputs, re.M).group(1))
            if qid in error_qids:
                raise RuntimeError("simulated API failure")
            ans = "A" if qid < 5 else "B"
            return "The answer is ({}).".format(ans)
        ns["call_api"] = fake_call_api
        with tempfile.TemporaryDirectory() as td:
            ns["args"].output_dir = td
            err = None
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    ns["evaluate"](["math"])
            except Exception as e:
                err = type(e).__name__
            sp = os.path.join(td, "math_summary.json")
            rp = os.path.join(td, "math_result.json")
            summ = json.load(open(sp)) if os.path.exists(sp) else None
            res = json.load(open(rp)) if os.path.exists(rp) else []
            return err, (summ["total"] if summ else None), len(res)

    cases = [
        ("control, 0 API errors (true acc = 5/10 = 0.5000)", set(), (None, 5.0, 5.0, 10)),
        ("4 API errors on wrong items q6-q9", {6, 7, 8, 9}, (None, 5.0, 1.0, 6)),
        ("4 API errors on right items q0-q3", {0, 1, 2, 3}, (None, 1.0, 5.0, 6)),
    ]
    for label, errs, expected in cases:
        err, tot, n_rows = scenario(errs)
        assert err is None and (tot["corr"], tot["wrong"], n_rows) == expected[1:], (label, err, tot, n_rows)
        print("  [{}] -> result rows={}, summary corr={}, wrong={}, acc={:.4f} (summary has no question-count field: keys={})".format(
            label, n_rows, tot["corr"], tot["wrong"], tot["acc"], sorted(tot.keys())))
    err, tot, n_rows = scenario(set(range(10)))
    assert err == "ZeroDivisionError" and tot is None and n_rows == 0
    print("  [all 10 API errors] -> {} raised at save_summary total_corr/(total_corr+total_wrong), 0 result rows".format(err))

    # Sensitivity on real DeepSeek archive using pinned extract_answer on model_outputs
    cache_dir = py_path.parent
    _, by_qid, _ = load_archive(cache_dir / "model_outputs_DeepSeek-Coder-V2_5shots.zip")
    recs = list(by_qid.values())
    st_c = sum(1 for r in recs if r["pred"] == r["answer"])
    with contextlib.redirect_stdout(io.StringIO()):
        loc_c = sum(1 for r in recs if ns["extract_answer"](r["model_outputs"]) == r["answer"])
    print("  DeepSeek archive sensitivity:")
    print("    stored `pred` correct = {} / 10,351 answered -> full-denominator {}/12032 = {:.4f}%".format(
        st_c, st_c, 100.0 * st_c / 12032))
    print("    re-running pinned `extract_answer` on `model_outputs` correct = {} / 10,351 answered -> "
          "full-denominator {}/12032 = {:.4f}% (vs published 63.63%)".format(
              loc_c, loc_c, 100.0 * loc_c / 12032))

    print("\nALL ASSERTIONS PASSED.")


if __name__ == "__main__":
    main()
