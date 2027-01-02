"""Rescore local trajectories with the pinned HAMT code. Never fetch data."""
import argparse
import csv
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys
import tempfile
import types

import networkx as nx
import numpy as np

HERE = Path(__file__).resolve().parent
ENV = '15c5c9106d3f83042698fd1418827e488114dce219744b24584226b7ba798e29'
UTIL = 'cb88a799287da7c6514e2a100f50f8dc56c6331bddb98a8ee84016378ceff97b'
DATA = 'd71af8d1522b1784be9e6d2131a38368516c20d6b382c56ed6f7b08d9131907e'
EPS = 1e-8
LANG = {'en-IN': 1, 'en-US': 2, 'hi-IN': 3, 'te-IN': 4}
HEADER = ('split id group language ref_steps steps same ref_gaps pred_gaps '
          'D R P ne success original shortest ndtw sdtw')


def require(ok, label='invariant failed'):
    if not ok:
        raise ValueError(label)


def sha(file):
    with file.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def load_code(src, sim):
    for name, digest in [('env', ENV), ('data_utils', DATA), ('eval_utils', UTIL)]:
        require(sha(src / 'r2r' / (name + '.py')) == digest, 'wrong source ' + name)
    sys.path.insert(0, str(src))
    if sim:
        sys.path.insert(0, str(sim.resolve()))
    else:
        # Not reached while scoring, no simulator initialization here.
        sys.modules['MatterSim'] = types.ModuleType('MatterSim')
    from r2r import env, data_utils, eval_utils
    for module in (env, data_utils, eval_utils):
        require(Path(module.__file__).resolve().parent == src / 'r2r')
    f = src / 'r2r' / 'env.py'
    lines = f.read_text().splitlines(keepends=True)
    require(lines[345].lstrip().startswith('gt_lengths = np.sum('))
    lines[345] = '        gt_lengths = shortest_distances[gt_path[0]][gt_path[-1]]\n'
    edited = types.ModuleType('one_change')
    exec(compile(''.join(lines), '<only env.py:346>', 'exec'), vars(edited))
    require(env.ERROR_MARGIN == edited.ERROR_MARGIN == 3)
    return env.R2RBatch, edited.R2RBatch, data_utils


def save(path, fields, rows):
    with path.open('w', newline='', encoding='ascii') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(fields.split())
        for row in rows:
            require(len(fields.split()) == len(row))
            require(all(math.isfinite(float(a)) for a in row))
            w.writerow(row)


def prepare(cls, root, items):
    b = cls.__new__(cls)
    b.connectivity_dir = str(root)
    b.scans = {r['scan'] for r in items}
    require(all(s.isalnum() for s in b.scans))
    b.gt_trajs = b._get_gt_trajs(items)
    require(len(b.gt_trajs) == len(items))
    b._load_nav_graphs()
    return b


def pair(batch, change, preds):
    before, x = batch.eval_metrics(preds)
    alt = change.__new__(change)
    alt.gt_trajs = batch.gt_trajs
    alt.shortest_distances = batch.shortest_distances
    after, y = alt.eval_metrics(preds)
    require(x.keys() == y.keys() and [p['instr_id'] for p in preds] == x['instr_id'])
    for k in x:
        if k != 'spl':
            require(x[k] == y[k], 'other metric changed: ' + k)
    for k in before:
        if k != 'spl':
            require(before[k] == after[k], 'summary changed: ' + k)
    changed = sum(u-v > EPS for u, v in zip(x['spl'], y['spl']))
    print('N / changed / SR / original / shortest / delta(pp) / nDTW / SDTW',
          len(preds), changed,
          *(round(float(z), 10) for z in (before['sr'], before['spl'], after['spl'],
                                         before['spl'] - after['spl'], before['nDTW'], before['SDTW'])))
    return x, y


def as_pred(k, seq):
    return dict(instr_id=k, trajectory=[[v, 0, 0] for v in seq])


def toy(code, check, out):
    original, change, loader = code
    rows = []
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        ann = folder / 'rxr_val_seen_guide_enc_xlmr.jsonl'
        with ann.open('w') as f:
            for i, (r, _, _) in enumerate(check.TRIALS):
                print(json.dumps(dict(path_id=i, instruction_id=i, scan='demo',
                                      path=list(r), instr_encoding=[0])), file=f)
        items = loader.construct_instrs(str(folder), 'rxr', ['val_seen'], max_instr_len=250)
        preds = [as_pred(row['instr_id'], t[1]) for row, t in zip(items, check.TRIALS)]
        for run, scale in enumerate((1.0, 0.75, 0.6), 1):
            graph = []
            for u, a, b in [('A', 0., 0.), ('B', 3., math.sqrt(7)), ('C', 6., 0.)]:
                pose = [float(i % 5 == 0) for i in range(16)]
                pose[3], pose[7] = a * scale, b * scale
                graph.append(dict(image_id=u, pose=pose, included=True,
                                  unobstructed=[u != v for v in 'ABC']))
            (folder / 'demo_connectivity.json').write_text(json.dumps(graph))
            batch = prepare(original, folder, items)
            x, y = pair(batch, change, preds)
            for j, (ref, pred, base) in enumerate(check.TRIALS):
                expect = 1 if pred == 'AB' and scale < .75 else base
                require(abs(x['spl'][j] - expect) < 1e-12)
                rows.append([run, j+1, 6*scale, check.length(ref)*scale,
                             x['trajectory_lengths'][j], x['nav_error'][j], x['success'][j],
                             x['spl'][j], y['spl'][j]])
    save(out / 'toy.csv', 'run case D R P ne success original shortest', rows)


def limits(code, check, out):
    original, change, _ = code
    from r2r.env import R2RBackBatch
    controls = [
        # kind, scale, guide, travel, midstop, goal on outward leg
        (1, 1., 'ABA', 'A', None, None),
        (1, 1., 'ABA', 'ABA', None, None),
        (1, .001, 'ABC', 'AC', None, None),
        (1, .001, 'ABC', 'ABC', None, None),
        (2, 1., 'ABA', 'A', None, 'B'),
        (2, 1., 'ABA', 'ABA', 'A', 'B'),
        (2, 1., 'ABA', 'AB', 'B', 'B'),
        (2, 1., 'ABA', 'ABA', 'B', 'B'),
        (2, .75, 'ABA', 'AB', 'B', 'B'),
    ]
    rows = []
    for no, (kind, scale, r, p, mid, target) in enumerate(controls, 1):
        dist = {a:{b:float(v*scale) for b,v in values.items()} for a,values in check.DIST.items()}
        def calc(cls):
            inst = cls.__new__(cls)
            inst.shortest_distances = {'x':dist}
            if kind == 1:
                return inst._eval_item('x',list(p),list(r))
            return inst._eval_item('x',list(p),list(r),mid,target)
        old = calc(original if kind==1 else R2RBackBatch)
        other = calc(change)['spl'] if kind==1 else -1
        rows.append([no,kind,scale,dist[r[0]][r[-1]],check.length(r)*scale,
                     old['trajectory_lengths'],old['nav_error'],old['success'],old['spl'],other])
    save(out / 'limits.csv', 'case kind scale D R P ne success original shortest', rows)
    print('Ordinary and round-trip control rows',len(rows))


def index_by(rows, key):
    result = {}
    for row in rows:
        require(row[key] not in result, 'repeated ID')
        result[row[key]] = row
    return result


def gaps(g, nodes):
    return sum(not g.has_edge(x, y) for x, y in zip(nodes, nodes[1:]))


def observations(code, check, args):
    original, change, loader = code
    hashes = {}
    human, along, model = [], [], []
    for sid, split in enumerate(('seen', 'unseen'), 1):
        print('Validation split', split, flush=True)
        guide = index_by(check.rows(args.rxr, split+'_guide'), 'instruction_id')
        follow = index_by(check.rows(args.rxr, split+'_follower'), 'instruction_id')
        require(guide.keys() == follow.keys())
        path_ids = sorted({(r['scan'], r['path_id']) for r in guide.values()})
        group = {v: i for i,v in enumerate(path_ids, 1)}
        for i,r in guide.items():
            r['instr_id'] = '%d_%d' % (r['path_id'], i)
        ids = sorted(guide)
        batch = prepare(original, args.graphs, list(guide.values()))
        for scan in sorted(batch.scans):
            name = scan + '_connectivity.json'
            hashes['connectivity/' + name] = sha(args.graphs / name)
        def evaluate(preds, indices, target, source):
            x, y = pair(batch, change, preds)
            require(len(preds) == len(indices))
            for j,(pred, i) in enumerate(zip(preds, indices)):
                r = guide[i]
                require(r['instr_id'] == pred['instr_id'])
                scan, ref = r['scan'], r['path']
                g, d = batch.graphs[scan], batch.shortest_distances[scan]
                path = [v[0] for v in pred['trajectory']]
                dist = d[ref[0]][ref[-1]]
                lr = float(np.sum([d[a][b] for a,b in zip(ref,ref[1:])]))
                lp = x['trajectory_lengths'][j]
                s = x['success'][j]
                ne = x['nav_error'][j]
                old, new = x['spl'][j], y['spl'][j]
                require(abs(old - s*lr/max(lr, lp, .01)) < EPS)
                require(abs(new - s*dist/max(dist, lp, .01)) < EPS)
                require(lr >= dist-EPS and old >= new-EPS)
                require(old - new <= 1-dist/max(lr, .01) + EPS)
                info = [sid, i, group[scan,r['path_id']], LANG[r['language']], len(ref)-1,
                        len(path)-1, int(ref == path), gaps(g,ref), gaps(g,path),
                        dist,lr,lp,ne,int(s),old,new,x['nDTW'][j],x['SDTW'][j]]
                if source == 'human':
                    m = follow[i]['metrics']
                    info.extend(m[q] for q in ('ne','sr','spl','ndtw','sdtw'))
                target.append(info)
        print('Human followers')
        evaluate([as_pred(guide[i]['instr_id'], follow[i]['path']) for i in ids],
                 ids, human, 'human')
        print('Following the reference by construction')
        evaluate([as_pred(guide[i]['instr_id'], guide[i]['path']) for i in ids],
                 ids, along, 'reference')
        if args.pred:
            f = args.pred / ('submit_val_'+split+'.json')
            if not f.is_file():
                raise FileNotFoundError(f.name)
            records = index_by(json.loads(f.read_text()), 'instr_id')
            ann = loader.construct_instrs(str(args.anno), 'rxr', ['val_'+split], max_instr_len=250)
            enc = index_by(ann, 'instruction_id')
            require(guide.keys() == enc.keys())
            for i in ids:
                require(all(guide[i][k] == enc[i][k] for k in ('path', 'path_id', 'scan', 'instr_id')))
            subset = ids[:args.limit] if args.limit else ids
            require(set(records) == {guide[i]['instr_id'] for i in subset}, 'wrong prediction coverage')
            print('Model')
            evaluate([records[guide[i]['instr_id']] for i in subset], subset, model, 'model')
    save(args.out/'followers.csv', HEADER+' stored_ne stored_sr stored_spl stored_ndtw stored_sdtw', human)
    save(args.out/'reference.csv', HEADER, along)
    if model:
        save(args.out/'model.csv', HEADER, model)
    (args.out/'graphs.sha256').write_text(''.join(v+'  '+k+'\n' for k,v in sorted(hashes.items())))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['finetune_src', 'out']:
        parser.add_argument(name, type=Path)
    for name in ['graphs', 'rxr', 'sim', 'pred', 'anno']:
        parser.add_argument('--'+name, type=Path)
    parser.add_argument('--limit', type=int, default=0)
    args = parser.parse_args()
    require(bool(args.rxr) == bool(args.graphs) and bool(args.pred) == bool(args.anno))
    require(args.limit >= 0 and not (args.pred and not args.rxr))
    args.out.mkdir(exist_ok=False, parents=True)
    print('Python', sys.version.split()[0], 'NumPy', np.__version__, 'NetworkX', nx.__version__)
    print('MatterSim import', 'compiled' if args.sim else 'placeholder for scoring only')
    spec = importlib.util.spec_from_file_location('controls', HERE / 'check.py')
    check = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check)
    code = load_code(args.finetune_src.resolve(), args.sim)
    toy(code, check, args.out)
    limits(code, check, args.out)
    if args.rxr:
        observations(code, check, args)


if __name__ == '__main__':
    main()
