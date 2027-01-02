"""Run the published CLS classes on all ordered simple-route pairs on 2..5 vertices.
No external files are written besides the requested CSV. Only numeric indices.
"""
import argparse
import csv
import doctest
import hashlib
import importlib.util
from itertools import combinations, permutations
from pathlib import Path

import networkx as nx


def module(file, digest):
    if hashlib.sha256(file.read_bytes()).hexdigest() != digest:
        raise ValueError('wrong cls.py')
    spec = importlib.util.spec_from_file_location('upstream', file)
    cls = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cls)
    if doctest.testmod(cls).failed:
        raise ValueError('upstream doctest')
    return cls.CLS


def rows(n, classes):
    edges = list(combinations(range(n), 2))
    total = pairs = shortest = ties = hits = 0
    for mask in range(1 << len(edges)):
        g = nx.Graph()
        g.add_nodes_from(range(n))
        g.add_edges_from(e for i,e in enumerate(edges) if (mask >> i) & 1)
        if not nx.is_connected(g):
            continue
        total += 1
        all_paths = sorted(nx.all_simple_paths(g, 0, n-1))
        best = min(map(len, all_paths))
        scorers = [scorer(g) for scorer in classes]
        matched = False
        for (i, r), (j, p) in permutations(enumerate(all_paths, 1), 2):
            pairs += 1
            shortest += int(len(r) == best)
            score, early = (float(f(p, r)) for f in scorers)
            perfect = int(score == 1.0)
            if early != score or perfect != int(set(r) == set(p)):
                raise ValueError('score disagreement')
            if perfect and len(r) == best:
                raise ValueError('shortest permutation')
            ties += perfect
            matched |= bool(perfect)
            yield n, mask, i, j, len(r)-1, len(p)-1, best-1, score, early, perfect
        hits += matched
    print(n, total, pairs, shortest, ties, hits)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('current', 'initial', 'out'):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    classes = (module(args.current/'cls.py', 'f6cb3a129ddbafd64ccd23d17add44b2786d64ace7721066a66eec27fbbf6796'),
               module(args.initial/'cls.py', 'ac88c838420e13c12dbaac078eb29ebc0759b82c2134868a8531e8caf4294ecd'))
    print('n, connected graphs, ordered pairs, shortest references, perfect, affected graphs')
    with args.out.open('x', newline='', encoding='ascii') as file:
        writer = csv.writer(file, lineterminator='\n')
        writer.writerow('n mask ref pred rsteps psteps shortest original early perfect'.split())
        for n in range(2, 6):
            writer.writerows(rows(n, classes))


if __name__ == '__main__':
    main()
