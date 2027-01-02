#!/usr/bin/env python3
"""AST witness for the CRAFT CGA-CMV forecast-id bug.

This script intentionally uses only the standard library. It downloads two fixed
upstream notebook revisions, verifies their SHA-256, extracts the real loadPairs
function with ast, executes each version against a tiny corpus stub, and checks
a normal pair plus the CMV dummy-reply counterexample.
"""
from __future__ import annotations

import ast
import hashlib
import json
import urllib.request
import io
from contextlib import redirect_stdout
from pathlib import Path
from dataclasses import dataclass
from typing import Any, Callable

BASE = "https://raw.githubusercontent.com/jpwchang/CRAFT"
REVISIONS = {
    "before": {
        "ref": "7b9ca0b26c07f6d3228027e761323cbc60ba467f",
        "sha256": "d2629792d3ac02b566cf94810b4fc2d59b44cb59ad6f1cd19f2f5a92545c1443",
    },
    "fixed": {
        "ref": "83a1e9eebb683420977adaae6cd5acab60ab4f7b",
        "sha256": "a05854d2163b127998fb752ab5bdd1d3b8e4e268e4d2547cc6639d3982e99b48",
    },
}
CONTEXT_SIZE = 16
MAX_LENGTH = 80


@dataclass
class Conversation:
    ident: str
    meta: dict[str, Any]


class Corpus:
    def __init__(self, conversations: list[Conversation]):
        self._conversations = conversations

    def iter_conversations(self):
        return iter(self._conversations)


def fetch_json(revision: dict[str, str]) -> tuple[dict[str, Any], str]:
    url = f"{BASE}/{revision['ref']}/fine_tuning_demo.ipynb"
    with urllib.request.urlopen(url, timeout=30) as response:
        payload = response.read()
    actual = hashlib.sha256(payload).hexdigest()
    if actual != revision["sha256"]:
        raise AssertionError(f"SHA-256 mismatch for {url}: {actual}")
    return json.loads(payload.decode("utf-8")), actual


def extract_load_pairs(notebook: dict[str, Any]) -> tuple[Callable[..., Any], str]:
    source = None
    for cell in notebook.get("cells", []):
        if cell.get("cell_type") != "code":
            continue
        text = "".join(cell.get("source", []))
        if "def loadPairs" in text:
            source = text
            break
    if source is None:
        raise AssertionError("loadPairs cell not found")
    tree = ast.parse(source, filename="fine_tuning_demo.ipynb[cell]")
    fn = next((node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "loadPairs"), None)
    if fn is None:
        raise AssertionError("loadPairs AST node not found")
    module = ast.fix_missing_locations(ast.Module(body=[fn], type_ignores=[]))
    namespace = {"MAX_LENGTH": MAX_LENGTH, "CONTEXT_SIZE": CONTEXT_SIZE}
    code = compile(module, "fine_tuning_demo.ipynb::loadPairs", "exec")
    exec(code, namespace)
    return namespace["loadPairs"], ast.unparse(fn)


def make_dialog(real_count: int, dummy: bool = False) -> list[dict[str, Any]]:
    rows = [{"tokens": [f"w{i}"], "is_attack": 0, "id": f"c{i}"} for i in range(real_count)]
    if dummy:
        rows.append({"tokens": ["UNK"], "is_attack": 1, "id": f"c{real_count - 1}_dummyreply"})
    return rows


def run_version(load_pairs: Callable[..., Any], dialog: list[dict[str, Any]], ident: str, last_only: bool) -> list[tuple[Any, ...]]:
    convo = Conversation(ident, {"split": "test"})
    corpus = Corpus([convo])
    # The actual notebook calls processDialog. We keep that dependency as a
    # minimal test stub while executing loadPairs itself from the upstream AST.
    load_pairs.__globals__["processDialog"] = lambda _voc, _convo: dialog
    return load_pairs(object(), corpus, "test", last_only=last_only)


def main() -> None:
    print("CRAFT CGA-CMV AST witness")
    print(f"source_base={BASE}")
    loaded = {}
    for name, revision in REVISIONS.items():
        notebook, digest = fetch_json(revision)
        loaded[name] = extract_load_pairs(notebook)
        print(f"{name}_ref={revision['ref']}")
        print(f"{name}_sha256={digest}")
        print(f"{name}_ast_function=loadPairs")

    old, old_source = loaded["before"]
    new, new_source = loaded["fixed"]
    print("\nnormal control: two real comments, forecast for second comment")
    normal_dialog = make_dialog(2, dummy=False)
    old_normal = run_version(old, normal_dialog, "normal", last_only=False)[0]
    new_normal = run_version(new, normal_dialog, "normal", last_only=False)[0]
    print(f"before_normal_comment_id={old_normal[3]} context_len={len(old_normal[0])}")
    print(f"fixed_normal_comment_id={new_normal[3]} context_len={len(new_normal[0])}")
    assert old_normal[3] == "c1"
    assert new_normal[3] == "c0"
    assert len(old_normal[0]) == len(new_normal[0]) == 1

    print("\nCMV counterexample: three real comments plus removed-comment dummy")
    cmv_dialog = make_dialog(3, dummy=True)
    old_cmv = run_version(old, cmv_dialog, "cmv", last_only=True)[0]
    new_cmv = run_version(new, cmv_dialog, "cmv", last_only=True)[0]
    real_ids = {"c0", "c1", "c2"}
    print(f"before_cmv_comment_id={old_cmv[3]} context_len={len(old_cmv[0])} joinable={old_cmv[3] in real_ids}")
    print(f"fixed_cmv_comment_id={new_cmv[3]} context_len={len(new_cmv[0])} joinable={new_cmv[3] in real_ids}")
    assert old_cmv[3] == "c2_dummyreply"
    assert new_cmv[3] == "c2"
    assert old_cmv[3] not in real_ids
    assert new_cmv[3] in real_ids

    print("\ncontext-window counterexample: 18 real comments plus dummy")
    long_dialog = make_dialog(18, dummy=True)
    old_long = run_version(old, long_dialog, "long", last_only=True)[0]
    new_long = run_version(new, long_dialog, "long", last_only=True)[0]
    print(f"before_long_comment_id={old_long[3]} context_len={len(old_long[0])}")
    print(f"fixed_long_comment_id={new_long[3]} context_len={len(new_long[0])}")
    assert len(old_long[0]) == 18
    assert len(new_long[0]) == CONTEXT_SIZE
    assert new_long[0][0][0] == "w2"

    print("\nverdict=before implementation stores p_event(c_n) under c_(n+1), so CMV's synthetic c_(N+1) cannot be joined; fixed implementation stores it under c_n and applies CONTEXT_SIZE=16")
    print("upstream_status=83a1e9e is current main HEAD; README says bug fixed on 2024-04-24; no matching PR was found in CRAFT pull requests")
    print("ast_execution=passed")


if __name__ == "__main__":
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        main()
    rendered = buffer.getvalue()
    Path(__file__).with_name("witness-output.txt").write_text(rendered, encoding="utf-8")
    print(rendered, end="")
