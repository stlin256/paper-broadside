#!/usr/bin/env python3
"""Minimal zero-dependency verification for AGIEval gaokao-mathqa multi-answer bug.

Targets:
  - Paper: AGIEval: A Human-Centric Benchmark for Evaluating Foundation Models
    (arXiv:2304.06364v2, submitted 2023-04-13, revised 2023-09-18)
  - Repo:  https://github.com/ruixiangcui/AGIEval
    main HEAD 84ab72d94318290aad2e4ec820d535a95a1f7552 (2024-06-13)
  - Access date: 2026-12-30

Usage:
  1. Standalone (zero external files needed; mirrors exact post_process / evaluation
     logic and the 7 verbatim multi-answer labels from data/v1_1/gaokao-mathqa.jsonl):
       python3 -I verify_agieval.py
  2. Against a local checkout of ruixiangcui/AGIEval (loads REAL src/post_process.py
     and src/evaluation.py with a stdlib-only dataset_loader constants shim, and audits
     all 19 MCQ JSONL files under data/v1_1/):
       python3 -I verify_agieval.py --repo-path /path/to/AGIEval
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import re
import sys
import types

# Exact constants from AGIEval src/dataset_loader.py:14-22
ENGLISH_QA_DATASETS = [
    "lsat-ar", "lsat-lr", "lsat-rc", "logiqa-en", "sat-math", "sat-en",
    "aqua-rat", "sat-en-without-passage", "gaokao-english",
]
CHINESE_QA_DATASETS = [
    "logiqa-zh", "jec-qa-kd", "jec-qa-ca", "gaokao-chinese", "gaokao-geography",
    "gaokao-history", "gaokao-biology", "gaokao-chemistry", "gaokao-physics",
    "gaokao-mathqa",
]
ENGLISH_CLOZE_DATASETS = ["math"]
CHINESE_CLOZE_DATASETS = ["gaokao-mathcloze"]
MULTI_CHOICE_DATASETS = ["jec-qa-kd", "jec-qa-ca", "gaokao-physics"]
MATH_OUTPUT_DATASETS = {"gaokao-mathcloze", "math"}

# Verbatim (1-indexed line number, label) for the 7 multi-answer rows in
# data/v1/gaokao-mathqa.jsonl == data/v1_1/gaokao-mathqa.jsonl (351 rows total).
MULTI_ANSWER_ROWS = [
    (149, "AD"),
    (150, "ACD"),
    (246, "A B D"),
    (247, "A C"),
    (248, "B C D"),
    (286, "CD"),
    (287, "AC"),
]
CONTROL_ROW = (1, "D")


def _extract_last_line(string: str) -> str:
    for item in reversed(string.split("\n")):
        if item.strip() != "":
            return item
    return string


def _find_first_capital_letter(answer: str) -> str:
    # Mirrors src/post_process.py:72-78
    letter_set = {"A", "B", "C", "D", "E", "F"}
    for c in answer:
        if c in letter_set:
            return c
    return ""


def _parse_few_shot_qa_single_answer(string: str, setting_name: str, language: str = "en") -> str:
    # Mirrors src/post_process.py:29-42,64-69
    if setting_name == "few-shot-CoT":
        string = _extract_last_line(string)
    pattern = r"answer is .*?([A-G])" if language == "en" else r"答案是.*?([A-G])"
    match = re.search(pattern, string)
    return match.group(1) if match else _find_first_capital_letter(string)


def _mirror_post_process(dataset_name: str, setting_name: str, prediction: str) -> str:
    # Mirrors src/post_process.py:179-196 for gaokao-mathqa
    if dataset_name in ["jec-qa-kd", "jec-qa-ca", "gaokao-physics"]:
        raise AssertionError("Standalone mirror covers single-answer QA route only.")
    if "zero-shot" in setting_name:
        return _find_first_capital_letter(prediction)
    language = "en" if dataset_name in ENGLISH_QA_DATASETS else "zh"
    return _parse_few_shot_qa_single_answer(prediction, setting_name, language)


def _mirror_evaluate_single_sample(dataset_name: str, prediction: str, label: str) -> bool:
    # Mirrors src/evaluation.py:17-25 for gaokao-mathqa
    if dataset_name in MULTI_CHOICE_DATASETS or dataset_name in MATH_OUTPUT_DATASETS:
        raise AssertionError("Standalone mirror covers exact-equality QA route only.")
    return prediction == label


def load_real_agieval_modules(repo: pathlib.Path):
    # Verify shim constants verbatim against src/dataset_loader.py:14-22
    text = (repo / "src" / "dataset_loader.py").read_text(encoding="utf-8")
    ns: dict = {}
    exec("\n".join(text.splitlines()[13:22]), ns)
    assert ns["english_qa_datasets"] == ENGLISH_QA_DATASETS
    assert ns["chinese_qa_datasets"] == CHINESE_QA_DATASETS
    assert ns["multi_choice_datasets"] == MULTI_CHOICE_DATASETS
    assert ns["math_output_datasets"] == MATH_OUTPUT_DATASETS
    assert "gaokao-mathqa" in ns["chinese_qa_datasets"]
    assert "gaokao-mathqa" not in ns["multi_choice_datasets"]

    src_pkg = types.ModuleType("src")
    src_pkg.__path__ = [str(repo / "src")]
    sys.modules["src"] = src_pkg

    dl = types.ModuleType("src.dataset_loader")
    dl.english_qa_datasets = ENGLISH_QA_DATASETS
    dl.chinese_qa_datasets = CHINESE_QA_DATASETS
    dl.english_cloze_datasets = ENGLISH_CLOZE_DATASETS
    dl.chinese_cloze_datasets = CHINESE_CLOZE_DATASETS
    dl.multi_choice_datasets = MULTI_CHOICE_DATASETS
    dl.math_output_datasets = MATH_OUTPUT_DATASETS
    sys.modules["src.dataset_loader"] = dl

    def _load(name: str, path: pathlib.Path):
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
        return mod

    _load("src.math_equivalence", repo / "src" / "math_equivalence.py")
    post_process = _load("src.post_process", repo / "src" / "post_process.py")
    evaluation = _load("src.evaluation", repo / "src" / "evaluation.py")
    return post_process.post_process, evaluation.evaluate_single_sample


def run_oracle_checks(post_process_fn, eval_fn, rows_by_line, total_n: int):
    settings = ["zero-shot", "zero-shot-CoT", "few-shot", "few-shot-CoT"]

    ctrl_ln, ctrl_lbl = CONTROL_ROW
    print(f"Normal control (L{ctrl_ln}, label={ctrl_lbl!r}):")
    for s in settings:
        pred_raw = f"答案是 {ctrl_lbl}" if "few-shot" in s else ctrl_lbl
        parsed = post_process_fn("gaokao-mathqa", s, pred_raw)
        ok = eval_fn("gaokao-mathqa", parsed, ctrl_lbl)
        assert ok is True, f"Control failed on {s}: {parsed!r} vs {ctrl_lbl!r}"
        print(f"  {s:14s}: input={pred_raw!r:14s} -> parsed={parsed!r:4s} -> correct={ok}")

    print("\nMinimal counterexample (exact ground-truth string fed as prediction on 7 multi-answer rows):")
    for ln, lbl in MULTI_ANSWER_ROWS:
        parts = []
        for s in settings:
            pred_raw = f"答案是 {lbl}" if "few-shot" in s else lbl
            parsed = post_process_fn("gaokao-mathqa", s, pred_raw)
            ok = eval_fn("gaokao-mathqa", parsed, lbl)
            assert ok is False, f"Unexpected match on L{ln} {s}: {parsed!r} vs {lbl!r}"
            parts.append(f"{s}:{parsed!r}({ok})")
        print(f"  L{ln:3d} label={lbl!r:7s} -> " + ", ".join(parts))

    possible_single = list("ABCDEFG") + [""]
    matches = [
        (p, lbl)
        for p in possible_single
        for _, lbl in MULTI_ANSWER_ROWS
        if eval_fn("gaokao-mathqa", p, lbl)
    ]
    assert matches == []
    print(f"\nExhaustive check of single-char outputs {possible_single} vs 7 multi labels: matches={matches}")

    if rows_by_line is not None:
        print(f"\nFull oracle ceiling across all {total_n} rows:")
        for s in settings:
            s_ok = m_ok = 0
            for ln, lbl in rows_by_line:
                pred_raw = f"答案是 {lbl}" if "few-shot" in s else lbl
                parsed = post_process_fn("gaokao-mathqa", s, pred_raw)
                ok = eval_fn("gaokao-mathqa", parsed, lbl)
                if len(lbl) == 1:
                    s_ok += int(ok)
                else:
                    m_ok += int(ok)
            assert s_ok == 344 and m_ok == 0
            print(f"  {s:14s}: single={s_ok}/344, multi={m_ok}/7, total={s_ok + m_ok}/{total_n} ({100*(s_ok+m_ok)/total_n:.2f}%)")
    else:
        print(f"\nTheoretical ceiling from 7 unscoreable rows out of {total_n}: {total_n - 7}/{total_n} ({100*(total_n-7)/total_n:.2f}%)")


def print_paper_denominator_shift():
    # Active Tables 2 & 3 (arXiv:2304.06364v2 tables/main-result.tex, GK-Math-QA row)
    reported = [
        ("TD-003 ZS", 28.2), ("ChatGPT ZS", 36.5), ("GPT-4 ZS", 47.0),
        ("TD-003 ZS-CoT", 28.8), ("ChatGPT ZS-CoT", 33.3), ("GPT-4 ZS-CoT", 50.7),
        ("TD-003 FS", 27.6), ("ChatGPT FS", 31.3), ("GPT-4 FS", 39.9),
        ("TD-003 FS-CoT", 33.1), ("ChatGPT FS-CoT", 31.6), ("GPT-4 FS-CoT", 49.0),
    ]
    print("\nPaper GK-Math-QA denominator shift (N=351 -> N=344; integer-count check):")
    for name, pct in reported:
        best_k = min(range(352), key=lambda k: abs(100 * k / 351 - pct))
        p351 = 100 * best_k / 351
        p344 = 100 * best_k / 344
        gap = p351 - pct
        note = "" if abs(gap) <= 0.05 else f"  [nearest k diff {gap:+.4f} pp]"
        print(f"  {name:14s}: rep={pct:4.1f}%  {best_k:3d}/351={p351:5.2f}% -> {best_k:3d}/344={p344:5.2f}% ({p344 - p351:+.2f} pp){note}")


def main():
    parser = argparse.ArgumentParser(description="Verify AGIEval gaokao-mathqa multi-answer bug.")
    parser.add_argument("--repo-path", type=pathlib.Path, default=None, help="Path to local ruixiangcui/AGIEval checkout.")
    args = parser.parse_args()

    if args.repo_path is not None:
        repo = args.repo_path.resolve()
        print(f"Mode: LIVE REPO CHECK ({repo.name})")
        v1_bytes = (repo / "data" / "v1" / "gaokao-mathqa.jsonl").read_bytes()
        v11_bytes = (repo / "data" / "v1_1" / "gaokao-mathqa.jsonl").read_bytes()
        print(f"data/v1 == data/v1_1 gaokao-mathqa.jsonl: {v1_bytes == v11_bytes} ({len(v11_bytes)} bytes)")
        assert v1_bytes == v11_bytes

        print("\nAudit of all 19 MCQ JSONL files under data/v1_1/ (covering 18 MCQ tasks):")
        v11_dir = repo / "data" / "v1_1"
        mcq_count = 0
        for fp in sorted(v11_dir.glob("*.jsonl")):
            if fp.stem in ENGLISH_CLOZE_DATASETS + CHINESE_CLOZE_DATASETS:
                continue
            mcq_count += 1
            rows = [json.loads(line) for line in fp.read_text(encoding="utf-8").splitlines() if line.strip()]
            multi = [
                (idx, r["label"])
                for idx, r in enumerate(rows, 1)
                if (isinstance(r["label"], list) and len(r["label"]) != 1)
                or (isinstance(r["label"], str) and len(r["label"]) != 1)
            ]
            tag = "VIOLATION" if multi else "OK       "
            extra = f" -> {multi}" if multi else ""
            print(f"  {tag} {fp.name:28s}: {len(multi)}/{len(rows)} multi-answer{extra}")
        assert mcq_count == 19
        print(f"Total MCQ JSONL files audited: {mcq_count}\n")

        qa_rows = [
            (idx, json.loads(line)["label"])
            for idx, line in enumerate((v11_dir / "gaokao-mathqa.jsonl").read_text(encoding="utf-8").splitlines(), 1)
            if line.strip()
        ]
        found_multi = [(ln, lbl) for ln, lbl in qa_rows if len(lbl) != 1]
        assert found_multi == MULTI_ANSWER_ROWS
        assert qa_rows[0] == CONTROL_ROW

        pp_fn, ev_fn = load_real_agieval_modules(repo)
        run_oracle_checks(pp_fn, ev_fn, qa_rows, len(qa_rows))
    else:
        print("Mode: STANDALONE MIRROR (pass --repo-path to run against real AGIEval files)")
        run_oracle_checks(_mirror_post_process, _mirror_evaluate_single_sample, None, 351)

    print_paper_denominator_shift()
    print("\nALL CHECKS PASSED.")


if __name__ == "__main__":
    main()
