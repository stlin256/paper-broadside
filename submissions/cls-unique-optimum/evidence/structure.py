"""Synthetic R4R splice with equal weights and two geometric perturbations.
Use pinned original code first and compare with a single changed expression.
"""
import argparse
import importlib.util
import json
from pathlib import Path
import random
import tempfile

HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['r4r', 'initial', 'out']:
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location('runner', HERE / 'replay.py')
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    cases = runner.read_module(HERE / 'check.py', 'synthetic')
    src = args.r4r.resolve()
    modules = runner.load(src, args.initial.resolve())
    original, early, fixed, loader, dtw = modules
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        path = root / 'demo_connectivity.json'
        inp = root / 'parts.json'
        out = root / 'splice.json'
        for k in range(3):
            con = cases.connections()
            rng = random.Random(2)
            for i, row in enumerate(con):
                row['pose'][7] += [0., 1e-8*i, rng.random()][k]
            path.write_text(json.dumps(con))
            g = loader(path)
            parts = cases.paths()
            def length(p):
                return float(sum(g[u][v]['weight3d'] for u,v in zip(p, p[1:])))
            cur = original(g, weight='weight3d')
            for part in parts:
                seq = part['path']
                part['distance'] = length(seq)
                runner.require(abs(cur.distance[seq[0]][seq[-1]] - length(seq)) < 1e-11)
            inp.write_text(json.dumps(parts))
            joined = runner.run_generator(src, root, inp, out)
            runner.require(len(joined) == 1)
            ref, pred = joined[0]['path'], list('UVWACBDXYZ')
            runner.require(ref == list('UVWABCDXYZ'))
            bounds = runner.graph_bounds(path, g)
            def grid(p):
                return sum(bounds[u,v] for u,v in zip(p,p[1:]))
            diff = grid(pred)-grid(ref)
            raw = cur(pred,ref)
            prior = early(g, weight='weight3d')(pred,ref)
            unit = original(g)(pred,ref)
            diag = fixed(g, weight='weight3d')(pred,ref)
            order = dtw(g, weight='weight3d')(pred,ref,'ndtw')
            runner.require(cur(ref,ref) == unit == 1 and raw == prior)
            runner.require((raw == 1) == (k == 0) and (diag < 1))
            runner.require((k == 0) == (abs(diff) < len(ref)-1))
            runner.require(abs(raw - length(ref)/(length(ref) + abs(length(ref)-length(pred)))) < 1e-12)
            rows.append([k+1, len(joined), length(ref), length(pred), cur.distance[ref[0]][ref[-1]],
                         raw, prior, unit, diag, order, diff])
            print('Condition', k+1, 'metric / default / diagnostic / nDTW', raw, unit, diag, order)
    if args.out.exists():
        raise FileExistsError(args.out.name)
    runner.table(args.out, 'run outputs reference actual shortest original early default_weight diagnostic ndtw gap24', rows)


if __name__ == '__main__':
    main()
