"""Offline numerical recheck. Python 3.10+, standard library only.
Does not import the HAMT source, load weights or fetch data.
"""
from collections import defaultdict
import csv
import hashlib
import math
from pathlib import Path
from statistics import fmean
import sys

HOME = Path(__file__).resolve().parent
EPS = 1e-8


def check(ok, message='inconsistent data'):
    if not ok:
        raise ValueError(message)


def close(x, y, eps=1e-10):
    check(math.isfinite(x) and abs(x-y) <= eps, (x, y))


def records(file, cols):
    fields = cols.split()
    with (HOME/file).open(encoding='ascii', newline='') as stream:
        reader = csv.reader(stream, strict=True)
        check(next(reader) == fields, file)
        for row in reader:
            check(len(row) == len(fields), file)
            values = [float(v) if '.' in v or 'e' in v.lower() else int(v) for v in row]
            check(all(math.isfinite(x) for x in values), file)
            yield dict(zip(fields, values))


def spl(row):
    d, r, p, ne, s, old, new = [row[k] for k in 'D R P ne success original shortest'.split()]
    check(0 <= d <= r+1e-10 and p >= 0 and ne >= 0 and d <= p+ne+1e-9)
    check(s == int(ne < 3))
    close(old, s*r/max(p,r,.01))
    close(new, s*d/max(p,d,.01))
    check(0 <= new <= old+1e-10 and old <= s and old-new <= 1-d/max(r,.01)+1e-10)
    if d >= .01 and old-new > EPS:
        check(s and r > d and p > d)
    return old-new


def controls():
    toy = list(records('toy.csv', 'run case D R P ne success original shortest'))
    check(len(toy) == 15)
    for j,row in enumerate(toy):
        i, k = divmod(j, 5)
        scale = (1,.75,.6)[i]
        check([row['run'],row['case']] == [i+1,k+1])
        for key, value in zip(('D','R','P','ne'),(6,(6,8,8,8,8)[k],(8,8,6,4,16)[k],(0,0,0,4,0)[k])):
            close(row[key],value*scale)
        spl(row)
    external = list(records('benchmark.csv','run case D P ne derived_official official_mean'))
    check(len(external)==len(toy))
    for i, (r, v) in enumerate(zip(toy,external)):
        for key in 'run case D P ne'.split():
            close(r[key],v[key])
        close(r['shortest'],v['derived_official'])
        close(v['official_mean'],fmean(x['shortest'] for x in toy if x['run']==r['run']))
    print('External R2R baseline',len(external),'matched one-line variant')
    for size, a, b in [(2,87.5,75),(5,65,57.5)]:
        close(fmean(x['original'] for x in toy[:size])*100,a)
        close(fmean(x['shortest'] for x in toy[:size])*100,b)
        print('Designed controls',size,a,b)
    check(toy[8]['ne'] == 3 and toy[8]['success'] == 0 and toy[13]['success'] == 1)
    limits = list(records('limits.csv','case kind scale D R P ne success original shortest'))
    check(len(limits)==9)
    for index,row in enumerate(limits):
        check(row['case']==index+1 and row['kind']==1+int(index>=4))
        close(row['scale'], (1.,1.,.001,.001,1.,1.,1.,1.,.75)[index])
        close(row['R'], 8*row['scale'])
        close(row['D'], .006 if index in (2,3) else 0)
        close(row['P'], (0,8,.006,.008,0,8,4,8,3)[index])
        close(row['ne'], (0,0,0,0,0,0,4,0,3)[index])
        if index<4:
            spl(row)
        else:
            check(row['shortest']==-1 and row['success']==int(index>=7))
            check(row['original']==row['success'])
    print('Limit and round-trip checks',len(limits),'PASS')
    synthetic = list(records('fixture.csv', 'id steps D R P ne success original shortest'))
    check([r['id'] for r in synthetic] == list(range(8)))
    for i,r in enumerate(synthetic):
        check(r['D'] == 6 and r['R'] == 6+2*(i%2) and 1 <= r['steps'] <= 20)
    check(sum(spl(r) > EPS for r in synthetic) == 2 and sum(r['success'] for r in synthetic)==6)
    print('Checkpoint on artificial inputs only, n=8, SR count=6, changed=2',
          *(round(fmean(x[k] for x in synthetic)*100,8) for k in ('original','shortest')))


FIELDS = ('split id group language ref_steps D R steps same P ne success original shortest ndtw '
          'sdtw h_steps h_same h_P h_ne h_success h_original h_shortest stored_ne stored_sr '
          'stored_spl guide_original guide_shortest r2r_model r2r_human r2r_guide')
SUMMARY = 'split subset n groups success changed old new delta ndtw sdtw'


def path(row,prefix,out):
    r = dict(D=row['D'], R=row['R'])
    for key in 'steps same P ne success original shortest'.split():
        r[key]=row[prefix+key]
    check(r['same'] in (0,1) and r['success'] in (0,1))
    check(r['steps']>=0 and type(r['steps'])==int)
    check((r['steps']==0)==(r['P']==0))
    if r['same']:
        check(row['ref_steps']==r['steps'] and r['ne']==0)
        close(r['R'],r['P'])
    close(row[out],r['shortest'])
    return spl(r)


def row_checks(r):
    for k in 'id group language ref_steps steps h_steps'.split():
        check(type(r[k])==int and r[k]>=0,k)
    check(r['group']>0 and r['ref_steps']>0 and r['steps']<=20)
    check(1<=r['language']<=4 and r['D']>=.01)
    check(0<=r['ndtw']<=1 and 0<=r['sdtw']<=1)
    close(r['sdtw'],r['ndtw']*r['success'])
    close(r['guide_original'],1.)
    close(r['guide_shortest'],r['D']/r['R'])
    close(r['r2r_guide'],r['guide_shortest'])
    path(r,'','r2r_model')
    path(r,'h_','r2r_human')
    check(r['stored_ne']>=0 and 0<=r['stored_spl']<=r['stored_sr']<=1)
    check(r['stored_sr']==int(r['stored_ne']<3))


def report(rows, summary, official, s):
    paths = defaultdict(list)
    for r in rows:
        row_checks(r)
        paths[r['group']].append(r)
    for a in paths.values():
        check(len({(r['ref_steps'],r['D'],r['R']) for r in a})==1)
    for j in range(6):
        a = [r for r in rows if j in (0,5) or r['language']==j]
        if not a:
            continue
        expected = summary[s,j]
        check(expected['n']==len(a) and expected['groups']==len({r['group'] for r in a}))
        check(expected['changed']==sum(r['original']-r['shortest']>EPS for r in a))
        for key,col in [('success','success'),('original','old'),('shortest','new'),
                        ('ndtw','ndtw'),('sdtw','sdtw')]:
            if j!=5:
                calculated = math.fsum(r[key] for r in a)/len(a)
            else:
                calculated = math.fsum(r[key]/len(paths[r['group']]) for r in a)/len(paths)
            close(calculated,expected[col])
        close(expected['delta'],expected['old']-expected['new'])
        print('Split, subset, n, routes, changed, SR, SPL before, after, delta, nDTW, SDTW (x100)',
              s,j,len(a),expected['groups'],expected['changed'],
              *(round(100*expected[key],8) for key in 'success old new delta ndtw sdtw'.split()))
    for j,prefix in enumerate(['h_','guide_',''],1):
        record = official[s,j]
        check(record['n']==len(rows))
        om,nm = [fmean(r[prefix+k] for r in rows) for k in ['original','shortest']]
        close(record['spl'],nm)
        close(record['sr'],fmean(r['success'] for r in rows) if j==3 else
              (1. if j==2 else fmean(r['h_success'] for r in rows)))
        changed = sum(r[prefix+'original']-r[prefix+'shortest']>EPS for r in rows)
        print('Source, n, changed, before, after, delta (x100)',j,len(rows),changed,
              *(round(100*k,8) for k in (om,nm,om-nm)))
    return paths


def explain(rows, split):
    # Descriptive check added after the first complete seen run.
    affected = [r for r in rows if r['original'] - r['shortest'] > EPS]
    no_penalty = [r for r in affected if r['P'] <= r['R']]
    both = [r for r in affected if r['P'] > r['R']]
    for r in no_penalty:
        check(r['success'] and r['D'] < r['P'] and r['original'] == 1.)
        close(r['original']-r['shortest'], 1-r['D']/r['P'])
    for r in both:
        check(r['success'] and r['D'] < r['R'] and r['original'] < 1.)
        close(r['original']-r['shortest'], (r['R']-r['D'])/r['P'])
    print('Split, changed, original full, both discounted, exactly follows guide among changed',
          split, len(affected), len(no_penalty), len(both), sum(r['same'] for r in affected))
    if affected:
        r = min(affected, key=lambda a:a['id'])
        print('Lowest affected ID, D, R, P, NE, SR, original, shortest',
              *(r[k] for k in 'id D R P ne success original shortest'.split()))


    # Do not interpret binary rounding noise as an actual improvement.
    diffs = [r['original']-r['shortest'] for r in rows]
    reversals = [r for r in rows if r['shortest']>r['original']]
    check(len(reversals)==(95 if split==1 else 145))
    check(all(0<r['D']-r['R']<=8e-15 and
              r['shortest']-r['original']<=4e-16 for r in reversals))
    for cutoff in (1e-12,1e-8,1e-5):
        check(sum(x>cutoff for x in diffs)==len(affected) and min(diffs)>-cutoff)
    print('Raw negative, max reverse SPL, max D-R for reverse rows, minimum counted reduction',
          len(reversals),-min(diffs),max(r['D']-r['R'] for r in reversals),
          min(x for x in diffs if x>EPS))
    print('No reversal above 1e-12. Reduction counts unchanged at 1e-12, 1e-8, 1e-5.')
    exact = [r for r in rows if r['same']]
    discounted = [r for r in exact if r['original']-r['shortest']>EPS]
    check(all(r['original']==1 and r['P']==r['R'] and r['ne']==0 for r in exact))
    ex = min(discounted,key=lambda r:r['id'])
    check((len(exact),len(discounted),ex['id'])==((1253,213,770) if split==1 else
                                                (2198,250,1240)))
    print('Exactly guided, affected, first affected ID, D, P=R, shortest',len(exact),
          len(discounted),ex['id'],ex['D'],ex['P'],ex['shortest'])


def gap_audit(rows, s, table):
    printed = (59.4,58.9,65.3,50.9) if s==1 else (56.5,56.0,63.1,48.3)
    n = len(rows)
    for code,key in enumerate(('original','shortest'),1):
        record = table[s,code]
        check(record['n']==n)
        check(tuple(record[k] for k in 'pub_sr pub_spl pub_ndtw pub_sdtw'.split())==printed)
        ceiling = printed[0]+.05-(printed[1]-.05)
        close(record['ceiling'],ceiling)
        loss = sorted([r['success']-r[key] for r in rows])
        total = 100*math.fsum(loss)/n
        close(total,record['actual_gap'])
        m = record['minimum']
        check(type(m)==int and 1<=m<=n)
        left = 100*math.fsum(loss[:n-m])/n
        before = 100*math.fsum(loss[:n-m+1])/n
        check(left<=ceiling and before>ceiling)
        close(record['before'],before)
        close(record['after'],left)
        print('Conditional SR-SPL gap, split, scheme, gap, upper bound, rows required, adjacent residuals',
              s,key,round(total,9),round(ceiling,7),m,round(before,9),round(left,9))


def actual():
    summaries = list(records('summary.csv',SUMMARY))
    external = list(records('official.csv','split source n sr spl'))
    summary = {(x['split'],x['subset']):x for x in summaries}
    official = {(x['split'],x['source']):x for x in external}
    check(len(summary)==len(summaries)==12 and len(official)==len(external)==6)
    headers = 'split scheme n pub_sr pub_spl pub_ndtw pub_sdtw actual_gap ceiling minimum before after'
    subset = list(records('gaps.csv',headers))
    gapdata = {(r['split'],r['scheme']):r for r in subset}
    check(len(subset)==len(gapdata)==4)
    all_ids = set()
    for s,name,n,groups in [(1,'seen',8813,1244),(2,'unseen',13652,1517)]:
        rows = []
        for start in range(0,n,1600):
            block = list(records(name+'-'+str(start//1600+1)+'.csv',FIELDS))
            check(len(block)==min(1600,n-start))
            rows.extend(block)
        ids = [r['id'] for r in rows]
        check(len(rows)==n and all(r['split']==s for r in rows))
        check(ids==sorted(set(ids)) and not all_ids.intersection(ids))
        all_ids.update(ids)
        paths = report(rows,summary,official,s)
        gap_audit(rows,s,gapdata)
        explain(rows,s)
        check(set(paths)==set(range(1,groups+1)))
        check([sum(r['language']==k for r in rows) for k in range(1,5)]==
              ([1960,979,2898,2976] if s==1 else [3034,1517,4551,4550]))
        check([sum(len(v)==k for v in paths.values()) for k in (3,8,9)]==
              ([397,1,846] if s==1 else [0,1,1516]))
        for k,target in [('stored_spl',(.7372759424763492,.7550951375782712)),
                         ('h_original',(.815425825937,.828909506436)),
                         ('h_shortest',(.737428597954,.755302972890)),
                         ('guide_shortest',(.891983150904,.900507026925))]:
            close(fmean(r[k] for r in rows),target[s-1])
        exact = [r for r in rows if r['h_same']]
        nonperfect = [r for r in exact if r['stored_spl']<1-1e-6]
        check(len(nonperfect)==sum(r['stored_spl']<1-1e-3 for r in exact))
        check([len(exact),len(nonperfect),len({r['group'] for r in exact}),
               len({r['group'] for r in nonperfect})]==
              ([1161,207,483,116] if s==1 else [2679,447,854,222]))
        inconsistent = [r['id'] for r in rows if r['h_success']!=r['stored_sr']]
        check(inconsistent==([9142,19356,116704] if s==1 else [8479,13681,61575]))
        changed = [sum(r[k+'original']-r[k+'shortest']>EPS for r in rows)
                   for k in ['h_','guide_']]
        check(changed==([3351,3810] if s==1 else [4501,5012]))
        print('Human stored SPL x100 and SR disagreements',round(100*fmean(r['stored_spl'] for r in rows),8),inconsistent)
        print('Model: successes, identical walks, NE=3, D minimum, reverse differences above 1e-8',
              sum(r['success'] for r in rows),sum(r['same'] for r in rows),
              sum(r['ne']==3 for r in rows),min(r['D'] for r in rows),
              sum(r['original']+EPS<r['shortest'] for r in rows))
    print('Unique instruction IDs',len(all_ids))


def integrity():
    path = HOME / 'SHA256SUMS.txt'
    names = set()
    for line in path.read_text(encoding='ascii').splitlines():
        digest, name = line.split('  ')
        check(name not in names and name not in ('','..') and Path(name).name == name)
        names.add(name)
        f = HOME / name
        check(f.is_file() and not f.is_symlink() and hashlib.sha256(f.read_bytes()).hexdigest()==digest, name)
    check({p.name for p in HOME.iterdir() if p.is_file() and p != path} == names, 'unexpected or missing evidence file')
    print('SHA-256 matched',len(names),'attached files (excluding manifest)')


if __name__ == '__main__':
    check(len(sys.argv)==1)
    controls()
    actual()
    integrity()
    print('PASS. The arithmetic check does not establish source provenance or historical scores.')
