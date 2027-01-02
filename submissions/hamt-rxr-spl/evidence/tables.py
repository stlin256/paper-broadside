"""Join original, amended and R2R scores by instruction. Only publish numeric fields.
The raw input and prediction folders remain private. Full two-split runs only by default.
"""
import argparse
import csv
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
from statistics import fmean

COLUMNS = ('split id group language ref_steps D R steps same P ne success original shortest ndtw '
           'sdtw h_steps h_same h_P h_ne h_success h_original h_shortest stored_ne stored_sr '
           'stored_spl guide_original guide_shortest r2r_model r2r_human r2r_guide').split()
SUB = 'split subset n groups success changed old new delta ndtw sdtw'.split()
CHUNK = 1600


def need(ok, detail='inconsistent replay inputs'):
    if not ok:
        raise ValueError(detail)


def read(location, name):
    with (location/(name+'.csv')).open(encoding='ascii', newline='') as f:
        values = list(csv.DictReader(f, strict=True))
    table = {(int(r['split']),int(r['id'])):r for r in values}
    need(len(table) == len(values))
    return table


def csv_out(name, header, rows):
    need((1+len(rows))*len(header) <= 50000 and len(rows)<5000)
    with name.open('x', encoding='ascii', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(header)
        for row in rows:
            need(len(row)==len(header) and all(math.isfinite(float(v)) for v in row))
            writer.writerow(row)
    need(name.stat().st_size < 1048576)


def joined(model, human, guide, grader):
    for r in [model, human, guide]:
        need(r['ref_gaps']==r['pred_gaps']=='0', 'non-edge')
        for col in ['split','id','group','language','ref_steps','D','R']:
            need(r[col]==model[col], 'guide disagreement')
    need(guide['same']=='1' and guide['ref_steps']==guide['steps'])
    need(guide['R']==guide['P'] and float(guide['ne'])==0)
    data = dict(model)
    for col in ('steps','same','P','ne','success','original','shortest'):
        data['h_'+col] = human[col]
    for col in ['stored_ne','stored_sr','stored_spl']:
        data[col] = human[col]
    for col in ('original','shortest'):
        data['guide_'+col] = guide[col]
    for col,source in [('model','model'),('human','followers'),('guide','reference')]:
        data['r2r_'+col] = grader[source]
    return [data[c] for c in COLUMNS]


def group_stats(s, rows):
    by_path = defaultdict(list)
    by_lang = defaultdict(list)
    for row in rows:
        data = dict(zip(COLUMNS,row))
        by_path[data['group']].append(data)
        by_lang[int(data['language'])].append(data)
    strata = [[dict(zip(COLUMNS,row)) for row in rows]]
    for lang in range(1,5):
        strata.append(by_lang[lang])
    strata.append(strata[0])
    for idx, group in enumerate(strata):
        if not group:
            continue
        def mean(k):
            if idx==5:
                return fmean(fmean(float(v[k]) for v in x) for x in by_path.values())
            return fmean(float(r[k]) for r in group)
        old, new = mean('original'), mean('shortest')
        changed = sum(float(r['original']) - float(r['shortest']) > 1e-8 for r in group)
        yield [s,idx,len(group),len({r['group'] for r in group}),mean('success'),changed,
               old,new,old-new,mean('ndtw'),mean('sdtw')]


def gap_rows(sid,rows):
    # Supplementary diagnostic, added AFTER observing val_seen. The table shows
    # SR and SPL rounded to 0.1 point. Treat endpoints conservatively as inclusive.
    printed = {1:(59.4,58.9,65.3,50.9),2:(56.5,56.0,63.1,48.3)}[sid]
    ceiling = round(printed[0]-printed[1]+.1,8)
    records = [dict(zip(COLUMNS,row)) for row in rows]
    for scheme,k in enumerate(['original','shortest'],1):
        deficits = sorted((float(r['success'])-float(r[k]) for r in records),reverse=True)
        n = len(rows)
        need(min(deficits)>=0)
        def residual(i):
            return fmean([0.]*i+deficits[i:])*100
        lo,hi = 0,n
        while lo<hi:
            mid = (lo+hi)//2
            if residual(mid)<=ceiling:
                hi = mid
            else:
                lo = mid+1
        yield [sid,scheme,n,*printed,residual(0),ceiling,lo,
               residual(max(lo-1,0)),residual(lo)]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for k in ['scores','external','predictions','out']:
        p.add_argument(k,type=Path)
    p.add_argument('--second',type=Path,help='require byte-identical results of a second run')
    p.add_argument('--limit',type=int,default=0,help='pilot only, same limit as replay')
    a = p.parse_args()
    need(a.limit>=0)
    model, human, guide = [read(a.scores,k) for k in ['model','followers','reference']]
    grader = read(a.external,'r2r')
    need(human.keys()==guide.keys() and len(guide)==22465)
    need(model.keys()==grader.keys() and model.keys() <= guide.keys())
    a.out.mkdir(parents=True,exist_ok=False)
    digests,summary,gaps = [],[],[]
    for sid,name,n in [(1,'seen',8813),(2,'unseen',13652)]:
        indices = sorted(k for k in guide if k[0]==sid)
        need(len(indices)==n and a.limit<=n)
        keys = indices[:a.limit or n]
        need(keys==sorted(k for k in model if k[0]==sid))
        filename = 'submit_val_'+name+'.json'
        pred = (a.predictions/filename).read_bytes()
        if a.second:
            need(pred==(a.second/filename).read_bytes(), 'the two prediction files differ')
        ids = [int(r['instr_id'].split('_')[-1]) for r in json.loads(pred)]
        need(sorted(ids)==[i for s,i in keys], 'prediction ids')
        digests.append(hashlib.sha256(pred).hexdigest()+'  '+filename+'\n')
        rows = [joined(model[k],human[k],guide[k],grader[k]) for k in keys]
        for j in range(0,len(rows),CHUNK):
            csv_out(a.out/(name+'-'+str(j//CHUNK+1)+'.csv'),COLUMNS,rows[j:j+CHUNK])
        summary.extend(group_stats(sid,rows))
        if not a.limit:
            gaps.extend(gap_rows(sid,rows))
        print(name,len(rows),'rows',math.ceil(len(rows)/CHUNK),'files',flush=True)
    need(len(model)==(a.limit*2 or 22465))
    csv_out(a.out/'summary.csv',SUB,summary)
    if not a.limit:
        cols = 'split scheme n pub_sr pub_spl pub_ndtw pub_sdtw actual_gap ceiling minimum before after'
        csv_out(a.out/'gaps.csv',cols.split(),gaps)
    with (a.external/'official.csv').open(encoding='ascii',newline='') as f:
        header,*rows = list(csv.reader(f))
    need(header=='split source n sr spl'.split() and len(rows)==6)
    csv_out(a.out/'official.csv',header,rows)
    (a.out/'predictions.sha256').write_text(''.join(digests),encoding='ascii')


if __name__=='__main__':
    main()
