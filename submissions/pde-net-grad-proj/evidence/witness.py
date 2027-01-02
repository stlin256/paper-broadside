#!/usr/bin/env python3
"""AST-only witness for PDE-Net's MomentBank projection path.

The script intentionally loads only selected definitions from the supplied fixed
upstream file. It does not import NumPy, PyTorch, or any third-party package.
"""
import argparse
import ast
import copy
import hashlib
import json
from pathlib import Path
from types import MethodType, SimpleNamespace

EXPECTED_SHA256 = "baea2479216bb489313f6843e2f5a01dd6d6259eb138662c95d4c532415f4136"


def load_selected(path):
    raw = Path(path).read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != EXPECTED_SHA256:
        raise SystemExit(f"SHA-256 mismatch: {digest}")
    tree = ast.parse(raw.decode("utf-8"), filename=str(path))
    wanted_functions = {"_inv_equal_order_m", "_less_order_m", "_torch_setter_by_index"}
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in wanted_functions]
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == "MomentBank":
            wanted_methods = {"_proj_", "x_proj", "grad_proj", "flat_order_bank"}
            nodes.extend(n for n in node.body if isinstance(n, ast.FunctionDef) and n.name in wanted_methods)
    names = {n.name for n in nodes}
    required = wanted_functions | {"_proj_", "x_proj", "grad_proj", "flat_order_bank"}
    if names != required:
        raise SystemExit(f"missing AST definitions: {sorted(required - names)}")
    namespace = {"isinstance": isinstance, "int": int, "range": range, "sum": sum}
    for node in nodes:
        exec(compile(ast.Module(body=[node], type_ignores=[]), str(path), "exec"), namespace)
    return digest, namespace


def matrix(rows=5, cols=5, value=1):
    return [[value for _ in range(cols)] for _ in range(rows)]


def make_bank(ns, constraint):
    bank = SimpleNamespace()
    bank._order_bank = ns["_less_order_m"](2, 3)
    bank.constraint = constraint
    values = [matrix() for _ in list(flatten(bank._order_bank))]
    bank.moment = SimpleNamespace(
        data=copy.deepcopy(values),
        grad=SimpleNamespace(data=copy.deepcopy(values)),
    )
    bank._proj_ = MethodType(ns["_proj_"], bank)
    bank.flat_order_bank = MethodType(ns["flat_order_bank"], bank)
    bank.x_proj = MethodType(ns["x_proj"], bank)
    bank.grad_proj = MethodType(ns["grad_proj"], bank)
    return bank


def flatten(order_bank):
    for group in order_bank:
        for order in group:
            yield order


def ref_grad_proj(bank, ns):
    """Reference projection implied by x_proj and the paper's moment constraints."""
    if bank.constraint == "free":
        return None
    acc = bank.constraint if isinstance(bank.constraint, int) else 1
    for i, order in enumerate(flatten(bank._order_bank)):
        bank._proj_(bank.moment.grad.data[i], sum(order) + acc, 0)
    return None


def nonzero_lower_entries(data, order, acc=1):
    limit = sum(order) + acc
    total = 0
    for i in range(limit):
        for j in range(limit - i):
            if data[i][j] != 0:
                total += 1
    return total


def nonzero_lower_excluding_target(data, order, acc=1):
    limit = sum(order) + acc
    total = 0
    for i in range(limit):
        for j in range(limit - i):
            if [i, j] != order and data[i][j] != 0:
                total += 1
    return total


def run(path):
    digest, ns = load_selected(path)
    results = {"upstream_sha256": digest, "python": "stdlib-ast"}

    normal = make_bank(ns, "moment")
    try:
        normal.grad_proj()
        results["moment_constraint"] = {"status": "returned"}
    except Exception as exc:
        results["moment_constraint"] = {
            "status": "raised",
            "exception": type(exc).__name__,
            "message": str(exc),
        }

    # Trace the first subscript access independently from the call to sum.
    reads, summed, projections = [], [], []
    class TracedData(list):
        def __getitem__(self, index):
            reads.append(index)
            return super().__getitem__(index)

    def traced_sum(arg):
        summed.append(arg)
        return sum(arg)

    def trace(missing=False, empty=False):
        bank = make_bank(ns, "moment")
        if empty:
            bank._order_bank = []
        if missing:
            bank.moment.grad = None
        else:
            bank.moment.grad.data = TracedData(bank.moment.grad.data)
        bank._proj_ = lambda *args: projections.append(True)
        reads.clear()
        summed.clear()
        projections.clear()
        ns["sum"] = traced_sum
        status = "returned"
        try:
            bank.grad_proj()
        except (AttributeError, TypeError) as error:
            status = type(error).__name__
        finally:
            ns["sum"] = sum
        return dict(status=status, gradient_reads=list(reads), sum_arguments=list(summed),
                    projection_calls=len(projections))

    paths = {"available": trace(), "grad_is_none": trace(missing=True),
             "empty_orders": trace(empty=True, missing=True)}
    assert paths["available"] == dict(status="TypeError", gradient_reads=[0],
                                      sum_arguments=[0], projection_calls=0)
    for key, status in (("grad_is_none", "AttributeError"), ("empty_orders", "returned")):
        assert paths[key] == dict(status=status, gradient_reads=[], sum_arguments=[], projection_calls=0)
    results["argument_evaluation"] = paths
    free = make_bank(ns, "free")
    before = copy.deepcopy(free.moment.grad.data)
    free_return = free.grad_proj()
    results["free_constraint"] = {
        "return": free_return,
        "unchanged": free.moment.grad.data == before,
    }

    integer = make_bank(ns, 2)
    try:
        integer.grad_proj()
        results["integer_constraint"] = {"status": "returned"}
    except Exception as exc:
        results["integer_constraint"] = {
            "status": "raised",
            "exception": type(exc).__name__,
            "message": str(exc),
        }

    # Normal x-projection is a control. It must zero lower moments and survive.
    control = make_bank(ns, "moment")
    control.x_proj()
    orders = list(flatten(control._order_bank))
    order_counts = {}
    for i, order in enumerate(orders):
        order_counts[str(order)] = {
            "remaining_lower_moment_entries_excluding_target": nonzero_lower_excluding_target(
                control.moment.data[i], order
            )
        }
    results["x_proj_control"] = {
        "status": "returned",
        "orders": order_counts,
    }

    # Compare the upstream grad_proj call with the intended reference on a fresh bank.
    upstream = make_bank(ns, "moment")
    intended = make_bank(ns, "moment")
    try:
        upstream.grad_proj()
        upstream_status = "returned"
    except Exception as exc:
        upstream_status = type(exc).__name__
    try:
        ref_grad_proj(intended, ns)
        reference_status = "returned"
    except Exception as exc:
        reference_status = type(exc).__name__
    results["comparison"] = {
        "upstream_status": upstream_status,
        "reference_status": reference_status,
        "reference_has_zeroed_lower_moments": all(
            nonzero_lower_entries(intended.moment.grad.data[i], order) == 0
            for i, order in enumerate(flatten(intended._order_bank))
        ),
    }
    assert results["moment_constraint"]["exception"] == results["integer_constraint"]["exception"] == "TypeError"
    assert results["free_constraint"]["unchanged"] and reference_status == "returned"
    assert results["comparison"]["reference_has_zeroed_lower_moments"]
    assert all(not any(row.values()) for row in order_counts.values())
    return results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream", required=True, help="path to fixed upstream FD.py")
    parser.add_argument("--output", default=None, help="optional JSON output path")
    args = parser.parse_args()
    result = run(args.upstream)
    payload = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        Path(args.output).write_text(payload, encoding="utf-8")
    print(payload, end="")


if __name__ == "__main__":
    main()
