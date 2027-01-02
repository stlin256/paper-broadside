#!/usr/bin/env python3
"""AST witness for AdaLoRA's fixed-commit budget mask.

Only Python's standard library is used. The upstream file is supplied separately
with --upstream and is never copied into this package.
"""
import argparse
import ast
import hashlib
import json
import pathlib

EXPECTED_SHA256 = "8a2f94ec9be49c231f9283311b38ef9abeb4c9b9cdf819245f4442efe7012f95"


class Scalar:
    def __init__(self, value):
        self.value = value

    def item(self):
        return self.value


class Mask:
    def __init__(self, values):
        self.values = values

    def sum(self):
        return Scalar(sum(self.values))


class Vector:
    def __init__(self, values):
        self.values = list(values)
        self.data = self

    def __le__(self, other):
        return Mask([value <= other for value in self.values])

    def __gt__(self, other):
        return Mask([value > other for value in self.values])

    def masked_fill_(self, mask, value):
        self.values = [value if keep else old for old, keep in zip(self.values, mask.values)]
        return self


class Flat:
    def __init__(self, values):
        self.values = list(values)


class FakeTorch:
    @staticmethod
    def cat(items):
        values = []
        for item in items:
            values.extend(item.values)
        return Flat(values)

    @staticmethod
    def kthvalue(item, k):
        if k < 1 or k > len(item.values):
            raise ValueError(f"kthvalue k={k} out of range for N={len(item.values)}")
        return (Scalar(sorted(item.values)[k - 1]),)


def find_upstream_nodes(tree):
    mask_fn = next(
        node for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef) and node.name == "mask_to_target_rank"
    )
    threshold = next(
        node for node in ast.walk(mask_fn)
        if isinstance(node, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == "mask_threshold" for target in node.targets)
    )
    mask_expr = next(
        node for node in ast.walk(mask_fn)
        if isinstance(node, ast.Expr)
        and isinstance(node.value, ast.Call)
        and isinstance(node.value.func, ast.Attribute)
        and node.value.func.attr == "masked_fill_"
    )
    ranknum = next(
        node for node in ast.walk(mask_fn)
        if isinstance(node, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == "ranknum" for target in node.targets)
    )
    schedule = next(
        node for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef) and node.name == "schedule_threshold"
    )
    return threshold, mask_expr, ranknum, schedule


def compile_extracted_nodes(nodes):
    """Compile exact upstream AST nodes with a small standard-library fake tensor."""
    threshold, mask_expr, ranknum, schedule = nodes

    def make_function(name, arguments, body):
        function = ast.FunctionDef(
            name=name,
            args=ast.arguments(
                posonlyargs=[],
                args=[ast.arg(arg=argument) for argument in arguments],
                kwonlyargs=[],
                kw_defaults=[],
                defaults=[],
            ),
            body=body,
            decorator_list=[],
        )
        module = ast.fix_missing_locations(ast.Module(body=[function], type_ignores=[]))
        return compile(module, "<fixed-upstream-ast>", "exec")

    namespace = {"torch": FakeTorch}
    exec(
        make_function(
            "threshold",
            ["self", "all_is", "curr_rank"],
            [threshold, ast.Return(value=ast.Name(id="mask_threshold", ctx=ast.Load()))],
        ),
        namespace,
    )
    exec(
        make_function(
            "mask_and_rank",
            ["is_dict", "p", "mask_threshold"],
            [
                ast.Assign(
                    targets=[ast.Name(id="n", ctx=ast.Store())],
                    value=ast.Constant(value="x"),
                ),
                mask_expr,
                ranknum,
                ast.Return(value=ast.Name(id="ranknum", ctx=ast.Load())),
            ],
        ),
        namespace,
    )
    exec(make_function("schedule", ["self", "step"], schedule.body), namespace)
    return namespace["threshold"], namespace["mask_and_rank"], namespace["schedule"]


def run(upstream_path):
    source = pathlib.Path(upstream_path).read_bytes()
    actual_sha256 = hashlib.sha256(source).hexdigest()
    if actual_sha256 != EXPECTED_SHA256:
        raise SystemExit(f"SHA-256 mismatch: {actual_sha256}")
    tree = ast.parse(source.decode("utf-8"), filename=str(upstream_path))
    nodes = find_upstream_nodes(tree)
    threshold, mask_and_rank, schedule = compile_extracted_nodes(nodes)

    class Allocator:
        total_rank = 4
        initial_warmup = 2
        final_warmup = 2
        total_step = 10
        target_rank = 2
        mask_interval = 2

    allocator = Allocator()
    cases = []
    for label, scores, target_rank in (
        ("normal-distinct", [1, 2, 3, 4], 2),
        ("tie-at-cut", [1, 2, 2, 3], 2),
        ("all-tie", [0, 0, 0, 0], 2),
        ("keep-one", [1, 2, 3, 4], 1),
        ("keep-none", [1, 2, 3, 4], 0),
    ):
        mask_threshold = threshold(allocator, [Flat(scores)], target_rank)
        vector = Vector([1] * len(scores))
        retained_count = mask_and_rank({"x": Vector(scores)}, vector, mask_threshold)
        cases.append(
            {
                "case": label,
                "scores": scores,
                "target_rank": target_rank,
                "threshold": mask_threshold,
                "masked_unit_parameters": vector.values,
                "retained_count": retained_count,
                "requested_count": target_rank,
                "passes_exact_budget": retained_count == target_rank,
            }
        )
    assert [c["retained_count"] for c in cases] == [2, 1, 0, 1, 0]
    assert all(sum(c["masked_unit_parameters"]) == c["retained_count"] for c in cases)

    try:
        threshold(allocator, [Flat([1, 2, 3, 4])], 4)
    except ValueError as error:
        cases.append(
            {
                "case": "invalid-keep-all-expression",
                "target_rank": 4,
                "expected_exception": "direct k=0 probe rejected by FakeTorch; no scheduler call",
                "observed_exception": f"{type(error).__name__}: {error}",
            }
        )

    else:
        raise AssertionError("k=0 should fail in the stub")

    schedule_cases = []
    for step in range(allocator.total_step + 1):
        budget, enabled = schedule(allocator, step)
        k = allocator.total_rank - budget if enabled else None
        schedule_cases.append({"step": step, "budget": budget, "mask_enabled": enabled, "k_if_called": k})
        assert k is None or k > 0
    assert not schedule_cases[2]["mask_enabled"] and schedule_cases[8]["k_if_called"] == 2

    return {
        "license": "CC BY 4.0",
        "upstream_sha256": actual_sha256,
        "extracted_nodes": {
            "threshold_lineno": nodes[0].lineno,
            "mask_lineno": nodes[1].lineno,
            "ranknum_lineno": nodes[2].lineno,
            "schedule_lineno": nodes[3].lineno,
        },
        "cases": cases,
        "schedule_config": {key: getattr(allocator, key) for key in
                            ("total_rank", "initial_warmup", "final_warmup", "total_step",
                             "target_rank", "mask_interval")},
        "schedule_boundary_cases": schedule_cases,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream", required=True, help="external fixed upstream .py file")
    parser.add_argument("--output", help="write JSON evidence to this path")
    args = parser.parse_args()
    result = json.dumps(run(args.upstream), ensure_ascii=False, indent=2) + "\n"
    if args.output:
        pathlib.Path(args.output).write_text(result, encoding="utf-8")
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
