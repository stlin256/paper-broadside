#!/usr/bin/env python3
"""Stdlib AST witness for the padded-token cap_len defect.

By default both files are fetched in memory. Pass --upstream and --fixed
for local inputs. Only --output writes a file.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import urllib.request
from pathlib import Path
from typing import Any

EXPECTED_SHA256 = (
    "12c9de86948c0325da34a565d1482b1c8639eba670f1e603bb20bfcb2061b1d5"
)
EXPECTED_FIXED_SHA256 = (
    "86e0eb1ad9db0fc6b428aface8562adf8291aeb360ab7c408b91037e29cc21df"
)


def read_source(path, commit):
    if path:
        return Path(path).read_bytes()
    url = ("https://raw.githubusercontent.com/GuyTevet/motion-diffusion-model/"
           f"{commit}/data_loaders/humanml/motion_loaders/comp_v6_model_dataset.py")
    with urllib.request.urlopen(url, timeout=30) as response:
        return response.read()


def _is_buggy_cap_len(value: ast.AST) -> bool:
    return (
        isinstance(value, ast.Call)
        and isinstance(value.func, ast.Name)
        and value.func.id == "len"
        and len(value.args) == 1
        and isinstance(value.args[0], ast.Subscript)
        and isinstance(value.args[0].value, ast.Name)
        and value.args[0].value.id == "tokens"
        and isinstance(value.args[0].slice, ast.Name)
        and value.args[0].slice.id == "bs_i"
    )


def _is_fixed_cap_len(value: ast.AST) -> bool:
    return (
        isinstance(value, ast.BinOp)
        and isinstance(value.op, ast.Add)
        and isinstance(value.right, ast.Constant)
        and value.right.value == 1
        and isinstance(value.left, ast.Call)
        and isinstance(value.left.func, ast.Attribute)
        and value.left.func.attr == "index"
        and isinstance(value.left.func.value, ast.Subscript)
        and isinstance(value.left.func.value.value, ast.Name)
        and value.left.func.value.value.id == "tokens"
        and isinstance(value.left.func.value.slice, ast.Name)
        and value.left.func.value.slice.id == "bs_i"
    )


def find_cap_len_expression(tree: ast.AST, predicate) -> tuple[ast.AST, int]:
    candidates: list[tuple[int, ast.AST]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Dict):
            continue
        for key, value in zip(node.keys, node.values):
            if isinstance(key, ast.Constant) and key.value == "cap_len" and predicate(value):
                candidates.append((getattr(value, "lineno", 10**9), value))
    if not candidates:
        raise ValueError("could not find the upstream cap_len expression")
    return min(candidates, key=lambda item: item[0])[1], min(candidates)[0]


def execute_expression(expression: ast.AST, tokens: list[list[str]], bs_i: int) -> dict[str, Any]:
    env = {"tokens": tokens, "bs_i": bs_i}
    try:
        compiled = compile(
            ast.fix_missing_locations(ast.Expression(body=expression)),
            "<upstream AST>",
            "eval",
        )
        value = eval(compiled, {"__builtins__": {"len": len}}, env)
        return {"value": value, "exception": None}
    except Exception as exc:  # exercise the real expression's error branch
        return {"value": None, "exception": f"{type(exc).__name__}: {exc}"}


def expected_cap_len(tokens: list[str]) -> int:
    return tokens.index("eos/OTHER") + 1


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream")
    parser.add_argument("--fixed", help="optional pinned file after the upstream fix")
    parser.add_argument("--output")
    args = parser.parse_args()

    raw = read_source(args.upstream, "af061ca7c7077fb144c0094a5a72932b967647b6")
    digest = hashlib.sha256(raw).hexdigest()
    if digest != EXPECTED_SHA256:
        raise SystemExit(f"SHA-256 mismatch: {digest} != {EXPECTED_SHA256}")

    tree = ast.parse(raw.decode("utf-8"), filename="upstream.py")
    expression, source_line = find_cap_len_expression(tree, _is_buggy_cap_len)

    fixed_raw = read_source(args.fixed, "63edacf84e0fe2961ce8def9019d870f558a4df3")
    fixed_digest = hashlib.sha256(fixed_raw).hexdigest()
    if fixed_digest != EXPECTED_FIXED_SHA256:
        raise SystemExit("fixed SHA-256 mismatch")
    fixed_tree = ast.parse(fixed_raw, filename="fixed.py")
    fixed_expression, fixed_source_line = find_cap_len_expression(fixed_tree, _is_fixed_cap_len)
    mm_expression, mm_line = find_cap_len_expression(fixed_tree, _is_buggy_cap_len)
    assert (source_line, fixed_source_line, mm_line) == (214, 218, 231)

    padded_short = ["sos/OTHER", "walk/VERB", "eos/OTHER"] + ["unk/OTHER"] * 19
    padded_empty = ["sos/OTHER", "eos/OTHER"] + ["unk/OTHER"] * 20
    full_length = ["sos/OTHER"] + [f"w{i}/VERB" for i in range(20)] + ["eos/OTHER"]
    no_eos = ["sos/OTHER", "walk/VERB"] + ["unk/OTHER"] * 20

    cases = [
        ("short_caption_padded_first_item", [padded_short], 0),
        ("short_caption_padded_last_item", [padded_short, padded_empty], 1),
        ("empty_caption_padded", [padded_empty], 0),
        ("max_length_caption_control", [full_length], 0),
        ("missing_eos_exception", [no_eos], 0),
        ("batch_index_out_of_range", [padded_short], 1),
    ]

    results = []
    for name, batch_tokens, batch_index in cases:
        upstream = execute_expression(expression, batch_tokens, batch_index)
        fixed = execute_expression(fixed_expression, batch_tokens, batch_index)
        mm = execute_expression(mm_expression, batch_tokens, batch_index)
        assert mm == upstream
        expected = None
        expected_exception = None
        try:
            expected = expected_cap_len(batch_tokens[batch_index])
        except Exception as exc:
            expected_exception = f"{type(exc).__name__}: {exc}"
        assert fixed == {"value": expected, "exception": expected_exception}
        if expected is not None:
            assert upstream["value"] == 22
        results.append(
            {
                "case": name,
                "batch_index": batch_index,
                "token_count": len(batch_tokens[batch_index]) if 0 <= batch_index < len(batch_tokens) else None,
                "eos_index_plus_one": expected,
                "expected_exception": expected_exception,
                "upstream_cap_len": upstream["value"],
                "upstream_exception": upstream["exception"],
                "fixed_cap_len": fixed["value"],
                "fixed_exception": fixed["exception"],
                "fixed_mm_cap_len": mm["value"],
                "fixed_mm_exception": mm["exception"],
                "difference": (
                    upstream["value"] - expected
                    if upstream["value"] is not None and expected is not None
                    else None
                ),
            }
        )

    out = {
        "upstream_sha256": digest,
        "fixed_sha256": fixed_digest,
        "ast_executed": "the first upstream dictionary value matching cap_len=len(tokens[bs_i])",
        "upstream_source_line": source_line,
        "fixed_source_line": fixed_source_line,
        "fixed_mm_source_line": mm_line,
        "correct_rule": "tokens.index('eos/OTHER') + 1, the pre-padding sentence length",
        "cases": results,
        "conclusion": (
            "The old generated_motion and the post-fix mm_generated_motions expressions return "
            "22 for short captions. Only fixed generated_motion uses EOS-inclusive length, "
            "while malformed inputs expose the distinct exception behavior."
        ),
    }
    if args.output:
        Path(args.output).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
