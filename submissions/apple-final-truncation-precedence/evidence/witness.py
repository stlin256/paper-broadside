#!/usr/bin/env python3
"""AST witness for APPLE's pre-fix final-truncation expression.

Only the standard library is used. The upstream source is read from --upstream,
then its SHA-256 is checked before the assignment expression is extracted and
executed. No upstream source is bundled in this package.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
from pathlib import Path
import sys

EXPECTED_SHA256 = "3fc0e300e84c66b1906632614fef96ec8491b65894a049146d14d6fbf2a0d749"
FIXED_SHA256 = "f7a5b425dd0711f3ac87f50e1e7e4606009b877600a4661e3aa85d5f2e3291f8"
EXPECTED_FUNCTION = "_process_env_step"
EXPECTED_TARGET = "converted_truncation"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def find_assignment(tree: ast.AST) -> ast.Assign:
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == EXPECTED_FUNCTION:
            for child in ast.walk(node):
                if isinstance(child, ast.Assign):
                    if any(
                        isinstance(target, ast.Name) and target.id == EXPECTED_TARGET
                        for target in child.targets
                    ):
                        return child
    raise LookupError(f"could not find {EXPECTED_TARGET!r} in {EXPECTED_FUNCTION!r}")


def execute_expression(expr: ast.expr, *, truncated: object, new_step_count: object, max_steps: object) -> object:
    expression = ast.Expression(body=expr)
    ast.fix_missing_locations(expression)
    code = compile(expression, "<upstream converted_truncation expression>", "eval")
    return eval(
        code,
        {"__builtins__": {}},
        {
            "ret": type("Ret", (), {"truncated": truncated})(),
            "new_step_count": new_step_count,
            "self": type("Self", (), {"max_episode_steps": max_steps})(),
        },
    )


def expected_conversion(*, truncated: object, new_step_count: object, max_steps: object) -> object:
    # This is the intended boolean condition, written independently of the
    # extracted upstream expression for the comparison.
    return truncated and new_step_count == max_steps


def extract_expression(upstream: Path, expected_hash: str) -> tuple[ast.Assign, ast.expr, str]:
    actual_hash = sha256(upstream)
    if actual_hash != expected_hash:
        raise SystemExit(
            f"SHA-256 mismatch for {upstream}: expected {expected_hash}, got {actual_hash}"
        )
    source = upstream.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(upstream))
    assignment = find_assignment(tree)
    return assignment, assignment.value, actual_hash


def run(upstream: Path, fixed_upstream: Path | None = None) -> dict[str, object]:
    assignment, expression, actual_hash = extract_expression(upstream, EXPECTED_SHA256)
    expression_dump = ast.dump(expression, include_attributes=False)

    cases = [
        # Normal final timeout. This is the hard counterexample for max_steps > 1.
        {"name": "final_timeout_max64", "truncated": True, "new_step_count": 64, "max_steps": 64},
        {"name": "final_timeout_max63", "truncated": True, "new_step_count": 63, "max_steps": 63},
        # Normal non-final truncation.
        {"name": "nonfinal_truncation_max64", "truncated": True, "new_step_count": 63, "max_steps": 64},
        # A terminated transition is not a truncation.
        {"name": "terminated_or_no_truncation", "truncated": False, "new_step_count": 64, "max_steps": 64},
        # The caller's prior done flag zeros the incremented count.
        {"name": "prior_done_zeroed_count", "truncated": True, "new_step_count": 0, "max_steps": 64},
        # Boundary where the precedence bug is masked.
        {"name": "one_step_boundary", "truncated": True, "new_step_count": 1, "max_steps": 1},

    ]
    results: list[dict[str, object]] = []
    for case in cases:
        upstream_value = execute_expression(
            expression,
            truncated=case["truncated"],
            new_step_count=case["new_step_count"],
            max_steps=case["max_steps"],
        )
        intended = expected_conversion(
            truncated=case["truncated"],
            new_step_count=case["new_step_count"],
            max_steps=case["max_steps"],
        )
        results.append({**case, "upstream_value": upstream_value, "intended_value": intended, "mismatch": upstream_value != intended})

    exception_cases = [
        {"name": "invalid_truncated_operand", "truncated": "yes", "new_step_count": 64, "max_steps": 64},
        {"name": "invalid_count_operand", "truncated": True, "new_step_count": "64", "max_steps": 64},
    ]
    exceptions: list[dict[str, object]] = []
    for case in exception_cases:
        try:
            value = execute_expression(
                expression,
                truncated=case["truncated"],
                new_step_count=case["new_step_count"],
                max_steps=case["max_steps"],
            )
        except Exception as exc:  # record the branch, do not hide it
            exceptions.append({**case, "exception_type": type(exc).__name__, "exception": str(exc)})
        else:
            exceptions.append({**case, "value": value, "exception_type": None})

    exhaustive = []
    for max_steps in range(1, 65):
        upstream_value = execute_expression(
            expression, truncated=True, new_step_count=max_steps, max_steps=max_steps
        )
        intended = expected_conversion(
            truncated=True, new_step_count=max_steps, max_steps=max_steps
        )
        exhaustive.append(
            {
                "max_steps": max_steps,
                "upstream_value": upstream_value,
                "intended_value": intended,
                "mismatch": upstream_value != intended,
            }
        )
    assert [row["max_steps"] for row in exhaustive if row["mismatch"]] == list(range(2, 65))
    assert [c["name"] for c in results if c["mismatch"]] == ["final_timeout_max64", "final_timeout_max63"]
    assert all(c["exception_type"] == "TypeError" for c in exceptions)
    zero_probe = execute_expression(expression, truncated=True, new_step_count=0, max_steps=0)
    assert zero_probe is True
    exhaustive_nontruncated = []
    for new_step_count in range(0, 65):
        upstream_value = execute_expression(
            expression, truncated=False, new_step_count=new_step_count, max_steps=64
        )
        intended = expected_conversion(
            truncated=False, new_step_count=new_step_count, max_steps=64
        )
        exhaustive_nontruncated.append(
            {
                "new_step_count": new_step_count,
                "upstream_value": upstream_value,
                "intended_value": intended,
                "mismatch": upstream_value != intended,
            }
        )
    assert not any(c["mismatch"] for c in exhaustive_nontruncated)
    fixed_info: dict[str, object] | None = None
    if fixed_upstream is not None:
        fixed_assignment, fixed_expression, fixed_hash = extract_expression(
            fixed_upstream, FIXED_SHA256
        )
        corrected = [execute_expression(fixed_expression, truncated=True,
                                        new_step_count=n, max_steps=n) for n in range(1, 65)]
        assert all(corrected)
        fixed_info = {
            "final_timeout_max63": corrected[62],
            "positive_final_matches": sum(corrected),
            "path": fixed_upstream.name,
            "sha256": fixed_hash,
            "assignment_line": fixed_assignment.lineno,
            "extracted_expression": ast.dump(fixed_expression, include_attributes=False),
            "final_timeout_max64": execute_expression(
                fixed_expression, truncated=True, new_step_count=64, max_steps=64
            ),
        }

    return {
        "upstream": upstream.name,
        "upstream_sha256": actual_hash,
        "function": EXPECTED_FUNCTION,
        "assignment_target": EXPECTED_TARGET,
        "assignment_line": assignment.lineno,
        "extracted_expression": expression_dump,
        "cases": results,
        "exception_cases": exceptions,
        "zero_limit_expression_only": {"new_step_count": 0, "max_steps": 0, "truncated": True,
                                       "observed": zero_probe, "reachability": "not tested"},
        "final_bitwise_intermediates": {str(n): True & n for n in (63, 64)},
        "exhaustive_final_timeout_max_1_to_64": exhaustive,
        "exhaustive_mismatch_count": sum(1 for item in exhaustive if item["mismatch"]),
        "nontruncated_count_0_to_64_limit_64": exhaustive_nontruncated,
        "exhaustive_nontruncated_mismatch_count": sum(
            1 for item in exhaustive_nontruncated if item["mismatch"]
        ),
        "fixed_upstream": fixed_info,
        "mismatch_count": sum(1 for item in results if item["mismatch"]),
        "all_nonmismatch_cases_match": all(
            item["upstream_value"] == item["intended_value"]
            for item in results
            if not item["mismatch"]
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream", required=True, type=Path)
    parser.add_argument("--fixed-upstream", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = run(args.upstream, args.fixed_upstream)
    rendered = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
