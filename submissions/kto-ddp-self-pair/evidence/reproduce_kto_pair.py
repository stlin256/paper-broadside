#!/usr/bin/env python3
"""Execute HALOs' UnpairedPreferenceDataLoader.__iter__ from a pinned file.
Only the Python standard library is used. The upstream method is extracted by AST
and executed unchanged against a tiny protocol-compatible fake loader.
"""
from __future__ import annotations
import argparse, ast, hashlib, json, pathlib

EXPECTED_SHA256 = "f98dd994ac039e2aea23f4f78f07aed5dfe557aeb3a25b8d92286cffdf04648a"

class Example:
    def __init__(self, prompt, prompt_id):
        self.prompt = prompt
        self.prompt_id = prompt_id

class FakeLoader:
    def __init__(self, upstream_iter, items, *, microbatch_size, num_processes,
                 n_epochs=1, n_examples=None, num_skip=0):
        self.microbatch_size = microbatch_size
        self.num_processes = num_processes
        self.n_epochs = n_epochs
        self.n_examples = n_examples
        self.num_skip = num_skip
        self.split = "test"
        self._items = items
        self.calls = []
        self._upstream_iter = upstream_iter

    def get_process_data(self):
        return iter(self._items)

    def tokenize_batch_element(self, prompt, generation, prefix):
        self.calls.append({"prefix": prefix, "prompt": prompt, "generation": generation})
        return {"input_ids": [1], "attention_mask": [1]}

    def collate(self, batch):
        return {"batch": batch}

def extract_guard(path: pathlib.Path):
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == "UnpairedPreferenceDataLoader":
            for child in node.body:
                if isinstance(child, ast.FunctionDef) and child.name == "__init__":
                    for stmt in ast.walk(child):
                        if isinstance(stmt, ast.If) and isinstance(stmt.test, ast.Compare):
                            expr = ast.Expression(stmt.test)
                            ast.fix_missing_locations(expr)
                            return compile(expr, str(path), "eval")
    raise RuntimeError("guard expression not found")

def extract_iter(path: pathlib.Path):
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == "UnpairedPreferenceDataLoader":
            for child in node.body:
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) and child.name == "__iter__":
                    mod = ast.Module(body=[child], type_ignores=[])
                    ast.fix_missing_locations(mod)
                    ns = {}
                    exec(compile(mod, str(path), "exec"), ns, ns)
                    return ns["__iter__"]
    raise RuntimeError("UnpairedPreferenceDataLoader.__iter__ not found")

def run_case(upstream_iter, name, items, **kwargs):
    loader = FakeLoader(upstream_iter, items, **kwargs)
    generator = upstream_iter(loader)
    outputs, shifts = [], []
    for output in generator:
        outputs.append(output)
        shifts.append(list(generator.gi_frame.f_locals["indices"]))
    return {"name": name, "calls": loader.calls, "outputs": outputs, "local_indices": shifts}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--upstream", required=True)
    args = ap.parse_args()
    path = pathlib.Path(args.upstream)
    got = hashlib.sha256(path.read_bytes()).hexdigest()
    if got != EXPECTED_SHA256:
        raise SystemExit(f"SHA-256 mismatch: expected {EXPECTED_SHA256}, got {got}")
    fn = extract_iter(path)
    guard_code = extract_guard(path)
    class Guard: pass
    def guard_rejects(microbatch_size, num_processes):
        g = Guard(); g.microbatch_size = microbatch_size; g.num_processes = num_processes
        return bool(eval(guard_code, {"__builtins__": {}}, {"self": g}))
    assert guard_rejects(1, 1)
    assert not guard_rejects(1, 2)
    e0 = Example("x0", "p0")
    e1 = Example("x1", "p1")
    cases = [
        run_case(fn, "normal_microbatch_2", [
            (e0, "y0", "chosen", 1), (e1, "y1", "rejected", -1)
        ], microbatch_size=2, num_processes=1),
        run_case(fn, "rank_0", [
            (e0, "y0", "chosen", 1)
        ], microbatch_size=1, num_processes=2),
        run_case(fn, "rank_1", [
            (e1, "y1", "rejected", -1)
        ], microbatch_size=1, num_processes=2),
        run_case(fn, "skip_branch", [
            (e0, "y0", "chosen", 1)
        ], microbatch_size=1, num_processes=2, num_skip=1),
    ]
    normal = cases[0]["calls"]
    assert cases[0]["local_indices"] == [[1, 0]]
    assert [x["generation"] for x in normal if x["prefix"] == "KL"] == ["y1", "y0"]
    for rank, case in enumerate(cases[1:3]):
        case["rank"] = rank
        assert case["local_indices"] == [[0]]
        pairs = [(x["prompt"], x["generation"]) for x in case["calls"] if x["prefix"] == "KL"]
        assert pairs == [(f"x{rank}", f"y{rank}")]
    assert not cases[3]["outputs"] and not cases[3]["calls"]
    report = {
        "sha256": got,
        "cases": cases,
        "guard": {"1x1_rejected": guard_rejects(1, 1), "1x2_rejected": guard_rejects(1, 2)},
        "assertions": {
            "normal_cross_pair": True,
            "ddp_microbatch_one_self_pair": True,
            "skip_branch_no_yield": True,
        },
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
