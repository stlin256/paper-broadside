"""Original MathVista archive/history audit. No model or upstream-code execution.
Only IDs, fingerprints and aggregate counts are written; no question text.
"""

import ast
import argparse
import shlex
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.error import HTTPError, URLError
import time
from urllib.request import urlopen

ROOT = Path(__file__).parent
FIRST = "ed0d56de2146e75ec9d389ffce6e8af05431e846"
PAPER = "827910f3cad39653816236d6ff60dee29b8a2138"
HISTORY = [
    FIRST,
    "9d65741c1f0a136989c2589e6e6e57e687261c07",
    "e67a5ec04f600bfa2b98c2a94edac82c7e02551d",
    "749b9125ca93f2ee7b4800d461484e55b87b830f",
    "6d11ee18e98ee92e83763df7d6b1aad2e54c4de7",
    "0974c94b76933e5a08e4199afe82b37e96f98d05",
    "2a249bbeb72cf1c25520c2677376def9b6fb4304",
    "b822eee828a03fea3ddfcfb6f9600eb9436ac063",
    "fb7fae14adecedb0aeab1d13bba21ac943449bd7",
    "c8221f04042cf2ae36624a4b01b4f05a828372c6",
    "e999481e7c42e70b8c97094bb5c7729d4a69c201",
    "5f6b4deca69ecd1b8a1a4f338cee085e50524e4b",
    "b531183393c4b74459a274c4795dc29e2ebe3133",
    "1cb97077e6f18b81aa79e9bb4843a4d435aeb50a",
]
CORE = [
    "claude/output_claude_2shot_solution_use_caption_ocr.json",
    "chatgpt/output_chatgpt_2shot_solution_use_caption_ocr.json",
    "gpt4/output_gpt4_2shot_solution_use_caption_ocr.json",
    "chatgpt/output_chatgpt_2shot_code_use_caption_ocr.json",
    "gpt4/output_gpt4_2shot_code_use_caption_ocr.json",
]
# Manifest paths, not third-party file contents, from the inspected project tree.
PATHS = ["bard/output_bard.json"]
for model, modes in [
    ("chatgpt", ["solution", "code"]),
    ("claude", ["solution"]),
    ("gpt4", ["solution", "code"]),
]:
    PATHS += [f"{model}/output_{model}.json"]
    for mode in modes:
        PATHS += [
            f"{model}/output_{model}_2shot_{mode}{suffix}.json"
            for suffix in ["", "_use_caption", "_use_ocr", "_use_caption_ocr"]
        ]
PATHS += [
    f"{m}/output_{name}.json"
    for m, name in [
        ("idefics", "idefics_9b_instruct"),
        ("instruct_blip2", "instruct_blip2_vicuna_13b"),
        ("llama_adapter_v2", "llama_adapter_v2"),
        ("llava", "llava_llama_2_13b"),
        ("llavar", "llavar"),
        ("minigpt4", "minigpt4_llama2"),
        ("mplugowl", "mplugowl_7b_ft"),
        ("random", "frequent_guess"),
        ("random", "random_guess"),
    ]
]
HASHES = {}


@lru_cache(maxsize=256)
def raw(rev, path):
    url = f"https://raw.githubusercontent.com/lupantech/MathVista/{rev}/{path}"
    for attempt in range(3):
        try:
            with urlopen(url, timeout=90) as response:
                data = response.read()
            break
        except (HTTPError, URLError, TimeoutError) as exc:
            if attempt == 2 or getattr(exc, "code", None) == 404:
                raise
            time.sleep(0.5)
    HASHES[url] = sha256(data).hexdigest()
    return data


@lru_cache(maxsize=100000)
def edit(a, b):
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(cur[-1] + 1, prev[j] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


@lru_cache(maxsize=100000)
def mc(value, choices):
    text = value.strip()
    letters = re.findall(r"\(([a-zA-Z])\)", text)
    key = letters[0].upper() if letters else text
    valid = [chr(65 + i) for i in range(len(choices))]
    if key in valid:
        return choices[valid.index(key)]
    return min(enumerate(choices), key=lambda p: (edit(key, p[1]), p[0]))[1]


def integer(value, variant):
    try:
        if variant == "direct":
            return str(int(value))
        n = float(value)
        if variant == "whole" and not n.is_integer():
            return None
        if variant == "rounded":
            return str(round(n))
        return str(int(n))
    except (TypeError, ValueError, OverflowError):
        return None


def normalize(row, variant):
    value = row["extraction"]
    if row["question_type"] == "multi_choice":
        return mc(str(value), tuple(row["choices"]))
    if row["answer_type"] == "integer":
        return integer(value, variant)
    try:
        if row["answer_type"] == "float":
            return str(round(float(value), int(row["precision"])))
        if row["answer_type"] == "list":
            return str(value)
    except (TypeError, ValueError, OverflowError):
        return None
    raise ValueError("Unexpected row schema")


def integer_lexical(value):
    if not isinstance(value, str):
        return type(value).__name__
    t = value.strip()
    if re.fullmatch(r"[+-]?\d+", t):
        return "integer_string"
    try:
        x = float(t)
        return "whole_float_string" if x.is_integer() else "fractional_float_string"
    except (ValueError, OverflowError):
        return "not_float_string"


def inspect_archive(path):
    data = raw(PAPER, "results/" + path)
    rows = json.loads(data)
    score_path = "results/" + path.replace("/output_", "/scores_")
    score = json.loads(raw(PAPER, score_path))
    stats = Counter()
    groups = {kind: Counter() for kind in ["direct", "float", "whole", "rounded"]}
    witnesses = {kind: [] for kind in groups}
    errors = Counter()
    inputs = Counter()
    for pid, row in rows.items():
        stats["n"] += 1
        required = [k for k in ["answer", "prediction", "true_false", "extraction"] if k not in row]
        if required:
            stats["rows_missing_scoring_fields"] += 1
            for k in required:
                stats["missing_" + k] += 1
            continue
        stats["rows_with_all_scoring_fields"] += 1
        gold = row["answer"]
        saved = row["prediction"]
        flag = row["true_false"]
        stats["saved_correct"] += bool(flag)
        stats["flag_not_equal_saved_prediction_comparison"] += (saved == gold) != flag
        if row["answer_type"] == "integer" and row["question_type"] != "multi_choice":
            stats["integer_n"] += 1
            inputs[integer_lexical(row["extraction"])] += 1
        if "error" in row:
            errors["field_present"] += 1
            errors["not_none_string"] += row["error"] not in [None, "", "None"]
            errors["has_nonempty_extraction"] += bool(row["extraction"])
            errors["stored_correct"] += bool(flag)
            errors["non_none_error_stored_correct"] += row["error"] not in [
                None,
                "",
                "None",
            ] and bool(flag)
        for kind in groups:
            pred = normalize(row, kind)
            groups[kind]["prediction_disagreements"] += pred != saved
            groups[kind]["flag_disagreements"] += (pred == gold) != flag
            groups[kind]["correct"] += pred == gold
            if pred != saved and len(witnesses[kind]) < 8:
                witnesses[kind].append(
                    {
                        "pid": pid,
                        "question_type": row["question_type"],
                        "answer_type": row["answer_type"],
                        "extraction_class": integer_lexical(row["extraction"]),
                        "saved_null": saved is None,
                        "saved_correct": bool(flag),
                        "replay_correct": pred == gold,
                    }
                )
    report = score.get("average", {})
    result = {
        "sha256": sha256(data).hexdigest(),
        "counts": dict(stats),
        "integer_extraction_classes": dict(inputs),
        "error_field_counts": dict(errors),
        "rules": {k: dict(v) for k, v in groups.items()},
        "witnesses": witnesses,
        "saved_score_average": report,
        "score_count_matches_archive_flags": report.get("correct") == stats["saved_correct"]
        and report.get("total") == stats["n"],
    }
    if path in CORE:
        first = raw(FIRST, "results/" + path)
        first_score = raw(FIRST, score_path)
        result["first_release_output_identical"] = first == data
        result["first_release_scores_identical"] = first_score == raw(PAPER, score_path)
    return path, result


def direct_calls(stmt, name):
    return any(
        isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == name
        for n in ast.walk(stmt)
    )


def source(rev):
    data = raw(rev, "evaluation/calculate_score.py")
    tree = ast.parse(data.decode())
    fn = next(
        n
        for n in tree.body
        if isinstance(n, ast.FunctionDef) and n.name == "normalize_extracted_answer"
    )
    arguments = []
    for n in ast.walk(tree):
        if (
            isinstance(n, ast.Call)
            and isinstance(n.func, ast.Attribute)
            and n.func.attr == "add_argument"
            and n.args
        ):
            try:
                arg = ast.literal_eval(n.args[0])
                if isinstance(arg, str):
                    arguments.append(arg)
            except (ValueError, TypeError):
                pass
    loops = []
    for node in ast.walk(tree):
        if isinstance(node, ast.For) and any(
            isinstance(s, (ast.Assign, ast.AnnAssign))
            and direct_calls(s, "normalize_extracted_answer")
            for s in node.body
        ):
            calls = [
                s.lineno
                for s in node.body
                if isinstance(s, (ast.Assign, ast.AnnAssign))
                and direct_calls(s, "normalize_extracted_answer")
            ]
            writes = []
            for s in node.body:
                if isinstance(s, ast.Assign):
                    for t in s.targets:
                        if isinstance(t, ast.Subscript):
                            try:
                                key = ast.literal_eval(t.slice)
                            except (ValueError, TypeError):
                                continue
                            if key in ["prediction", "true_false"]:
                                writes.append({"key": key, "line": s.lineno})
            loops.append(
                {
                    "for_line": node.lineno,
                    "unconditional_normalize_call_lines": calls,
                    "unconditional_field_writes": writes,
                }
            )
    expressions = []
    for n in ast.walk(fn):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "int":
            expressions.append(ast.unparse(n))
    return {
        "revision": rev,
        "source_sha256": sha256(data).hexdigest(),
        "normalize_ast_sha256": sha256(ast.dump(fn, include_attributes=False).encode()).hexdigest(),
        "int_call_expressions": expressions,
        "cli_flags": sorted(arguments),
        "full_evaluation_loops": loops,
    }


def pipeline_source(path):
    data = raw(FIRST, path)
    tree = ast.parse(data.decode())
    assignments = []
    deletions = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Assign):
            for t in n.targets:
                if isinstance(t, ast.Subscript):
                    try:
                        key = ast.literal_eval(t.slice)
                    except (ValueError, TypeError):
                        continue
                    if key in ["extraction", "prediction", "true_false"]:
                        assignments.append({"key": key, "line": n.lineno})
        if isinstance(n, ast.Delete):
            deletions.append(n.lineno)
    return {
        "path": path,
        "sha256": sha256(data).hexdigest(),
        "relevant_assignments": assignments,
        "delete_statement_lines": deletions,
    }


UNKNOWN = object()


def forced_extraction(value, row):
    # These are the documented extractor's early returns, before quick/API paths.
    if value == "":
        return ""
    if row["question_type"] == "multi_choice" and value in row["choices"]:
        return value
    if row["answer_type"] == "integer":
        try:
            return str(int(value))
        except (ValueError, TypeError, OverflowError):
            pass
    if row["answer_type"] == "float":
        try:
            return str(float(value))
        except (ValueError, TypeError, OverflowError):
            pass
    return UNKNOWN


def commands(script):
    out = []
    for line in script.replace("\\\n", " ").splitlines():
        words = shlex.split(line, comments=True)
        if len(words) >= 2 and words[0] == "python":
            out.append(words[1:])
    return out


def protocol_one(path):
    name = Path(path).name.removeprefix("output_").removesuffix(".json")
    scriptpath = "scripts/run_" + name + ".sh"
    script = raw(PAPER, scriptpath)
    calls = commands(script.decode())
    extraction_call = next(w for w in calls if w[0] == "extract_answer.py")
    label = (
        extraction_call[extraction_call.index("--response_label") + 1]
        if "--response_label" in extraction_call
        else "response"
    )
    rows = json.loads(raw(PAPER, "results/" + path))
    counts = Counter()
    witnesses = {
        "blank_forced_nonblank": [],
        "nonblank_cache_differs_from_forced": [],
        "execution_error_saved_correct": [],
        "default_cache_type_error": [],
    }
    for pid, row in rows.items():
        value = row[label]
        expected = forced_extraction(value, row)
        x = row["extraction"]
        counts["n"] += 1
        blank = isinstance(x, str) and x.strip() == ""
        counts["blank_extraction"] += blank
        counts["extraction_type_" + type(x).__name__] += 1
        if not isinstance(x, str):
            counts["default_verify_extraction_would_raise"] += 1
            if len(witnesses["default_cache_type_error"]) < 6:
                witnesses["default_cache_type_error"].append(
                    {"pid": pid, "extraction_type": type(x).__name__}
                )
        error = row.get("error")
        flagged_error = error not in [None, "", "None"]
        counts["explicit_execution_error"] += flagged_error
        counts["explicit_execution_error_saved_correct"] += flagged_error and bool(
            row["true_false"]
        )
        if (
            flagged_error
            and row["true_false"]
            and len(witnesses["execution_error_saved_correct"]) < 6
        ):
            witnesses["execution_error_saved_correct"].append(
                {
                    "pid": pid,
                    "empty_extraction": x == "",
                    "empty_execution": row.get("execution") == "",
                    "saved_correct": True,
                }
            )
        if expected is UNKNOWN:
            counts["api_or_quick_path_required"] += 1
            continue
        counts["deterministic_early_return_inputs"] += 1
        if expected != x:
            counts["deterministic_input_extraction_disagreements"] += 1
            if blank and expected != "":
                counts["blank_forced_nonblank"] += 1
                if len(witnesses["blank_forced_nonblank"]) < 6:
                    # Numeric/choice extraction is deliberately omitted: link by public PID.
                    witnesses["blank_forced_nonblank"].append(
                        {
                            "pid": pid,
                            "input_field": label,
                            "expected_nonblank": True,
                            "input_equals_gold": value == row["answer"],
                            "saved_correct": bool(row["true_false"]),
                        }
                    )
            elif not blank:
                counts["nonblank_cache_differs_from_forced"] += 1
                if len(witnesses["nonblank_cache_differs_from_forced"]) < 6:
                    witnesses["nonblank_cache_differs_from_forced"].append(
                        {
                            "pid": pid,
                            "input_field": label,
                            "expected_blank": expected == "",
                            "saved_correct": bool(row["true_false"]),
                        }
                    )
    return path, {
        "documented_commands": calls,
        "input_field": label,
        "script_sha256": sha256(script).hexdigest(),
        "counts": dict(counts),
        "witnesses": witnesses,
    }


HEADERS = [
    "ALL",
    "FQA",
    "GPS",
    "MWP",
    "TQA",
    "VQA",
    "ALG",
    "ARI",
    "GEO",
    "LOG",
    "NUM",
    "SCI",
    "STA",
]
PUBLISHED = {
    CORE[0]: [33.2, 26.0, 31.7, 35.5, 48.1, 30.2, 32.4, 32.3, 33.0, 16.2, 17.4, 54.9, 36.2],
    CORE[1]: [33.2, 27.5, 29.3, 36.0, 49.4, 29.1, 31.0, 32.9, 31.0, 16.2, 17.4, 50.8, 37.2],
    CORE[2]: [33.2, 27.9, 31.7, 31.2, 51.9, 28.5, 33.5, 30.9, 32.2, 13.5, 12.5, 58.2, 37.9],
    CORE[3]: [26.8, 24.5, 26.4, 23.7, 33.5, 27.9, 27.8, 26.1, 28.0, 18.9, 13.2, 33.6, 29.9],
    CORE[4]: [33.9, 30.1, 39.4, 30.6, 39.9, 31.3, 37.4, 31.7, 41.0, 18.9, 20.1, 44.3, 37.9],
    "gpt4/output_gpt4.json": [
        26.1,
        22.3,
        37.0,
        7.0,
        39.2,
        27.4,
        33.6,
        17.4,
        35.6,
        16.2,
        9.2,
        45.8,
        19.5,
    ],
    "llavar/output_llavar.json": [
        25.2,
        21.9,
        25.0,
        16.7,
        34.8,
        30.7,
        24.2,
        22.1,
        23.0,
        13.5,
        15.3,
        42.6,
        21.9,
    ],
}
TASK = [
    ("FQA", "figure"),
    ("GPS", "geometry"),
    ("MWP", "math word"),
    ("TQA", "textbook"),
    ("VQA", "visual"),
]
SKILLS = [
    ("ALG", "algebraic"),
    ("ARI", "arithmetic"),
    ("GEO", "geometry"),
    ("LOG", "logical"),
    ("NUM", "numeric"),
    ("SCI", "scientific"),
    ("STA", "statistical"),
]


def table_one(path):
    rows = json.loads(raw(PAPER, "results/" + path))
    report = json.loads(raw(PAPER, "results/" + path.replace("/output_", "/scores_")))
    subsets = {"ALL": list(rows)}
    report_groups = {"ALL": report["average"]}
    for field, lookups in [("task", TASK), ("skills", SKILLS)]:
        for header, token in lookups:
            key = next(k for k in report[field] if token in k.lower())
            subsets[header] = [
                pid
                for pid, r in rows.items()
                if (
                    key in r["metadata"][field]
                    if isinstance(r["metadata"][field], list)
                    else key == r["metadata"][field]
                )
            ]
            report_groups[header] = report[field][key]
    metrics = []
    for header, paper_value in zip(HEADERS, PUBLISHED[path]):
        ids = subsets[header]
        n = len(ids)
        saved = sum(bool(rows[pid]["true_false"]) for pid in ids)
        public = sum(normalize(rows[pid], "float") == rows[pid]["answer"] for pid in ids)
        source = report_groups[header]
        metrics.append(
            {
                "metric": header,
                "n": n,
                "saved_correct": saved,
                "public_scorer_correct": public,
                "paper_percent": paper_value,
                "saved_count_equals_scores_file": saved == source["correct"]
                and n == source["total"],
                "saved_rounds_to_paper": abs(saved / n * 100 - paper_value) <= 0.0500000001,
                "public_rounds_to_paper": abs(public / n * 100 - paper_value) <= 0.0500000001,
            }
        )
    return path, metrics


PDF_METADATA = {
    "iclr": {
        "url": "https://proceedings.iclr.cc/paper_files/paper/2024/file/663bce02a0050c4a11f1eb8a7f1429d3-Paper-Conference.pdf",
        "sha256": "95d79baf90ff46923a73fe29f1a33e05115c5e068b2d923906b50d63070628ba",
        "page_number": 6,
    },
    "arxiv_v3": {
        "url": "https://arxiv.org/pdf/2310.02255v3",
        "sha256": "ee5a616e9481f0f0d6b8ccc9e6d261f1c35fcb0b9c64d1c5c9d2d9462d6fc5e9",
        "page_number": 7,
    },
    "arxiv_v1": {
        "url": "https://arxiv.org/pdf/2310.02255v1",
        "sha256": "e6b25f084c455b9657f5e43b73cdf38b2473bc2db7cf198ab261e78d70ef99b0",
        "page_number": 6,
    },
    "arxiv_v2": {
        "url": "https://arxiv.org/pdf/2310.02255v2",
        "sha256": "cc93970065643be4b97b5b11ecdabe1615f7b759f9dd8c9815aa80bc4592bd7d",
        "page_number": 7,
    },
}


def publication_report(source):
    out = dict(source)
    # Keep one record for each model, hashing all downloaded inputs separately.
    model = {}
    for path, record in source["archives"].items():
        model[path] = {
            "rows": record["counts"]["n"],
            "complete": record["counts"].get("rows_with_all_scoring_fields", 0),
            "saved_correct": record["counts"].get("saved_correct", 0),
            "prediction_disagreements": {
                r: vals.get("prediction_disagreements", 0) for r, vals in record["rules"].items()
            },
            "flag_disagreements": {
                r: vals.get("flag_disagreements", 0) for r, vals in record["rules"].items()
            },
        }
        if path in CORE:
            model[path]["first_release_equal"] = [
                record["first_release_output_identical"],
                record["first_release_scores_identical"],
            ]
        if path in ["gpt4/output_gpt4.json", "llavar/output_llavar.json"]:
            model[path]["witnesses"] = {
                r: [i["pid"] for i in w] for r, w in record["witnesses"].items()
            }
    out["archives"] = model
    out["table2_headers"] = HEADERS
    out["table2_comparison"] = {}
    for path, metrics in source["table2_comparison"].items():
        fields = (
            "n",
            "saved_correct",
            "public_scorer_correct",
            "paper_percent",
            "saved_count_equals_scores_file",
            "saved_rounds_to_paper",
        )
        out["table2_comparison"][path] = {k: [v[k] for v in metrics] for k in fields}
    out["source_versions"] = [
        {k: x[k] for k in ["revision", "int_call_expressions", "full_evaluation_loops"]}
        for x in source["source_versions"]
    ]
    out["extraction_protocol"] = {}
    for path, row in source["extraction_protocol"].items():
        out["extraction_protocol"][path] = {
            "input_field": row["input_field"],
            "counts": row["counts"],
            "witnesses": {
                kind: [v["pid"] for v in records] for kind, records in row["witnesses"].items()
            },
        }
    prefix = "https://raw.githubusercontent.com/lupantech/MathVista/"
    out["path_prefix"] = prefix
    out["input_sha256"] = {
        u.removeprefix(prefix): v for u, v in sorted(source["input_sha256"].items())
    }
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Write aggregate JSON to this path")
    parser.add_argument(
        "--full-output", type=Path, help="Optional detailed diagnostics for local review"
    )
    args = parser.parse_args()
    out = {
        "archive_revision": PAPER,
        "first_public_revision": FIRST,
        "candidate_rules": {
            "direct": "str(int(x))",
            "float": "str(int(float(x)))",
            "whole": "float(x), reject non-whole, then str(int(x))",
            "rounded": "str(round(float(x)))",
        },
        "publication_pdf_metadata_from_prior_source_check": PDF_METADATA,
    }
    with ThreadPoolExecutor(max_workers=5) as pool:
        out["archives"] = dict(pool.map(inspect_archive, PATHS))
    with ThreadPoolExecutor(max_workers=5) as pool:
        out["source_versions"] = list(pool.map(source, HISTORY))
    out["pipeline_sources"] = [
        pipeline_source(p)
        for p in ["evaluation/extract_answer.py", "evaluation/generate_response.py"]
    ]
    with ThreadPoolExecutor(max_workers=5) as pool:
        out["extraction_protocol"] = dict(pool.map(protocol_one, CORE))
    with ThreadPoolExecutor(max_workers=5) as pool:
        out["table2_comparison"] = dict(pool.map(table_one, PUBLISHED))
    out["cross_row_paper_matches"] = {}
    for path, metrics in out["table2_comparison"].items():
        out["cross_row_paper_matches"][path] = {
            other: sum(
                abs(m["saved_correct"] / m["n"] * 100 - p) <= 0.0500000001
                for m, p in zip(metrics, values)
            )
            for other, values in PUBLISHED.items()
        }
    out["input_sha256"] = HASHES
    if args.full_output:
        args.full_output.write_text(
            json.dumps(out, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
    if args.output:
        args.output.write_text(
            json.dumps(publication_report(out), ensure_ascii=False, indent=2, sort_keys=True)
            + "\n",
            encoding="utf-8",
        )
    summary = {
        "files": len(out["archives"]),
        "complete_rows": sum(
            d["counts"].get("rows_with_all_scoring_fields", 0) for d in out["archives"].values()
        ),
        "core_same_name_paper_cell_matches": {
            p: sum(m["saved_rounds_to_paper"] for m in rows)
            for p, rows in out["table2_comparison"].items()
        },
        "source_versions": len(out["source_versions"]),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
