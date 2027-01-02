"""Synthetic, local end-to-end test for predict.py. Not RxR validation.
'draw' creates artificial inputs (no images or instructions).
'score' reads the predictions in a separate process and writes numeric rows.
"""
import argparse
import importlib.util
import json
import math
import os
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
MODEL = Path('RxR/trained_models/vitbase.clip-finetune/best_val_unseen')


def draw(src, local, root):
    import h5py
    import numpy as np
    # Match the key required in upstream's angle initialization; no actual scene is used.
    s = (src / 'r2r/data_utils.py').read_text()
    scene, node = re.search(r"sim.newEpisode\(\['([a-zA-Z0-9]+)'\], \['([a-zA-Z0-9]+)'\]", s).groups()
    weight = (local / MODEL).resolve(strict=True)
    root.mkdir(parents=True, exist_ok=False)
    graph = root / 'R2R/connectivity'
    anno = root / 'RxR/annotations'
    feat = root / 'R2R/features'
    for folder in (graph, anno, feat, (root/MODEL).parent):
        folder.mkdir(parents=True)
    (root/MODEL).symlink_to(weight)
    names, coords = [node, 'm', 'n', 'p'], [(0,0),(3,7**0.5),(6,0),(0,4)]
    con = []
    rng = np.random.default_rng(0)
    with h5py.File(feat / 'pth_vit_base_patch32_224_clip.hdf5', 'x') as db:
        for i, (a, b) in enumerate(coords):
            pose = [float(j % 5 == 0) for j in range(16)]
            pose[3], pose[7] = a, b
            db.create_dataset(scene+'_'+names[i], data=rng.standard_normal((36,512)).astype(np.float32))
            con.append(dict(image_id=names[i],included=True,pose=pose,
                            unobstructed=[j != i for j in range(4)]))
    (graph / 'scans.txt').write_text(scene+'\n')
    (graph / (scene+'_connectivity.json')).write_text(json.dumps(con))
    with (anno/'rxr_val_seen_guide_enc_xlmr.jsonl').open('x') as stream:
        for j in range(8):
            route = [names[k] for k in ((0,1,2) if j % 2 else (0,2))]
            d = dict(instruction_id=j, path_id=j, scan=scene, path=route, instruction='',
                     heading=j*math.pi/4, instr_encoding=[0]+[43+j]*12+[2])
            print(json.dumps(d), file=stream)
    print('Synthetic local inputs generated. 4 nodes, 8 artificial inputs.')


def score(src, root, pred, out, sim):
    spec = importlib.util.spec_from_file_location('runner', HERE / 'replay.py')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    original, change, loader = m.load_code(src, sim)
    items = loader.construct_instrs(str(root / 'RxR/annotations'), 'rxr', ['val_seen'], max_instr_len=250)
    batch = m.prepare(original, root/'R2R/connectivity', items)
    f = pred / 'submit_val_seen.json'
    records = m.index_by(json.loads(f.read_text()), 'instr_id')
    m.require(len(items) == len(records) == 8 and not out.exists())
    preds = [records[row['instr_id']] for row in items]
    x, y = m.pair(batch, change, preds)
    rows = []
    for i,row in enumerate(items):
        m.require(i == row['instruction_id'])
        d = batch.shortest_distances[row['scan']]
        ref = row['path']
        shortest = d[ref[0]][ref[-1]]
        length = sum(d[a][b] for a,b in zip(ref,ref[1:]))
        steps = x['trajectory_steps'][i]
        rows.append([i, steps, shortest, length, x['trajectory_lengths'][i], x['nav_error'][i],
                     int(x['success'][i]), x['spl'][i], y['spl'][i]])
    m.save(out, 'id steps D R P ne success original shortest', rows)
    print('Synthetic private prediction SHA-256', m.sha(f))


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('draw', 'score'))
    parser.add_argument('finetune_src', type=Path)
    parser.add_argument('fixture', type=Path)
    for name in ['local', 'pred', 'out', 'sim']:
        parser.add_argument('--'+name, type=Path)
    a = parser.parse_args()
    if a.mode == 'draw' and a.local:
        draw(a.finetune_src.resolve(), a.local, a.fixture)
    elif a.mode == 'score' and a.pred and a.out:
        score(a.finetune_src.resolve(), a.fixture, a.pred, a.out, a.sim)
    else:
        parser.error('draw requires --local, score requires --pred and --out')


if __name__ == '__main__':
    main()
