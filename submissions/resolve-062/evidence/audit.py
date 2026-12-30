#!/usr/bin/env python3
"""Original narrow literal-factor-order audit of published model predictions.
No model is run. No model-produced code is executed. Only a pinned, reviewed,
function-only historical string checker is loaded after SHA-256 verification.
"""

import argparse
import ast
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import warnings
import zipfile

ARCHIVE_SHA = "c890f6dbd465c09b8a39b8773438cf98ca73434c9304f6ce1729e29888d008ff"
CHECKER_SHA = "c4101b1f51a2bb65665194aecd9f761d668c0c248a0350f196c2950e87488527"
HISTORY_SHA = "f300704391f8b626b4eec543d80ff87f0cb9f82baaa7dfbc6cbbb95f97e1d085"
MEMBERS = {
    "DeepSeekMath-Base": (
        "outputs/DeepSeekMath-Base/math-cot-test/results/cot/predictions.json",
        "52553e909bc3d7030dbb96dfca0b4188ad52b72ec83089b9dfe881fda984d766",
    ),
    "DeepSeekMath-Instruct": (
        "outputs/DeepSeekMath-Instruct/math-test/results/cot/predictions.json",
        "cd4896a3d30d82f1da1876acae6760846e8299123c0589df0bfb3f20cdf7a769",
    ),
    "DeepSeekMath-RL": (
        "outputs/DeepSeekMath-RL/math-test/results/cot/predictions.json",
        "02ec6fc9152c84c959293e5fb6b9683db6d1627fb27aab7163bcaebd9308f660",
    ),
}
POWER = r"(?:\^(?:\d+|\{\d+\}))?"
MONOMIAL = rf"(?:\d*[a-z]{POWER}|\d+)"
POLYNOMIAL = re.compile(rf"[+-]?{MONOMIAL}(?:[+-]{MONOMIAL})*\Z")
PREFIX = re.compile(rf"(?:-?\d*[a-z]{POWER}|-?\d+|-)?\Z")
FACTOR = re.compile(rf"\(([^()]*)\){POWER}")


def checked_bytes(path, expected):
    raw = path.read_bytes()
    got = hashlib.sha256(raw).hexdigest()
    if got != expected:
        raise ValueError(f"SHA-256 mismatch for {path.name}: {got}")
    return raw


def load_checker(path):
    raw = checked_bytes(path, CHECKER_SHA)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        tree = ast.parse(raw)
        if not all(isinstance(n, ast.FunctionDef) for n in tree.body):
            raise ValueError("Historical checker has unexpected top-level code")
        ns = {}
        exec(compile(tree, str(path), "exec"), ns)
    return ns["is_equiv"], ns["_strip_string"]


def parse_product(normalized):
    """Univariate integer polynomials as adjacent parenthesized literal factors.
    Prefix must remain literally identical. No expansion, coefficient arithmetic,
    sign redistribution, division, functions, lists, equations or factor rewriting.
    """
    start = normalized.find("(")
    if start < 0:
        return None
    prefix = normalized[:start]
    if not PREFIX.fullmatch(prefix):
        return None
    factors, pos = [], start
    while pos < len(normalized):
        m = FACTOR.match(normalized, pos)
        if not m or not POLYNOMIAL.fullmatch(m[1]):
            return None
        factors.append(m[0])
        pos = m.end()
    if len(factors) < 2:
        return None
    variables = set(re.findall(r"[a-z]", normalized))
    if len(variables) != 1:
        return None
    return prefix, tuple(factors)


def factor_only(a, b, strip):
    # Equations cannot enter the relaxation through the checker's short-LHS rule.
    if not isinstance(a, str) or not isinstance(b, str) or "=" in a or "=" in b:
        return False
    try:
        na, nb = strip(a), strip(b)
    except Exception:
        return False
    pa, pb = parse_product(na), parse_product(nb)
    return bool(pa and pb and pa[0] == pb[0] and Counter(pa[1]) == Counter(pb[1]))


def controls(eq, strip):
    cases = [
        ("paper_example", "4(x+1)(x-1)", "4(x-1)(x+1)", True),
        ("three_factors", "(2x+3)(2x-1)(2x+1)", "(2x+1)(2x-1)(2x+3)", True),
        ("repeated_factor", "x(x+1)(x+1)(x-2)", "x(x-2)(x+1)(x+1)", True),
        ("format_and_order", r"4\left(x+1\right)\left(x-1\right)", "4(x-1)(x+1)", True),
        ("changed_coefficient", "4(x+1)(x-1)", "5(x-1)(x+1)", False),
        ("changed_sign", "4(x+1)(x-1)", "4(x-1)(x-1)", False),
        ("lost_multiplicity", "(x+1)(x+1)(x-2)", "(x-2)(x+1)", False),
        ("inside_factor_rewrite", "(x+1)(x-1)", "(1+x)(x-1)", False),
        ("expanded_form", "4(x+1)(x-1)", "4x^2-4", False),
        ("commas_are_not_products", "(1,2)(3,4)", "(3,4)(1,2)", False),
        ("equations_excluded", "(x+1)(x-1)=0", "(x-1)(x+1)=0", False),
        ("multiple_variables_excluded", "(x+1)(y+1)", "(y+1)(x+1)", False),
    ]
    result = []
    for name, a, b, wanted in cases:
        got = factor_only(a, b, strip)
        if got != wanted:
            raise AssertionError(f"Control failed: {name}: {got}")
        result.append({"name": name, "factor_only": got, "legacy_accepts": bool(eq(a, b))})
    return result


def unique_single(value):
    if not isinstance(value, list) or not value or not all(isinstance(x, str) for x in value):
        return None
    values = list(dict.fromkeys(value))
    return values[0] if len(values) == 1 else None


def audit(archive, eq, strip):
    summaries = []
    changes = []
    with zipfile.ZipFile(archive) as z:
        for model, (member, expected) in MEMBERS.items():
            raw = z.read(member)
            if hashlib.sha256(raw).hexdigest() != expected:
                raise ValueError(f"Member hash mismatch: {member}")
            records = json.loads(raw)
            counts = Counter()
            ids = set()
            for row_number, row in enumerate(records, 1):
                if row["id"] in ids:
                    raise ValueError("Duplicate record id")
                ids.add(row["id"])
                if row.get("category") not in {"algebra", "intermediate_algebra"}:
                    continue
                counts["algebra_rows"] += 1
                gold = unique_single(row.get("answer"))
                pred = unique_single(row.get("prediction"))
                if gold is None:
                    counts["excluded_non_single_gold"] += 1
                    continue
                if pred is None:
                    counts["excluded_non_single_prediction"] += 1
                    continue
                counts["audited_single_string_pairs"] += 1
                before = bool(eq(pred, gold))
                added = (not before) and factor_only(pred, gold, strip)
                after = before or added
                counts["legacy_accepts"] += before
                counts["relaxed_accepts"] += after
                try:
                    gold_parsed = parse_product(strip(gold))
                except Exception:
                    gold_parsed = None
                counts["gold_in_narrow_factor_grammar"] += bool(gold_parsed)
                counts["changed_false_to_true"] += added
                if added:
                    na, nb = strip(pred), strip(gold)
                    pa, pb = parse_product(na), parse_product(nb)
                    assert pa and pb and pa[0] == pb[0] and Counter(pa[1]) == Counter(pb[1])
                    # Auditable formulas only; no question or model chain-of-thought copied.
                    changes.append(
                        {
                            "model": model,
                            "member": member,
                            "row_1_based": row_number,
                            "record_id": row["id"],
                            "category": row["category"],
                            "normalized_prediction": na,
                            "normalized_reference": nb,
                            "prefix": pa[0],
                            "prediction_factors": list(pa[1]),
                            "reference_factors": list(pb[1]),
                            "legacy": False,
                            "relaxed": True,
                            "archived_accuracy": row.get("accuracy"),
                            "prediction_sha256": hashlib.sha256(pred.encode()).hexdigest(),
                            "reference_sha256": hashlib.sha256(gold.encode()).hexdigest(),
                        }
                    )
            summaries.append(
                {
                    "model": model,
                    "member": member,
                    "member_sha256": expected,
                    "archive_records": len(records),
                    **dict(counts),
                }
            )
    return summaries, changes


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("checker", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument(
        "--history-checker",
        type=Path,
        help="Optional first-release equivalent.py for static-only history audit",
    )
    args = parser.parse_args()
    checked_bytes(args.archive, ARCHIVE_SHA)
    eq, strip = load_checker(args.checker)
    control_results = controls(eq, strip)
    summaries, changes = audit(args.archive, eq, strip)
    history = None
    if args.history_checker:
        history_raw = checked_bytes(args.history_checker, HISTORY_SHA)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", SyntaxWarning)
            history_tree = ast.parse(history_raw)
        history = {
            "sha256": HISTORY_SHA,
            "commit": "928af07ab540ab5d598a32c80955c6e27fba7df7",
            "order_definitions": sum(
                isinstance(n, ast.FunctionDef) and n.name == "order" for n in ast.walk(history_tree)
            ),
            "order_direct_call_lines": [
                n.lineno
                for n in ast.walk(history_tree)
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "order"
            ],
            "executed": False,
        }
    report = {
        "archive_sha256": ARCHIVE_SHA,
        "checker_sha256": CHECKER_SHA,
        "scope": "Only archive categories algebra/intermediate_algebra; require exactly one distinct literal string in each answer/prediction array. Repeated identical strings are deduplicated; differing answers are excluded. Apply the same archived input strings and historical normalization under both rules. New accepts only identical prefix plus the same multiset of two or more adjacent parenthesized univariate integer-polynomial literal factors.",
        "not_original_run": True,
        "historical_static_audit": history,
        "controls": control_results,
        "summaries": summaries,
        "changes": changes,
    }
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(text)
    else:
        print(text, end="")
    print(
        json.dumps(
            {"models": len(summaries), "total_changed": len(changes), "summaries": summaries},
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
