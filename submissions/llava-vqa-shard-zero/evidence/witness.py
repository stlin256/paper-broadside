#!/usr/bin/env python3
"""AST-only witness for the LLaVA VQA shard boundary bug.

The witness downloads two fixed upstream revisions, extracts only the real
split_list/get_chunk function definitions with the standard-library AST, and
executes them with no third-party imports or copied upstream source.
"""

import ast
import hashlib
import json
import math
import urllib.request
import pathlib
import sys


BASE = "https://raw.githubusercontent.com/haotian-liu/LLaVA/"
OLD = "c121f0432da27facab705978f83c4ada465e46fd"
FIX = "f65da796ec0a50bbd01a17218affb6e8341ace60"
FILES = {
    "model_vqa.py": {
        "path": "llava/eval/model_vqa.py",
        "old_sha256": "51e892a0d3e2b23572b951fb6d99f8a1b2aec976fc9e299a4493a7d60dd9c94b",
        "fix_sha256": "19ed5548a6b4fe52163734262762f8dfd2c76baa401d77bb11c8bdd9c189940e",
    },
    "model_vqa_loader.py": {
        "path": "llava/eval/model_vqa_loader.py",
        "old_sha256": "c91a9ea3b5cb4cc27799ba9585a0d2a1f33c37ed822ae21ba4b5b20444f90681",
        "fix_sha256": "2b8b91be2f8e6ba977ed13debc6f1e6ce9ac96d06c06e7a28541ce9553ffd2fe",
    },
    "model_vqa_mmbench.py": {
        "path": "llava/eval/model_vqa_mmbench.py",
        "old_sha256": "e4c9234a948f8ac9cca95a55a5a2c5d0d0f04aa611c21d62736a5266599be242",
        "fix_sha256": "50761863c5b2531eb825bf306c6a00765b7482edcbb1bf44f797874e5c84a085",
    },
    "model_vqa_science.py": {
        "path": "llava/eval/model_vqa_science.py",
        "old_sha256": "0a36c1ad38d47d006799893ccb8a0e71d8944765bb86924597533535ec1cd4cf",
        "fix_sha256": "83b1385a7550267199ba11d38d4bcc32ae2d0ab85e4d627fb547a8430b33565d",
    },
}


def download(commit, path, expected):
    url = BASE + commit + "/" + path
    source = urllib.request.urlopen(url, timeout=30).read()
    actual = hashlib.sha256(source).hexdigest()
    if actual != expected:
        raise AssertionError((url, expected, actual))
    return source


def extract_functions(source):
    tree = ast.parse(source.decode("utf-8"))
    wanted = {"split_list", "get_chunk"}
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in wanted]
    if {n.name for n in nodes} != wanted:
        raise AssertionError("missing target functions")
    namespace = {"math": math}
    module = ast.Module(body=nodes, type_ignores=[])
    exec(compile(ast.fix_missing_locations(module), "upstream-extracted.py", "exec"), namespace)
    return namespace["split_list"], namespace["get_chunk"]


def run_case(split_list, get_chunk, length, workers, worker_index):
    values = list(range(length))
    result = {"length": length, "workers": workers, "worker_index": worker_index}
    try:
        chunks = split_list(values, workers)
        result["chunk_lengths"] = [len(chunk) for chunk in chunks]
        try:
            result["selected"] = get_chunk(values, workers, worker_index)
        except Exception as exc:  # deliberately record the real failure
            result["selected_error"] = type(exc).__name__ + ": " + str(exc)
    except Exception as exc:
        result["split_error"] = type(exc).__name__ + ": " + str(exc)
    return result


def main():
    output_path = pathlib.Path(sys.argv[sys.argv.index("--output") + 1]) if "--output" in sys.argv else pathlib.Path(__file__).with_name("witness-output.txt")
    output = {"repository": "haotian-liu/LLaVA", "old_commit": OLD, "fix_commit": FIX, "files": {}}
    for name, meta in FILES.items():
        old_split, old_get = extract_functions(download(OLD, meta["path"], meta["old_sha256"]))
        fix_split, fix_get = extract_functions(download(FIX, meta["path"], meta["fix_sha256"]))
        cases = [
            (5, 4, 3),   # ceil(5/4)=2, so the old code creates only 3 chunks.
            (6, 4, 3),   # ceil(6/4)=2, still only 3 chunks in the old code.
            (7, 4, 3),   # ceil(7/4)=2, exactly 4 chunks in the old code.
            (0, 3, 0),   # old range(..., step=0) raises before any worker runs.
            (2, 8, 7),   # more workers than questions must still be addressable.
            (13, 1, 0),  # ordinary control case.
        ]
        output["files"][name] = {
            "old": [run_case(old_split, old_get, *case) for case in cases],
            "fixed": [run_case(fix_split, fix_get, *case) for case in cases],
        }
    for file_result in output["files"].values():
        old = file_result["old"]
        fixed = file_result["fixed"]
        if "selected_error" not in old[0] or "selected_error" not in old[1] or "split_error" not in old[3]:
            raise AssertionError("old shard boundary did not reproduce")
        if len(fixed[0]["chunk_lengths"]) != 4 or len(fixed[3]["chunk_lengths"]) != 3:
            raise AssertionError("fixed shard count did not cover all workers")
        if "selected_error" in fixed[0] or "split_error" in fixed[3]:
            raise AssertionError("fixed shard boundary still fails")
    payload = json.dumps(output, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    output_path.write_text(payload, encoding="utf-8")
    print(payload, end="")


if __name__ == "__main__":
    main()
