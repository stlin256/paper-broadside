"""Offline CLS checks for Jain et al., ACL 2019, Eqs. (1)-(4).

No arguments: formula values and previously measured scores.
census: enumerate connected graphs with two through five labeled vertices.
connections / paths: print synthetic inputs for an optional R4R check.
"""

import csv
import json
import math
import sys
from itertools import combinations, permutations


BASE = dict(AB=5, BC=2, CD=5, AC=5, BD=5)
SPLIT = dict(AB=5, BC=2, CD=5, AX=2, XC=3, BY=3, YD=2)

# Last field is the recorded result of the public scorer, not a live call.
CASES = [
    ("same", BASE, "ABCD", "ABCD", 1.0),
    ("swap", BASE, "ABCD", "ACBD", 1.0),
    ("skip", BASE, "ABCD", "ABD", 0.8355284167181938),
    ("stop", BASE, "ABCD", "AB", 0.4883991861635187),
    ("return", BASE, "ABCD", "ABCBCD", 0.75),
    ("longer", dict(BASE, AC=6), "ABCD", "ACBD", 0.9230769230769231),
    ("split", SPLIT, "ABCD", "AXCBYD", 1.0),
    ("equal_cost", dict(AC=6, AB=3, BC=3), "AC", "ABC", 1.0),
]


def distances(edges):
    vertices = set("".join(edges))
    d = {a: {b: (0 if a == b else math.inf) for b in vertices} for a in vertices}
    for (a, b), w in edges.items():
        d[a][b] = d[b][a] = w
    for mid in vertices:
        for a in vertices:
            for b in vertices:
                d[a][b] = min(d[a][b], d[a][mid] + d[mid][b])
    return d


def measure(edges, ref, pred, threshold=3):
    d = distances(edges)

    def length(path):
        total = 0
        for a, b in zip(path, path[1:]):
            w = edges.get(a + b, edges.get(b + a))
            if w is None or w <= 0 or d[a][b] != w:
                raise ValueError("Expected a positive edge realizing its distance")
            total += w
        return total

    lr, lp = length(ref), length(pred)
    near = [min(d[a][b] for b in pred) for a in ref]
    pc = sum(math.exp(-x / threshold) for x in near) / len(ref)
    expected = pc * lr
    ls = expected / (expected + abs(expected - lp))
    return lr, lp, pc, ls, pc * ls


def cases():
    out = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
    out.writerow("case ref pred ref_length pred_length PC LS formula recorded".split())
    for name, graph, ref, pred, observed in CASES:
        lr, lp, pc, ls, result = measure(graph, ref, pred)
        if abs(result - observed) > 1e-12:
            raise ValueError(name)
        out.writerow((name, ref, pred, lr, lp,
                      *(f"{x:.9f}" for x in (pc, ls, result, observed))))


def simple_paths(adj, prefix, target):
    if prefix[-1] == target:
        yield prefix
        return
    for node in sorted(adj[prefix[-1]]):
        if node not in prefix:
            yield from simple_paths(adj, prefix + node, target)


def graphs(nodes):
    edges = list(combinations(nodes, 2))
    for mask in range(1 << len(edges)):
        adj = {v: set() for v in nodes}
        for i, (u, v) in enumerate(edges):
            if mask & (1 << i):
                adj[u].add(v)
                adj[v].add(u)
        seen = set()
        todo = [nodes[0]]
        while todo:
            v = todo.pop()
            if v not in seen:
                seen.add(v)
                todo.extend(adj[v] - seen)
        if len(seen) == len(nodes):
            yield adj


def census():
    # With unit edge lengths, full coverage and equal lengths reduce
    # to equality of vertex sets when both paths are simple.
    print("nodes connected ordered_pairs shortest_refs distinct_perfect hit_graphs")
    for n in range(2, 6):
        nodes = "ABCDE"[:n]
        count = total = shortest = ties = hits = 0
        for adj in graphs(nodes):
            count += 1
            routes = list(simple_paths(adj, nodes[0], nodes[-1]))
            fewest = min(len(p) for p in routes)
            hit = False
            for r, p in permutations(routes, 2):
                total += 1
                shortest += int(len(r) == fewest)
                if set(r) == set(p):
                    if len(r) == fewest:
                        raise ValueError("Unexpected shortest-path tie")
                    ties += 1
                    hit = True
            hits += int(hit)
        print(n, count, total, shortest, ties, hits)


def connections():
    x = math.sqrt(24)
    xy = dict(A=(-x, 0), B=(0, 1), C=(0, -1), D=(x, 0))
    for i, (left, right) in enumerate(zip("WVU", "XYZ"), 1):
        xy[left] = (-x - 2 * i, 0)
        xy[right] = (x + 2 * i, 0)
    edges = set(BASE) | {"UV", "VW", "WA", "DX", "XY", "YZ"}
    result = []
    for u, (a, b) in xy.items():
        pose = [float(i % 5 == 0) for i in range(16)]
        pose[3], pose[7] = a, b
        linked = [u + v in edges or v + u in edges for v in xy]
        result.append(dict(image_id=u, pose=pose, included=True, unobstructed=linked))
    return result


def paths():
    return [dict(path_id=i, path=list(route), scan="demo", heading=0.0,
                 distance=11.0, instructions=["leg" + str(i)])
            for i, route in enumerate(("UVWAB", "CDXYZ"))]


if __name__ == "__main__":
    if not sys.argv[1:]:
        cases()
    elif sys.argv[1:] == ["census"]:
        census()
    elif sys.argv[1:] == ["connections"]:
        print(json.dumps(connections()))
    elif sys.argv[1:] == ["paths"]:
        print(json.dumps(paths()))
    else:
        sys.exit("Usage: python3 check.py [census|connections|paths]")
