"""R2R's own evaluator on exactly the same artificial cases, unmodified.
Its triplicates satisfy the R2R input format, not three independent trials.
"""
import argparse
import csv
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent


def check(ok):
    if not ok:
        raise ValueError('R2R control mismatch')


def main():
    a = argparse.ArgumentParser(description=__doc__)
    for name in ('simulator_root','compiled_module','out'):
        a.add_argument(name,type=lambda s:Path(s).resolve())
    opt = a.parse_args()
    spec = importlib.util.spec_from_file_location('cases', HERE/'check.py')
    cases = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cases)
    for line in (HERE/'sim.sha256').read_text().splitlines():
        digest,name = line.split()
        if name.startswith('tasks/R2R/') and name.endswith('.py'):
            check(hashlib.sha256((opt.simulator_root/name).read_bytes()).hexdigest()==digest)
    src = opt.simulator_root/'tasks/R2R'
    sys.path[:0] = [str(src),str(opt.compiled_module)]
    import eval as official
    check(Path(official.__file__).resolve()==src/'eval.py')
    rows = []
    here = Path.cwd()
    with tempfile.TemporaryDirectory() as tmp:
        os.chdir(tmp)
        try:
            Path('connectivity').mkdir()
            Path('tasks/R2R/data').mkdir(parents=True)
            docs = [dict(scan='demo',path_id=j,path=list(r),instructions=['']*3,heading=0)
                    for j,(r,_,_) in enumerate(cases.TRIALS)]
            Path('tasks/R2R/data/R2R_val_seen.json').write_text(json.dumps(docs))
            for run,scale in enumerate((1.,.75,.6),1):
                graph = []
                for u,x,y in [('A',0.,0.),('B',3.,math.sqrt(7)),('C',6.,0.)]:
                    pose = [float(k%5==0) for k in range(16)]
                    pose[3],pose[7] = x*scale,y*scale
                    graph.append(dict(image_id=u,pose=pose,included=True,
                                      unobstructed=[v!=u for v in 'ABC']))
                Path('connectivity/demo_connectivity.json').write_text(json.dumps(graph))
                policy = official.Evaluation(['val_seen'])
                predictions = []
                for j,(_,p,_) in enumerate(cases.TRIALS):
                    for k in range(3):
                        predictions.append(dict(instr_id=f'{j}_{k}',trajectory=[[x,0,0] for x in p]))
                Path('demo.json').write_text(json.dumps(predictions))
                summary, parts = policy.score('demo.json')
                check(len(parts['nav_errors'])==15)
                for j in range(5):
                    values = []
                    for key in ('shortest_path_lengths','trajectory_lengths','nav_errors'):
                        group = parts[key][3*j:3*j+3]
                        check(len(group)==3 and len(set(group))==1)
                        values.append(group[0])
                    d,p,n = values
                    score = int(n<3)*d/max(d,p)
                    rows.append([run,j+1,d,p,n,score,summary['spl']])
                mean = sum(r[-2] for r in rows[-5:])/5
                check(abs(mean-summary['spl'])<1e-12)
                print('scale, five unique cases, R2R mean x 100',scale,5,round(100*mean,8))
        finally:
            os.chdir(here)
    with opt.out.open('x',newline='') as f:
        w = csv.writer(f,lineterminator='\n')
        w.writerow('run case D P ne derived_official official_mean'.split())
        w.writerows(rows)


if __name__=='__main__':
    main()
