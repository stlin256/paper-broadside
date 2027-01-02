#!/usr/bin/env python3
"""Stdlib-only AST witness for the pinned ToolSandbox evaluator."""
from __future__ import annotations

import ast
import copy
import hashlib
import heapq
import json
import urllib.request
from collections import OrderedDict
from types import SimpleNamespace

SOURCE_URL = "https://raw.githubusercontent.com/apple-aiml-research/ToolSandbox/c8571d7854316d2e1c5f288e59fe1e34e53f6dd1/tool_sandbox/common/evaluation.py"
EXPECTED_SHA256 = "0425cff032bd1ca2ebe8cc1c875cdf2ea86463af24b2940734007d938e516ab3"
EXPECTED_METHOD_LINES = (1056, 1163)


class Graph:
    def __init__(self, nodes, edges):
        self.nodes = set(nodes)
        self.edges = list(edges)

    def number_of_nodes(self):
        return len(self.nodes)

    def in_degree(self):
        return [
            (node, sum(1 for source, target in self.edges if target == node and source in self.nodes))
            for node in sorted(self.nodes)
        ]

    def copy(self):
        return Graph(self.nodes, self.edges)

    def remove_node(self, node):
        self.nodes.remove(node)


class NetworkXStub:
    @staticmethod
    def number_of_nodes(graph):
        return graph.number_of_nodes()


class UnitSimilarity:
    def calculate_similarity(self, current_snapshot_index, milestone_snapshot_mapping):
        return 1.0


def load_pinned_dfs(source_text, mode="original"):
    tree = ast.parse(source_text)
    matcher = next(
        node for node in ast.walk(tree)
        if isinstance(node, ast.ClassDef) and node.name == "MilestoneMatcher"
    )
    method = next(
        node for node in matcher.body
        if isinstance(node, ast.FunctionDef) and node.name == "_dfs"
    )
    assert (method.lineno, method.end_lineno) == EXPECTED_METHOD_LINES
    range_calls = [
        node for node in ast.walk(method)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "range"
    ]
    call, = [node for node in range_calls if node.lineno == 1106]
    if mode != "original":
        # Counterfactual controls only. Keep the first allowed snapshot in strict mode.
        lower = call.args[0]
        increment = ast.BinOp(left=lower, op=ast.Add(), right=ast.Constant(1))
        call.args[0] = increment if mode == "always_increment" else ast.IfExp(
            test=ast.Name(id="assigned_mapping", ctx=ast.Load()), body=increment, orelse=lower
        )
    extracted_class = ast.ClassDef(
        name="ExtractedMatcher",
        type_params=[],
        bases=[],
        keywords=[],
        decorator_list=[],
        body=[copy.deepcopy(method)],
    )
    module = ast.fix_missing_locations(ast.Module(body=[extracted_class], type_ignores=[]))
    namespace = {
        "heapq": heapq,
        "deepcopy": copy.deepcopy,
        "networkx": NetworkXStub,
        "OrderedDict": OrderedDict,
        "Tuple": tuple,
        "List": list,
        "CachedSimilarityCalculator": object,
    }
    exec(compile(module, "pinned-evaluation.py", "exec"), namespace)
    return namespace["ExtractedMatcher"]()


def main():
    source = urllib.request.urlopen(SOURCE_URL, timeout=30).read()
    source_sha256 = hashlib.sha256(source).hexdigest()
    assert source_sha256 == EXPECTED_SHA256
    matcher = load_pinned_dfs(source.decode("utf-8"))

    # Two milestones have a hard temporal edge 0 -> 1, but only one snapshot exists.
    graph = Graph(nodes=[0, 1], edges=[(0, 1)])
    calculators = [UnitSimilarity(), UnitSimilarity()]
    mapping, score_sum = matcher._dfs(
        assigned_mapping=OrderedDict(),
        similarity_calculators=calculators,
        assigned_similarity_sum=0.0,
        remaining_graph=graph,
        current_best_similarity_sum=0.0,
        min_snapshot_index=0,
        max_snapshot_index=0,
    )
    mapping_json = {str(key): [value[0], value[1]] for key, value in mapping.items()}
    snapshot_indices = [value[0] for value in mapping.values()]
    result = {
        "source_url": SOURCE_URL,
        "source_sha256": source_sha256,
        "method_lines": list(EXPECTED_METHOD_LINES),
        "critical_range_call_line": 1106,
        "input": {
            "milestone_nodes": [0, 1],
            "temporal_edges": [[0, 1]],
            "available_snapshot_indices": [0],
            "similarity_for_each_candidate": 1.0,
        },
        "observed_mapping": mapping_json,
        "observed_score_sum": score_sum,
        "unique_snapshot_indices": sorted(set(snapshot_indices)),
        "strict_one_to_one_satisfied": len(snapshot_indices) == len(set(snapshot_indices)),
        "expected_under_one_to_one": "no complete mapping exists with one snapshot for two milestones",
    }
    assert mapping_json == {"0": [0, 1.0], "1": [0, 1.0]}
    assert score_sum == 2.0
    assert result["strict_one_to_one_satisfied"] is False
    controls = {}
    for mode in ("original", "strict", "always_increment"):
        variant = load_pinned_dfs(source.decode("utf-8"), mode)
        controls[mode] = []
        for count, low, high in [(1, 5, 5), (2, 0, 0), (2, 5, 6)]:
            chosen, _ = variant._dfs(
                OrderedDict(), calculators, 0.0,
                Graph(range(count), [(0, 1)] if count == 2 else []),
                0.0, low, high,
            )
            controls[mode].append({
                "nodes": count, "available": list(range(low, high + 1)),
                "assigned_indices": [item[0] for item in chosen.values()],
                "complete": len(chosen) == count,
            })
    assert [r["assigned_indices"] for r in controls["strict"]] == [[5], [], [5, 6]]
    assert [r["complete"] for r in controls["always_increment"]] == [False] * 3
    assert controls["original"][0]["assigned_indices"] == [5]
    assert controls["original"][1]["assigned_indices"] == [0, 0]
    result["lower_bound_controls"] = controls
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
