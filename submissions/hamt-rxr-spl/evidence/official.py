"""Run the unmodified R2R evaluator on aligned local RxR trajectories.
Requires authorized data. The official R2R input has three slots per path.
Fill them identically, then check and emit just one row per original instruction.
"""
import argparse
import csv
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import statistics
import sys
import tempfile

HERE = Path(__file__).resolve().parent


def require(value, reason='R2R comparison failed'):
    if not value:
        raise ValueError(reason)


def keyed(items, column):
    d = {}
    for x in items:
        require(x[column] not in d, 'duplicate identifier')
        d[x[column]] = x
    return d


def same(a, b):
    require(math.isfinite(a) and abs(a - b) < 1e-10, 'score or distance mismatch')


def evaluate(cls, args, cases, sid, split, candidates, results, means):
    guide = keyed(cases.rows(args.rxr, split+'_guide'),'instruction_id')
    human = keyed(cases.rows(args.rxr, split+'_follower'),'instruction_id')
    require(guide.keys()==human.keys())
    ids = sorted(guide)
    if args.limit:
        ids = ids[:args.limit]
    docs = [dict(scan=guide[i]['scan'], path_id=i, path=guide[i]['path'],
                 instructions=['']*3, heading=0) for i in ids]
    name = 'val_'+split
    records = {}
    if args.pred:
        f = args.pred / ('submit_'+name+'.json')
        records = keyed(json.loads(f.read_bytes()), 'instr_id')
        require(set(records)=={str(guide[i]['path_id'])+'_'+str(i) for i in ids})
    rows = {i:[sid,i] for i in ids}
    wd = Path.cwd()
    with tempfile.TemporaryDirectory() as td:
        try:
            os.chdir(td)
            Path('connectivity').symlink_to(args.graphs, target_is_directory=True)
            data = Path('tasks/R2R/data')
            data.mkdir(parents=True)
            (data/('R2R_'+name+'.json')).write_text(json.dumps(docs))
            official = cls([name])
            for source, kind in enumerate(candidates, 1):
                payload = []
                for i in ids:
                    if kind=='model':
                        k = str(guide[i]['path_id'])+'_'+str(i)
                        path = records[k]['trajectory']
                    else:
                        path = [[u,0,0] for u in (human if kind=='followers' else guide)[i]['path']]
                    for j in range(3):
                        payload.append(dict(instr_id=str(i)+'_'+str(j),trajectory=path))
                file = Path('predictions.json')
                file.write_text(json.dumps(payload,allow_nan=False))
                del payload
                summary, parts = official.score(str(file))
                require(len(parts['nav_errors'])==len(ids)*3)
                derived = []
                for index,i in enumerate(ids):
                    row = candidates[kind][sid,i]
                    checked = []
                    for col, field in [('nav_errors','ne'), ('shortest_path_lengths','D'),
                                       ('trajectory_lengths','P')]:
                        group = parts[col][3*index:3*index+3]
                        require(len(set(group))==1)
                        same(float(row[field]), group[0])
                        checked.append(group[0])
                    ne, length, total = checked
                    require(length>0)
                    fitted = (ne<3)*length/max(length,total)
                    same(fitted, float(row['shortest']))
                    rows[i].append(fitted)
                    derived.append(fitted)
                same(statistics.fmean(derived),summary['spl'])
                sr = statistics.fmean(float(candidates[kind][sid,i]['success']) for i in ids)
                same(sr, summary['success_rate'])
                means.append([sid,source,len(ids),summary['success_rate'],summary['spl']])
                print('R2R check',split,kind,'unique, SR and SPL x 100',len(ids),
                      round(100*sr,9),round(100*summary['spl'],9),flush=True)
        finally:
            os.chdir(wd)
    results.extend(rows.values())


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    for k in ('simulator_root','compiled_module','graphs','rxr','scored','out'):
        parser.add_argument(k,type=lambda x: Path(x).resolve())
    parser.add_argument('--pred',type=lambda x: Path(x).resolve())
    parser.add_argument('--limit',type=int,default=0)
    opt = parser.parse_args()
    require(opt.limit>=0)
    spec = importlib.util.spec_from_file_location('controls',HERE/'check.py')
    cases = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cases)
    for line in (HERE/'sim.sha256').read_text().splitlines():
        expected, rel = line.split()
        if rel.startswith('tasks/R2R/') and rel.endswith('.py'):
            require(hashlib.sha256((opt.simulator_root/rel).read_bytes()).hexdigest()==expected)
    src = opt.simulator_root/'tasks/R2R'
    sys.path[:0] = [str(src),str(opt.compiled_module)]
    import eval as official
    require(Path(official.__file__).resolve()==src/'eval.py')
    opt.out.mkdir(exist_ok=False,parents=True)
    candidates = {}
    for kind in ['followers','reference']+(['model'] if opt.pred else []):
        with (opt.scored/(kind+'.csv')).open(newline='') as f:
            items = list(csv.DictReader(f))
        data = {(int(x['split']),int(x['id'])):x for x in items}
        require(len(data)==len(items))
        candidates[kind] = data
    results, means = [], []
    for sid, split in enumerate(('seen','unseen'),1):
        evaluate(official.Evaluation,opt,cases,sid,split,candidates,results,means)
    for fn, columns, table in [('r2r.csv',['split','id']+list(candidates),results),
                               ('official.csv','split source n sr spl'.split(),means)]:
        with (opt.out/fn).open('x',newline='') as f:
            w = csv.writer(f,lineterminator='\n')
            w.writerow(columns)
            w.writerows(table)


if __name__=='__main__':
    main()
