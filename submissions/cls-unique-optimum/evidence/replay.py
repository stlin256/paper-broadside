"""Run the pinned authors' graph loader, R4R generator and CLS on local inputs.
No network access. Save only numeric evidence. See GUIDE.md for usage.
"""
import argparse
import csv
import hashlib
import importlib.util
import itertools
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import types
from collections import defaultdict
from decimal import Decimal
from fractions import Fraction

import networkx as nx
import numpy as np

HERE = Path(__file__).resolve().parent
SPLITS = ('train', 'val_seen', 'val_unseen')
FILES = {
    'cls.py': 'f6cb3a129ddbafd64ccd23d17add44b2786d64ace7721066a66eec27fbbf6796',
    'dtw.py': 'b88230fbc172674e81437142dcadb7f1c688d9024e9b064d521d4ca07bf2c04b',
    'graph_utils.py': '1599f7ecca1e4349e7fe68dabeaad58d89737932646454664d42e35a291b806b',
    'r4r_generate_data.py': '0ee50ec5d91fabb3b5e9775d6893696af8fc84531f050129d43cfa8de69b7c13',
}
INITIAL = 'ac88c838420e13c12dbaac078eb29ebc0759b82c2134868a8531e8caf4294ecd'
GAP = 10 ** 24


def require(ok, label='invariant failed'):
    if not ok:
        raise ValueError(label)


def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024), b''):
            digest.update(block)
    return digest.hexdigest()


def read_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load(upstream, initial):
    for name, digest in FILES.items():
        require(sha(upstream / name) == digest, name)
    require(sha(initial / 'cls.py') == INITIAL, '2019 cls.py')
    current = read_module(upstream / 'cls.py', 'original')
    early = read_module(initial / 'cls.py', 'early')
    graph = read_module(upstream / 'graph_utils.py', 'graph')
    dtw = read_module(upstream / 'dtw.py', 'dtw')
    # Exact equality diagnostic, not a new fidelity metric.
    raw = (upstream / 'cls.py').read_text(encoding='utf-8')
    pos = '    return coverage * score'
    patched = ('    return coverage * score if list(prediction) == list(reference) '
               'else min(coverage * score, np.nextafter(1.0, 0.0))')
    require(raw.count(pos) == 1)
    fixed = types.ModuleType('single_change')
    exec(compile(raw.replace(pos, patched), '<one return expression>', 'exec'), vars(fixed))
    return current.CLS, early.CLS, fixed.CLS, graph.load, dtw.DTW


def table(path, columns, rows):
    with path.open('w', encoding='ascii', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(columns.split())
        for row in rows:
            require(len(row) == len(columns.split()), 'column count')
            require(all(math.isfinite(float(x)) for x in row), 'numeric data only')
            writer.writerow(row)


def run_generator(src, root, file, result):
    # Only this reviewed source directory is added to the subprocess import path.
    cmd = [sys.executable, '-IB', '-c',
           'import sys,runpy; p=sys.argv.pop(1); sys.path.insert(0,p); '
           'runpy.run_path(p+"/r4r_generate_data.py",run_name="__main__")',
           str(src), '--input_file_path', str(file), '--connections_dir', str(root),
           '--output_file_path', str(result), '--distance_threshold', '3.0']
    out = subprocess.run(cmd, capture_output=True, check=True, text=True)
    for line in out.stdout.splitlines():
        if line.strip().startswith(('Total ', 'Average ')):
            print(line)
    return json.loads(result.read_text(encoding='utf-8'))


def toy(src, modules, output):
    original, early, fixed, loader, _ = modules
    check = read_module(HERE / 'check.py', 'cases')
    rows = []
    for index, (_, edges, ref, pred, recorded) in enumerate(check.CASES, 1):
        g = nx.Graph()
        g.add_weighted_edges_from((u, v, w) for (u, v), w in edges.items())
        a, b, c = (float(cls(g)(list(pred), list(ref))) for cls in (original, early, fixed))
        require(abs(a - recorded) < 1e-12 and a == b)
        require((c == 1) == (pred == ref))
        rows.append([index, a, b, c])
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        toy_file = root / 'demo_connectivity.json'
        toy_file.write_text(json.dumps(check.connections()))
        file = root / 'parts.json'
        file.write_text(json.dumps(check.paths()))
        items = run_generator(src, root, file, root / 'generated.json')
        require(len(items) == 1 and ''.join(items[0]['path']) == 'UVWABCDXYZ')
        g = loader(toy_file)
        ref, pred = items[0]['path'], list('UVWACBDXYZ')
        for i, p in enumerate((ref, pred), 9):
            a, b, c = (float(cls(g, weight='weight3d')(p, ref)) for cls in (original, early, fixed))
            require(a == b == 1 and (c == 1) == (ref == p))
            rows.append([i, a, b, c])
    table(output / 'toy.csv', 'case cls_2026 cls_2019 diagnostic', rows)
    print('Controls including generated splice:', len(rows), 'PASS')


def permutations(g, ref):
    """All valid simple reorderings, first and last vertices fixed."""
    n = len(ref)
    links = [[j for j, b in enumerate(ref) if a != b and g.has_edge(a, b)] for a in ref]
    def walk(prefix, visited):
        last = prefix[-1]
        if len(prefix) == n - 1:
            if n - 1 in links[last]:
                yield prefix + (n - 1,)
            return
        for nxt in links[last]:
            if nxt == n - 1 or (visited >> nxt) & 1:
                continue
            yield from walk(prefix + (nxt,), visited | (1 << nxt))
    yield from walk((0,), 1)


def graph_bounds(path, g):
    """Lower integer grid bound for every Euclidean length using decimal inputs."""
    raw = json.loads(path.read_text(), parse_float=Decimal)
    points = {row['image_id']: tuple(Fraction(row['pose'][i]) for i in (3, 7, 11))
              for row in raw if row['included']}
    grid = {}
    for a, b, weights in g.edges(data=True):
        require(weights.get('weight', 1) == 1 and weights['weight3d'] > 0)
        sq = sum((u - v)**2 for u, v in zip(points[a], points[b]))
        value = math.isqrt((sq.numerator * GAP * GAP) // sq.denominator)
        require(abs(value / GAP - weights['weight3d']) < 1e-10)
        grid[a, b] = grid[b, a] = value
    return grid


def analyze(modules, graphdir, data, output):
    original, early, fixed, loader, dtw = modules
    allrows, alt, scene_results = [], [], []
    grouped = defaultdict(list)
    for ds, split, rows in data:
        for index, row in enumerate(rows, 1):
            grouped[row['scan']].append((ds, split, index, row))
    for sid, scan in enumerate(sorted(grouped), 1):
        require(scan.isalnum(), 'scene name')
        path = graphdir / (scan + '_connectivity.json')
        g = loader(path)
        grid = graph_bounds(path, g)
        metric = original(g, weight='weight3d', threshold=3.0)
        first = early(g, weight='weight3d', threshold=3.0)
        guarded = fixed(g, weight='weight3d', threshold=3.0)
        default = original(g)
        unit_guard = fixed(g)
        order = dtw(g, weight='weight3d')
        for a, b, w in g.edges(data='weight3d'):
            require(abs(w - metric.distance[a][b]) < 1e-10, 'edge vs shortest')
        def lengths(p):
            edges = list(zip(p[:-1], p[1:]))
            return float(np.sum([g[u][v]['weight3d'] for u, v in edges])), sum(grid[e] for e in edges)
        scene_results.append([sid, len(g), len(g.edges), len(grouped[scan])])
        seen = {}
        for ds, split, index, row in grouped[scan]:
            r = row['path']
            require(len(r) > 1 and len(set(r)) > 1)
            n, simple = len(r), int(len(set(r)) == len(r))
            lr, base = lengths(r)
            shortest = metric.distance[r[0]][r[-1]]
            a0 = metric(r, r)
            require(a0 == first(r, r) == default(r, r) == guarded(r, r) == unit_guard(r, r) == 1)
            instructions = len(row['instructions'])
            prefix = [ds, split, index]
            family = seen.setdefault((ds, split, tuple(r)), index)
            ntwo = nadj = count = 0
            if simple:
                # Direct, independent enumeration of two-index swaps.
                swaps = set()
                for i, j in itertools.combinations(range(1, n-1), 2):
                    z = list(r)
                    z[i], z[j] = r[j], r[i]
                    if all(g.has_edge(a, b) for a, b in zip(z, z[1:])):
                        swaps.add((i, j))
                self_seen = 0
                for idx in permutations(g, r):
                    changed = [i for i, k in enumerate(idx) if k != i]
                    if not changed:
                        self_seen += 1
                        continue
                    count += 1
                    p = [r[i] for i in idx]
                    a, b, adjacent = 0, 0, 0
                    if len(changed) == 2:
                        a, b = changed
                        swaps.remove((a, b))
                        ntwo += 1
                        adjacent = int(a + 1 == b)
                        nadj += adjacent
                    lp, total = lengths(p)
                    real = float(metric(p, r))
                    prior = float(first(p, r))
                    unit = float(default(p, r))
                    diag = float(guarded(p, r))
                    unit_diag = float(unit_guard(p, r))
                    ndtw = float(order(p, r, 'ndtw'))
                    require(real == prior and unit == 1)
                    require(abs(real - lr / (lr + abs(lr-lp))) < 1e-12)
                    require(abs(lp-lr - (total-base)/GAP) < 1e-10)
                    require(diag < 1 and unit_diag < 1 and 0 < ndtw < 1)
                    require(real == 1 or real == diag)
                    # Distinct integer intervals prove unequal length even before taking floats.
                    separated = int(abs(total-base) >= n-1)
                    alt.append(prefix + [count, len(changed), a, b, adjacent, lp, real, prior,
                                         unit, diag, unit_diag, ndtw, separated, total - base])
                require(not swaps and self_seen == 1, 'DFS and transpositions disagree')
            allrows.append(prefix + [sid, n, instructions, simple, lr, shortest, a0,
                                     ntwo, nadj, count, family])
        if sid % 10 == 0:
            print('processed scenes, reference rows and reorderings', sid, len(allrows), len(alt), flush=True)
    table(output / 'scenes.csv', 'scene nodes edges records', scene_results)
    table(output / 'references.csv',
          'dataset split row scene points instructions simple meters shortest original swaps adjacent reorderings first_row',
          sorted(allrows))
    table(output / 'alternatives.csv',
          'dataset split row alternative moved i j adjacent meters original early default_weight diagnostic default_diagnostic ndtw unequal_certified gap24',
          sorted(alt))
    print('scenes / references / alternatives', len(scene_results), len(allrows), len(alt))


def fingerprint(rows):
    """Compare the generated path sequence with a separately distributed encoding."""
    h = hashlib.sha256()
    for row in rows:
        key = [row[k] for k in ('scan', 'path_id', 'first_path_id', 'second_path_id', 'path')]
        key.append(len(row['instructions']))
        h.update((json.dumps(key, separators=(',', ':')) + chr(10)).encode('ascii'))
    return h.hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ['r4r', 'initial', 'out']:
        p.add_argument(name, type=Path)
    p.add_argument('--graphs', type=Path)
    p.add_argument('--r2r', type=Path)
    args = p.parse_args()
    require(bool(args.graphs) == bool(args.r2r), 'provide both inputs or neither')
    args.out.mkdir(exist_ok=False, parents=True)
    up = args.r4r.resolve()
    print('Python', sys.version.split()[0], 'NumPy', np.__version__, 'NetworkX', nx.__version__)
    modules = load(up, args.initial.resolve())
    toy(up, modules, args.out)
    if not args.graphs:
        return
    graphs = args.graphs.resolve()
    data, inputs = [], {}
    with tempfile.TemporaryDirectory() as tmp:
        for split, name in enumerate(SPLITS, 1):
            f = (args.r2r / ('R2R_' + name + '.json')).resolve()
            items = json.loads(f.read_text(encoding='utf-8'))
            inputs['R2R/' + f.name] = sha(f)
            for scan in sorted({x['scan'] for x in items}):
                require(scan.isalnum())
                path = graphs / (scan + '_connectivity.json')
                inputs['connectivity/' + path.name] = sha(path)
            data.append((2, split, items))
            out = Path(tmp) / ('R4R_' + name + '.json')
            made = run_generator(up, graphs, f, out)
            print(name, 'R2R, R4R rows', len(items), len(made), flush=True)
            inputs['generated/' + out.name] = sha(out)
            inputs['routes/' + out.stem] = fingerprint(made)
            data.append((4, split, made))
        analyze(modules, graphs, data, args.out)
    (args.out / 'data.sha256').write_text(''.join(v+'  '+k+'\n' for k,v in sorted(inputs.items())))


if __name__ == '__main__':
    main()
