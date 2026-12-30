"""Audit the published NLGraph Hamilton scorer on a local, fixed checkout.

Run with Python 3.12 and networkx 3.4.2. No network or model calls.
Original audit code under MITNC-1.0. Third-party files stay with their owners.
"""
import argparse
import ast
import csv
import hashlib
import json
from pathlib import Path
import re
import sys
from collections import Counter
from itertools import pairwise

import networkx as nx


REV = "a369f32341c16aaad9d84e7ab835aa3376df1cc3"
HASHES = {
    "evaluation/hamilton.py": "50bf470e3c3c5aeb175cfc9cdc199a64ae2ada6a602b689bcecec55b89a822c6",
    "NLGraph/hamilton/main.json": "a7dda0c71fda44066850da2f29e83153bbf14e9cfde1679d5e46a4451ffb5098",
}


def verified(root, relative_path):
    data = (root / relative_path).read_bytes()
    if hashlib.sha256(data).hexdigest() != HASHES[relative_path]:
        raise ValueError(f"Unexpected {relative_path}. Check revision {REV} and LF line endings.")
    return data.decode("utf-8")


def load_scorer(root, extend=False):
    path = "evaluation/hamilton.py"
    source = verified(root, path)
    if extend:
        # Local counterfactual only. Keep the official scorer intact.
        old = "range(i+1, len(solution)-1)"
        assert source.count(old) == 1
        source = source.replace(old, "range(i+1, len(solution))")
    tree = ast.parse(source)
    names = ["check", "process_ans", "evaluate"]
    tree.body = [node for node in tree.body
                 if isinstance(node, ast.FunctionDef) and node.name in names]
    if [node.name for node in tree.body] != names:
        raise ValueError("Expected three scoring functions")
    scope = {}
    exec(compile(tree, path, "exec"), scope)
    return scope["evaluate"]


def load_graph(folder, level, offset, question):
    """Construct G from the standard graph, then cross-check the JSON question."""
    path = folder / level / "standard" / f"graph{offset}.txt"
    lines = path.read_text(encoding="utf-8").splitlines()
    n, m = map(int, lines[0].split())
    edges = [tuple(map(int, line.split())) for line in lines[1:]]
    labels = range(n)
    graph = nx.Graph()
    graph.add_nodes_from(labels)
    graph.add_edges_from(edges)
    text_n = 1 + int(re.search(r"numbered from 0 to (\d+)", question).group(1))
    text_edges = [tuple(map(int, pair)) for pair in re.findall(r"\((\d+),(\d+)\)", question)]
    assert len(edges) == m == len(text_edges) == graph.number_of_edges()
    assert n == text_n and set(graph) == set(labels)
    assert all(graph.has_edge(u, v) for u, v in text_edges)
    assert len({frozenset(e) for e in text_edges}) == m
    return graph


def valid(graph, nodes):
    """Independent task definition: every node exactly once, all steps adjacent."""
    return (len(nodes) == len(graph) and set(nodes) == set(graph)
            and all(graph.has_edge(a, b) for a, b in pairwise(nodes)))


def trials(graph, answer, evaluate, extended):
    prefix = "Yes. The path can be: "
    path = list(map(int, answer.removeprefix(prefix).split(",")))

    def render(nodes):
        return prefix + ",".join(map(str, nodes))

    def paired(nodes, scorer=evaluate):
        # Same words, separators and full stop in both orientations.
        return tuple(scorer((render(xs) + ".").lower(), graph)
                     for xs in (nodes, nodes[::-1]))

    assert render(path) == answer and valid(graph, path) and len(path) >= 3
    result = Counter(graphs=1, raw_pass=evaluate(answer.lower(), graph))
    result["valid_fwd"], result["valid_rev"] = paired(path)
    result["extended_valid"] = sum(paired(path, extended))
    result["extended_invalid"] = 0
    backstep = path[:-1] + [path[-3]]
    assert not valid(graph, backstep) and not valid(graph, backstep[::-1])
    assert all(graph.has_edge(u, v) for u, v in pairwise(backstep))
    result["backstep_fwd"], result["backstep_rev"] = paired(backstep)

    # Exhaust all other final nodes for this ONE reference prefix.
    for end in path[:-1]:
        modified = path[:-1] + [end]
        assert not valid(graph, modified) and not valid(graph, modified[::-1])
        kind = "adj" if graph.has_edge(path[-2], end) else "gap"
        forward, reverse = paired(modified)
        result["extended_invalid"] += sum(paired(modified, extended))
        assert forward in (0, 1) and reverse in (0, 1)
        result[kind + "_n"] += 1
        result[kind + "_fwd"] += forward
        result[kind + "_rev"] += reverse
        result[kind + "_flips"] += int(forward != reverse)
    return result


def main():
    if not __debug__:
        raise RuntimeError("Run without -O to retain all checks.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Path to NLGraph at " + REV)
    parser.add_argument("--rows", action="store_true", help="Print per-graph counts")
    args = parser.parse_args()
    records = json.loads(verified(args.root, "NLGraph/hamilton/main.json"))
    evaluate = load_scorer(args.root)
    extended = load_scorer(args.root, extend=True)
    folder = args.root / "NLGraph" / "hamilton" / "graph"
    rows = {}
    totals = {"easy": Counter(), "hard": Counter(), "all": Counter()}
    for key, record in records.items():
        level = record["difficulty"]
        offset = totals[level]["graphs"]
        graph = load_graph(folder, level, offset, record["question"])
        row = trials(graph, record["answer"], evaluate, extended)
        totals[level].update(row)
        totals["all"].update(row)
        rows[(level, key, offset)] = row
    assert [r["graphs"] for r in totals.values()] == [150, 200, 350]
    fields = list(totals["all"])
    out = csv.writer(sys.stdout, lineterminator="\n")
    if args.rows:
        out.writerow(["level", "main_key", "graph_index"] + fields)
        for key, row in rows.items():
            out.writerow([*key, *(row[k] for k in fields)])
    else:
        out.writerow(["level"] + fields)
        for level, row in totals.items():
            out.writerow([level, *(row[k] for k in fields)])


if __name__ == "__main__":
    main()
