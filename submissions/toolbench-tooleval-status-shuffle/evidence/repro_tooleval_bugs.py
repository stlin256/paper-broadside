#!/usr/bin/env python3
"""Deterministic reproducer for OpenBMB/ToolBench tooleval bugs (arXiv:2307.16789v2).

Original script created for Paper Broadside (code/docs license target: MITNC-1.0 (No Claude)).
References OpenBMB/ToolBench at commit d56fdd89faf8c91fa135090b212bb9057ee5cfc2 (Apache-2.0).

All runtime checks use explicit raise SystemExit(...) instead of assert so every check
still executes under `python3 -O`.

Usage:
    python3 ./evidence/repro_tooleval_bugs.py          # offline minimal snapshot logic check + CSV check
    python3 ./evidence/repro_tooleval_bugs.py --fetch  # live source check + isolated AST-extracted logic
"""

from __future__ import annotations

import argparse
import ast
import contextlib
import csv
import enum
import io
import random
import ssl
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

PINNED_SHA = "d56fdd89faf8c91fa135090b212bb9057ee5cfc2"
BASE_RAW = f"https://raw.githubusercontent.com/OpenBMB/ToolBench/{PINNED_SHA}"

EXPECTED_HEADER = [
    "file_path",
    "start_line",
    "end_line",
    "commit_sha",
    "license",
    "bug_tag",
    "note",
]

EXPECTED_ROW_KEYS = {
    ("LICENSE", 1, 4, "license"),
    ("toolbench/tooleval/README.md", 75, 105, "docs-entry"),
    ("toolbench/tooleval/run_pass_rate.sh", 6, 12, "control-config"),
    ("toolbench/tooleval/run_preference.sh", 8, 17, "bug-e-trigger"),
    ("toolbench/tooleval/convert_to_answer_format.py", 182, 192, "bug-c-384-upstream"),
    ("toolbench/tooleval/evaluators/registered_cls/base.py", 78, 95, "bug-a-387"),
    ("toolbench/tooleval/evaluators/registered_cls/rtl.py", 99, 107, "bug-a-has-been-solved"),
    ("toolbench/tooleval/evaluators/registered_cls/rtl.py", 131, 154, "bug-a-reachability"),
    ("toolbench/tooleval/evaluators/registered_cls/rtl.py", 202, 226, "bug-a-387"),
    ("toolbench/tooleval/eval_preference.py", 45, 47, "default-config"),
    ("toolbench/tooleval/eval_preference.py", 172, 186, "bug-e-keyerror-round-1"),
    ("toolbench/tooleval/eval_preference.py", 198, 207, "bug-a-use-pass-rate-gate"),
    ("toolbench/tooleval/eval_preference.py", 209, 243, "bug-b-dead-else"),
    ("toolbench/tooleval/eval_pass_rate.py", 25, 47, "bug-d-write-results"),
    ("toolbench/tooleval/eval_pass_rate.py", 77, 91, "bug-a-has-been-solved"),
    ("toolbench/tooleval/eval_pass_rate.py", 104, 132, "bug-c-384"),
    ("toolbench/tooleval/eval_pass_rate.py", 152, 175, "bug-c-d-and-multieval"),
}


class AnswerStatus(enum.Enum):
    Unsolved = 0
    Solved = 1
    Unsure = 2


class TaskStatus(enum.Enum):
    Solvable = 0
    Unsolvable = 1
    Unsure = 2


class AnswerPass(enum.Enum):
    Passed = 0
    Failed = 1
    Unsure = 2


def require(cond: bool, msg: str) -> None:
    if not cond:
        raise SystemExit(f"CHECK FAILED: {msg}")


def snapshot_is_passed(answer_status: AnswerStatus, task_status: TaskStatus) -> AnswerPass:
    if answer_status == AnswerStatus.Solved:
        return AnswerPass.Passed
    if answer_status == AnswerStatus.Unsolved:
        if task_status == TaskStatus.Solvable:
            return AnswerPass.Failed
        if task_status == TaskStatus.Unsure:
            return AnswerPass.Unsure
        if task_status == TaskStatus.Unsolvable:
            return AnswerPass.Passed
    if answer_status == AnswerStatus.Unsure:
        if task_status == TaskStatus.Unsolvable:
            return AnswerPass.Passed
        return AnswerPass.Unsure
    return AnswerPass.Failed


SYNTHETIC_TRUE_STATUS = {
    "cand_unsolved": AnswerStatus.Unsolved,
    "cand_solved": AnswerStatus.Solved,
}


def snapshot_fn_completions(
    _task_description: dict[str, Any],
    answers: list[dict[str, Any]],
    _task_status: TaskStatus | None,
    answer_statuss: list[AnswerStatus | None],
) -> int:
    if answer_statuss[0] is None:
        status = [SYNTHETIC_TRUE_STATUS[a["cand"]] for a in answers]
    else:
        status = answer_statuss
    solves = [idx for idx, s in enumerate(status) if s == AnswerStatus.Solved]
    if len(solves) == 1:
        return solves[0]
    unsures = [idx for idx, s in enumerate(status) if s == AnswerStatus.Unsure]
    if len(unsures) == 1:
        return unsures[0]
    raise SystemExit("Unexpected multi-match in synthetic single-match test")


def snapshot_shuffle_run(
    answers: list[dict[str, Any]],
    answer_statuss: list[AnswerStatus],
    shuffle: bool = True,
    forced_indexs: list[int] | None = None,
) -> int:
    indexs = list(range(len(answers)))
    if forced_indexs is not None:
        indexs = list(forced_indexs)
    elif shuffle:
        random.shuffle(indexs)
    answers_projected = [answers[idx] for idx in indexs]
    preferred_index = snapshot_fn_completions({}, answers_projected, TaskStatus.Unsolvable, answer_statuss)
    if preferred_index in indexs:
        return indexs.index(preferred_index)
    raise ValueError(f"Preferred index {preferred_index} is invalid!")


def snapshot_write_results(filename: str, reference_model: str, label_cnt: dict[str, Any]) -> None:
    with open(filename, "w", newline="") as file:
        writer = csv.writer(file, delimiter="\t")
        writer.writerow([
            "query", "solvable", "available_tools", "model_intermediate_steps",
            "model_final_step", "model", "query_id", "is_solved",
            "pass_rate_label", "reason", "not_hallucinate",
        ])
        for query_id in label_cnt:
            if label_cnt[query_id]["passed"] > label_cnt[query_id]["failed"]:
                final_label = "passed"
            elif label_cnt[query_id]["passed"] < label_cnt[query_id]["failed"]:
                final_label = "failed"
            else:
                final_label = "passed" if random.random() < 0.5 else "failed"
            row = label_cnt[query_id]
            writer.writerow([
                row["query"], row["task_solvable"], row["tool_names"],
                row["answer_steps"], row["final_step"], reference_model,
                query_id, row["is_solved"], final_label, row["reason"],
                row["not_hallucinate"],
            ])


def snapshot_bug_e_outer_loop() -> tuple[str, dict[str, Any]]:
    test_ids = ["q"]
    ref_pass = {"q": {"machine_label": "passed"}}
    out_pass = {"q": {"machine_label": "failed"}}
    prefer_dict: dict[str, Any] = {}
    reference_model, output_model = "r", "o"
    try:
        for i in range(7):
            for qid in test_ids:
                if qid not in prefer_dict:
                    prefer_dict[qid] = {reference_model: 0, output_model: 0, f"round_{i}": "incomplete"}
                elif prefer_dict[qid][f"round_{i}"] == "complete":
                    continue
                if qid in ref_pass and qid in out_pass:
                    if ref_pass[qid]["machine_label"] == "passed" and out_pass[qid]["machine_label"] == "failed":
                        prefer_dict[qid][reference_model] += 1
                        continue
    except KeyError as exc:
        return repr(exc), prefer_dict
    raise SystemExit("CHECK FAILED: Bug E did not raise KeyError")


def run_bug_checks(
    label: str,
    shuffle_fn,
    forced_perm_fn,
    is_passed_fn,
    dead_cond_fn,
    pass_rate_fn,
    tie_fn,
    write_results_fn,
    bug_e_fn,
) -> None:
    print(f"=== {label} ===")
    answers = [{"cand": "cand0"}, {"cand": "cand1"}]

    # Bug A (#387): deterministic 2-permutation check (50% theoretical mismatch under uniform perm)
    p01 = forced_perm_fn(answers, [AnswerStatus.Unsolved, AnswerStatus.Solved], [0, 1])
    p10 = forced_perm_fn(answers, [AnswerStatus.Unsolved, AnswerStatus.Solved], [1, 0])
    print(f"- Bug A deterministic permutations: [0,1]->{p01} (correct), [1,0]->{p10} (wrong; 50% theoretical mismatch)")
    require(p01 == 1 and p10 == 0, f"deterministic perm failed: {p01}, {p10}")

    # Bug A zero-coin-flip composite synthetic record (consistent with rtl.py:104-107,131-152)
    ref_pass_enum = is_passed_fn(AnswerStatus.Unsolved, TaskStatus.Unsolvable)
    out_pass_enum = is_passed_fn(AnswerStatus.Solved, TaskStatus.Solvable)
    require(ref_pass_enum == AnswerPass.Passed and out_pass_enum == AnswerPass.Passed, "composite reachability failed")
    print(
        f"- Bug A zero-coin-flip composite record: ref(Unsolved,Unsolvable)->{ref_pass_enum.name}, "
        f"out(Solved,Solvable)->{out_pass_enum.name} (both passed -> bypasses short-circuit)"
    )

    # Note: all 3 status pairs reset random.seed(0) and share the SAME permutation sequence (NOT a real ToolBench error rate)
    for pair_label, statuses in [
        ("['Unsolved','Solved']", [AnswerStatus.Unsolved, AnswerStatus.Solved]),
        ("['Unsure','Solved']", [AnswerStatus.Unsure, AnswerStatus.Solved]),
        ("['Unsolved','Unsure']", [AnswerStatus.Unsolved, AnswerStatus.Unsure]),
    ]:
        random.seed(0)
        wrong = sum(1 for _ in range(1000) if shuffle_fn(answers, statuses, True) != 1)
        print(f"- Bug A (#387) synthetic {pair_label} (shared seed=0 perm seq, 1000 trials): wrong={wrong}/1000")
        require(wrong == 503, f"expected 503/1000 wrong for {pair_label} at seed=0, got {wrong}")

    ctrl_wrong = sum(
        1 for _ in range(1000) if shuffle_fn(answers, [AnswerStatus.Unsolved, AnswerStatus.Solved], False) != 1
    )
    print(f"- Bug A unshuffled control (1000 trials): wrong={ctrl_wrong}/1000")
    require(ctrl_wrong == 0, f"unshuffled control failed: {ctrl_wrong}")

    # Bug A reverse control (--use_pass_rate false -> answer_statuss=[None, None] recomputes on shuffled answers)
    rc_answers = [{"cand": "cand_unsolved"}, {"cand": "cand_solved"}]
    with contextlib.redirect_stdout(io.StringIO()):
        rc_p01 = forced_perm_fn(rc_answers, [None, None], [0, 1])
        rc_p10 = forced_perm_fn(rc_answers, [None, None], [1, 0])
        random.seed(0)
        rc_wrong = sum(1 for _ in range(1000) if shuffle_fn(rc_answers, [None, None], True) != 1)
    print(f"- Bug A reverse control (--use_pass_rate false, [None,None]): [0,1]->{rc_p01}, [1,0]->{rc_p10}, seed=0 wrong={rc_wrong}/1000")
    require(rc_p01 == 1 and rc_p10 == 1 and rc_wrong == 0, f"reverse control failed: {rc_p01}, {rc_p10}, {rc_wrong}")

    # Bug B: dead else branch in eval_preference.py:209,232
    else_hits = sum(1 for i in range(100) if not dead_cond_fn(i))
    print(f"- Bug B dead else (eval_preference.py:209,232; i in range(100)): else_reached={else_hits}/100")
    require(else_hits == 0, f"expected 0/100 else hits, got {else_hits}")

    # Bug C (#384): end-to-end 4 test_ids / 2 predicted files chain (convert_to_answer_format.py -> eval_pass_rate.py)
    test_ids = ["q1", "q2", "q3", "q4"]
    pred_files = ["q1_m.json", "q2_m.json"]  # missing q3_m.json, q4_m.json
    converted = {fn.split("_")[0]: {"passed": 4, "failed": 0} for fn in pred_files if fn.endswith(".json") and "m" in fn}
    filtered = {q: converted[q] for q in converted if q in test_ids}
    buggy_pr = pass_rate_fn(filtered)
    full_pr = sum(1 for q in filtered if filtered[q]["failed"] <= filtered[q]["passed"]) / len(test_ids)
    print(
        f"- Bug C (#384; merged in paper-broadside PR #344) 4 test_ids / 2 pred files: "
        f"submitted={buggy_pr*100:.2f}% (2/2) vs full-test-set={full_pr*100:.2f}% (2/4)"
    )
    require(set(test_ids) - set(filtered) == {"q3", "q4"}, "unexpected missing test_ids")
    require(buggy_pr == 1.0 and full_pr == 0.5, f"unexpected pass rates: {buggy_pr}, {full_pr}")

    # Bug D: tie-handling inconsistency between write_results() TSV label and console pass_rate
    tie_lc = {
        "q": {
            "passed": 2, "failed": 2, "query": "q", "task_solvable": "TaskStatus.Solvable",
            "tool_names": [], "answer_steps": 1, "final_step": "done",
            "is_solved": "AnswerStatus.Solved", "reason": "r", "not_hallucinate": True,
        }
    }
    tie_pr = pass_rate_fn(tie_lc)
    tie_flag = tie_fn(failed=2, passed=2)
    odd_flag = tie_fn(failed=4, passed=3)
    labels_by_seed: dict[int, str] = {}
    with tempfile.TemporaryDirectory() as td:
        for sd in (0, 1):
            random.seed(sd)
            out_tsv = Path(td) / f"tie_seed_{sd}.csv"
            write_results_fn(str(out_tsv), "m", tie_lc)
            with out_tsv.open(encoding="utf-8", newline="") as f:
                rows = list(csv.DictReader(f, delimiter="\t"))
            labels_by_seed[sd] = rows[0]["pass_rate_label"]
    print(
        f"- Bug D tie inconsistency (2 passed / 2 failed): write_results seed=0->{labels_by_seed[0]!r}, "
        f"seed=1->{labels_by_seed[1]!r} vs console pass_rate={tie_pr*100:.2f}% (tie={tie_flag}, 7-run 4/3={odd_flag})"
    )
    require(labels_by_seed[0] == "failed" and labels_by_seed[1] == "passed", f"unexpected tie labels: {labels_by_seed}")
    require(tie_pr == 1.0 and tie_flag is True and odd_flag is False, "tie pass_rate check failed")

    # Bug E (PR #178): KeyError('round_1') on round 2 of multi-round short-circuiting run
    err_repr, state = bug_e_fn()
    print(f"- Bug E (ToolBench PR #178) 1 query, 7 rounds, short-circuit: raised {err_repr}, state={state}")
    require(err_repr == "KeyError('round_1')", f"expected KeyError('round_1'), got {err_repr}")
    require(state == {"q": {"r": 1, "o": 0, "round_0": "incomplete"}}, f"unexpected state: {state}")


def verify_pinned_csv(csv_path: Path) -> None:
    require(csv_path.is_file(), f"missing CSV file: {csv_path}")
    with csv_path.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        require(reader.fieldnames == EXPECTED_HEADER, f"unexpected CSV header: {reader.fieldnames}")
        rows = list(reader)

    require(len(rows) == len(EXPECTED_ROW_KEYS), f"expected {len(EXPECTED_ROW_KEYS)} rows, got {len(rows)}")
    seen: set[tuple[str, int, int, str]] = set()
    for idx, row in enumerate(rows, start=2):
        require(None not in row, f"CSV row {idx} has overflow column(s)")
        for col in EXPECTED_HEADER:
            val = row.get(col)
            require(val is not None and val != "", f"CSV row {idx} column {col!r} missing/empty")
        require(row["start_line"].isdigit() and int(row["start_line"]) > 0, f"CSV row {idx} invalid start_line")
        require(row["end_line"].isdigit() and int(row["end_line"]) >= int(row["start_line"]), f"CSV row {idx} invalid end_line")
        require(row["commit_sha"] == PINNED_SHA, f"CSV row {idx} unexpected commit_sha")
        require(row["license"] == "Apache-2.0", f"CSV row {idx} unexpected license")
        key = (row["file_path"], int(row["start_line"]), int(row["end_line"]), row["bug_tag"])
        require(key not in seen, f"CSV row {idx} duplicate key {key}")
        seen.add(key)

    require(seen == EXPECTED_ROW_KEYS, "CSV row keys mismatch vs pinned expected artifact map")
    print(f"- pinned_artifacts.csv check: {len(rows)} rows x {len(EXPECTED_HEADER)} cols, 0 empty/None fields, OK.")


def fetch_text(rel_path: str, retries: int = 3) -> str:
    url = f"{BASE_RAW}/{rel_path}"
    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "python-urllib/repro-tooleval"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.read().decode("utf-8")
        except (urllib.error.URLError, ssl.SSLError, TimeoutError, OSError) as exc:
            last_err = exc
            if attempt + 1 < retries:
                time.sleep(float(attempt + 1))  # 1.0s, 2.0s backoff
    raise SystemExit(f"CHECK FAILED: failed fetching {url} after {retries} attempts: {last_err}")


def extract_live_callables(base_src: str, rtl_src: str, pref_src: str, pass_src: str):
    """AST-extract exact target functions/loops from pinned source (no OpenAI/third-party deps)."""
    base_tree = ast.parse(base_src)
    shuffle_node = next(
        (n for n in ast.walk(base_tree) if isinstance(n, ast.FunctionDef) and n.name == "shuffle_run"),
        None,
    )
    require(shuffle_node is not None, "could not find shuffle_run in base.py")

    rtl_tree = ast.parse(rtl_src)
    norm_node = next(
        (n for n in ast.walk(rtl_tree) if isinstance(n, ast.FunctionDef) and n.name == "normalized_openai_completions"),
        None,
    )
    is_passed_node = next(
        (n for n in ast.walk(rtl_tree) if isinstance(n, ast.FunctionDef) and n.name == "is_passed"),
        None,
    )
    require(norm_node is not None and is_passed_node is not None, "missing rtl.py target methods")

    rtl_ns: dict[str, Any] = {
        "Dict": dict, "List": list, "Any": Any,
        "AnswerStatus": AnswerStatus, "TaskStatus": TaskStatus, "AnswerPass": AnswerPass,
    }
    exec(compile(ast.Module(body=[norm_node, is_passed_node], type_ignores=[]), "rtl.py", "exec"), rtl_ns)

    class ExtractedSelf:
        def check_is_solved(self, _td, ans):
            return SYNTHETIC_TRUE_STATUS[ans["cand"]], "synthetic"

        def fn_completions(self, td, answers, task_status, answer_statuss):
            return rtl_ns["normalized_openai_completions"](self, td, answers, task_status, answer_statuss)

    def live_is_passed(answer_status: AnswerStatus, task_status: TaskStatus) -> AnswerPass:
        return rtl_ns["is_passed"](ExtractedSelf(), {}, {}, answer_status=answer_status, task_status=task_status)

    base_ns: dict[str, Any] = {
        "random": random, "self": ExtractedSelf(), "query": "synthetic",
        "available_tools": [], "answers_processed": [], "answers": [],
        "task_status": TaskStatus.Unsolvable, "answer_statuss": [],
    }
    exec(compile(ast.Module(body=[shuffle_node], type_ignores=[]), "base.py", "exec"), base_ns)

    def live_shuffle(answers, answer_statuss, shuffle: bool = True) -> int:
        base_ns["answers_processed"] = answers
        base_ns["answers"] = answers
        base_ns["answer_statuss"] = answer_statuss
        if shuffle:
            return base_ns["shuffle_run"]()
        return base_ns["self"].fn_completions({}, answers, TaskStatus.Unsolvable, answer_statuss)

    def live_forced_perm(answers, answer_statuss, forced_indexs: list[int]) -> int:
        orig_shuffle = random.shuffle
        def apply_forced(seq):
            seq[:] = forced_indexs
        random.shuffle = apply_forced
        try:
            return live_shuffle(answers, answer_statuss, shuffle=True)
        finally:
            random.shuffle = orig_shuffle

    # Extract eval_preference.py L209 boolean condition AND L172 outer loop up to L186 short-circuit
    pref_tree = ast.parse(pref_src)
    cond_node = next((n.test for n in ast.walk(pref_tree) if isinstance(n, ast.If) and n.lineno == 209), None)
    require(cond_node is not None, "missing ast.If at eval_preference.py:209")
    cond_code = compile(ast.Expression(cond_node), "eval_preference.py:209", "eval")

    def live_dead_cond(i: int) -> bool:
        return bool(eval(cond_code, {"__builtins__": {}}, {"i": i}))

    outer_for = next((n for n in ast.walk(pref_tree) if isinstance(n, ast.For) and n.lineno == 172), None)
    require(outer_for is not None, "missing outer loop at eval_preference.py:172")
    with_node = outer_for.body[0]
    inner_for = next((s for s in with_node.body if isinstance(s, ast.For) and s.lineno == 175), None)
    require(inner_for is not None, "missing inner loop at eval_preference.py:175")
    # Slice exact L176-186 statements (init/elif check + short-circuit)
    bug_e_for = ast.For(
        target=inner_for.target,
        iter=inner_for.iter,
        body=[s for s in inner_for.body if s.lineno <= 186],
        orelse=[],
    )
    bug_e_outer = ast.For(target=outer_for.target, iter=outer_for.iter, body=[bug_e_for], orelse=[])
    ast.fix_missing_locations(bug_e_outer)
    bug_e_code = compile(ast.Module(body=[bug_e_outer], type_ignores=[]), "eval_preference.py:172-186", "exec")

    def live_bug_e() -> tuple[str, dict[str, Any]]:
        class DummyArgs:
            evaluate_times = 7
        ns: dict[str, Any] = {
            "args": DummyArgs(),
            "test_ids": ["q"],
            "prefer_dict": {},
            "reference_model": "r",
            "output_model": "o",
            "ref_pass_result_dict": {"q": {"machine_label": "passed"}},
            "output_pass_result_dict": {"q": {"machine_label": "failed"}},
        }
        try:
            exec(bug_e_code, ns)
        except KeyError as exc:
            return repr(exc), ns["prefer_dict"]
        raise SystemExit("CHECK FAILED: live AST Bug E did not raise KeyError")

    # Extract write_results (L25-47) and pass_rate loop (L171-175) from eval_pass_rate.py
    pass_tree = ast.parse(pass_src)
    wr_node = next((n for n in ast.walk(pass_tree) if isinstance(n, ast.FunctionDef) and n.name == "write_results"), None)
    pr_node = next((n for n in ast.walk(pass_tree) if isinstance(n, ast.For) and n.lineno == 172), None)
    div_node = next((n for n in ast.walk(pass_tree) if isinstance(n, ast.AugAssign) and n.lineno == 175), None)
    require(wr_node is not None and pr_node is not None and div_node is not None, "missing eval_pass_rate.py targets")
    pass_ns: dict[str, Any] = {"csv": csv, "random": random}
    exec(compile(ast.Module(body=[wr_node], type_ignores=[]), "eval_pass_rate.py:25-47", "exec"), pass_ns)
    tie_cond_code = compile(ast.Expression(pr_node.body[0].test), "eval_pass_rate.py:173", "eval")

    def live_tie(failed: int, passed: int) -> bool:
        return bool(eval(tie_cond_code, {"__builtins__": {}}, {"label_cnt": {"q": {"failed": failed, "passed": passed}}, "query_id": "q"}))

    def live_pass_rate(label_cnt: dict[str, Any]) -> float:
        ns = {"label_cnt": label_cnt, "pass_rate": 0}
        exec(compile(ast.Module(body=[pr_node, div_node], type_ignores=[]), "eval_pass_rate.py:172-175", "exec"), ns)
        return float(ns["pass_rate"])

    return live_shuffle, live_forced_perm, live_is_passed, live_dead_cond, live_pass_rate, live_tie, pass_ns["write_results"], live_bug_e


def verify_live() -> None:
    print()
    base_src = fetch_text("toolbench/tooleval/evaluators/registered_cls/base.py")
    rtl_src = fetch_text("toolbench/tooleval/evaluators/registered_cls/rtl.py")
    pref_src = fetch_text("toolbench/tooleval/eval_preference.py")
    pass_src = fetch_text("toolbench/tooleval/eval_pass_rate.py")
    conv_src = fetch_text("toolbench/tooleval/convert_to_answer_format.py")
    rd_src = fetch_text("toolbench/tooleval/README.md")
    run_pref_src = fetch_text("toolbench/tooleval/run_preference.sh")

    base_l, rtl_l, pref_l, pass_l, conv_l, rd_l = (
        base_src.splitlines(), rtl_src.splitlines(), pref_src.splitlines(),
        pass_src.splitlines(), conv_src.splitlines(), rd_src.splitlines(),
    )

    require("random.shuffle(indexs)" in base_l[79], "base.py:80 mismatch")
    require("answers_projected = [answers[idx] for idx in indexs]" in base_l[81], "base.py:82 mismatch")
    require(base_l[90].strip() == "answer_statuss", "base.py:91 mismatch")
    require("return indexs.index(preferred_index)" in base_l[93], "base.py:94 mismatch")
    require("if has_been_solved:" in rtl_l[103] and "TaskStatus.Solvable" in rtl_l[105], "rtl.py:104-106 mismatch")
    require("TaskStatus.Unsolvable" in rtl_l[143] and "AnswerPass.Passed" in rtl_l[144], "rtl.py:144-145 mismatch")
    require("TaskStatus.Unsolvable" in rtl_l[150] and "AnswerPass.Passed" in rtl_l[151], "rtl.py:151-152 mismatch")
    require("if answer_statuss[0] is None:" in rtl_l[202] and "for ans in answers" in rtl_l[204], "rtl.py:203-205 mismatch")
    require("if len(solves)==1:" in rtl_l[210] and "return solves[0]" in rtl_l[211], "rtl.py:211-212 mismatch")
    require("if len(unsures) == 1:" in rtl_l[223] and "return unsures[0]" in rtl_l[224], "rtl.py:225 mismatch")
    require("tooleval_gpt-3.5-turbo_default" in pref_l[44], "eval_preference.py:45 mismatch")
    require("default='false'" in pref_l[45] and "--use_pass_rate" in pref_l[45], "eval_preference.py:46 mismatch")
    require('prefer_dict[qid][f"round_{i}"] == "complete"' in pref_l[177], "eval_preference.py:178 mismatch")
    require("if args.use_pass_rate == 'true':" in pref_l[197] and "answer_statuss = [None, None]" in pref_l[203] and "answer_statuss = [None, None]" in pref_l[206], "eval_preference.py:198-207 mismatch")
    require("if i % 2 == 0 or i >= 0:" in pref_l[208] and "if i % 2 == 0 or i >= 0:" in pref_l[231], "eval_preference.py:209/232 mismatch")
    require("if random.random() < 0.5:" in pass_l[34] and 'delimiter="\\t"' in pass_l[26], "eval_pass_rate.py:27/35 mismatch")
    require("has_been_solved=is_solved_flag" in pass_l[88], "eval_pass_rate.py:89 mismatch")
    require("for query_id in reference_examples:" in pass_l[129], "eval_pass_rate.py:130 mismatch")
    require('label_cnt[query_id]["failed"] <= label_cnt[query_id]["passed"]' in pass_l[172], "eval_pass_rate.py:173 mismatch")
    require("pass_rate /= len(label_cnt)" in pass_l[174], "eval_pass_rate.py:175 mismatch")
    require("for filename in os.listdir(answer_dir):" in conv_l[182], "convert_to_answer_format.py:183 mismatch")
    require("--evaluate_times 4" in rd_l[80] and "--use_pass_rate true" in rd_l[102], "tooleval/README.md mismatch")
    require("--evaluate_times 7" in run_pref_src and "--use_pass_rate true" in run_pref_src, "run_preference.sh mismatch")
    print(f"- Live source line checks passed at {PINNED_SHA}.")

    fns = extract_live_callables(base_src, rtl_src, pref_src, pass_src)
    run_bug_checks(
        "LIVE source check + isolated AST-extracted logic (no OpenAI/third-party deps)",
        *fns,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Reproduce OpenBMB/ToolBench tooleval bugs.")
    parser.add_argument(
        "--fetch",
        action="store_true",
        help="Fetch pinned OpenBMB/ToolBench source files and run isolated AST-extracted logic.",
    )
    args = parser.parse_args()

    run_bug_checks(
        "OFFLINE minimal snapshot logic check (NOT live runtime)",
        snapshot_shuffle_run,
        lambda a, s, p: snapshot_shuffle_run(a, s, forced_indexs=p),
        snapshot_is_passed,
        lambda i: (i % 2 == 0 or i >= 0),
        lambda lc: sum(1 for q in lc if lc[q]["failed"] <= lc[q]["passed"]) / len(lc),
        lambda failed, passed: failed <= passed,
        snapshot_write_results,
        snapshot_bug_e_outer_loop,
    )
    verify_pinned_csv(Path(__file__).with_name("pinned_artifacts.csv"))

    if args.fetch:
        verify_live()

    print("\nALL CHECKS PASSED.")


if __name__ == "__main__":
    main()
