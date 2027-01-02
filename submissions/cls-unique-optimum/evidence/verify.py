"""Offline arithmetic from anonymous numbers and synthetic inputs only.
No graph data, third-party code or network required. Python 3.10+.
"""
from collections import defaultdict
import csv
from decimal import Decimal
from fractions import Fraction
import hashlib
import importlib.util
from itertools import combinations, permutations
import math
from pathlib import Path
import random
import sys

HOME = Path(__file__).resolve().parent
GRID = 10**24
BELOW = math.nextafter(1., 0.)


def require(ok, message='data inconsistent'):
    if not ok:
        raise ValueError(message)


def close(x,y,eps=1e-12):
    require(math.isfinite(x) and abs(x-y) <= eps,(x,y))


def records(file,cols):
    fields = cols.split()
    with (HOME/file).open(encoding='ascii', newline='') as stream:
        reader = csv.reader(stream, strict=True)
        require(next(reader) == fields, file)
        for row in reader:
            require(len(row)==len(fields),file)
            values = [float(v) if '.' in v or 'e' in v.lower() else int(v) for v in row]
            require(all(math.isfinite(x) for x in values),file)
            yield dict(zip(fields, values))


def helper():
    spec = importlib.util.spec_from_file_location('synthetic', HOME/'check.py')
    mod = importlib.util.module_from_spec(spec)
    sys.dont_write_bytecode = True
    spec.loader.exec_module(mod)
    return mod


def synthetic(c):
    table = list(records('toy.csv','case cls_2026 cls_2019 diagnostic'))
    require(len(table)==10)
    for i,row in enumerate(table,1):
        require(row['case']==i and row['cls_2019']==row['cls_2026'])
        if i<=8:
            _, edges, ref, pred, _ = c.CASES[i-1]
            result = c.measure(edges,ref,pred)[-1]
        else:
            ref, pred = 'UVWABCDXYZ',('UVWABCDXYZ' if i==9 else 'UVWACBDXYZ')
            result = 1.
        close(row['cls_2026'],result)
        require(row['diagnostic'] == (row['cls_2026'] if ref==pred else min(BELOW,row['cls_2026'])))
    print('Controls and splice',len(table),'PASS')
    table = list(records('structure.csv',
                         'run outputs reference actual shortest original early default_weight diagnostic ndtw gap24'))
    require(len(table)==3)
    for i,row in enumerate(table):
        require(row['run']==i+1 and row['outputs']==1)
        gen = random.Random(2)
        con = c.connections()
        point = {}
        for j,v in enumerate(con):
            a, b = v['pose'][3], v['pose'][7]+[0.,1e-8*j,gen.random()][i]
            point[v['image_id']] = (a,b)
        weights, bounds = {}, {}
        for u,v in combinations(con,2):
            if not u['unobstructed'][con.index(v)]:
                continue
            a,b = u['image_id'],v['image_id']
            weights[a+b] = math.dist(point[a],point[b])
            sq = sum((Fraction(Decimal(str(x)))-Fraction(Decimal(str(y))))**2
                     for x,y in zip(point[a],point[b]))
            bounds[a+b] = math.isqrt((sq.numerator*GRID**2)//sq.denominator)
        def length(p,values):
            return sum(values.get(u+v,values.get(v+u)) for u,v in zip(p,p[1:]))
        ref, pred = 'UVWABCDXYZ','UVWACBDXYZ'
        delta = length(pred,bounds)-length(ref,bounds)
        require(delta == row['gap24'] and (abs(delta)>=9)==(i!=0))
        a,b = length(ref,weights),length(pred,weights)
        close(row['reference'],a)
        close(row['actual'],b)
        d = c.distances(weights)
        close(row['shortest'],d['U']['Z'])
        close(row['original'],a/(a+abs(a-b)))
        require(row['default_weight']==1 and row['early']==row['original'])
        require(row['diagnostic']==min(BELOW,row['original']))
        # Dynamic-programming comparison with order-sensitive nDTW.
        prev = [0]+[math.inf]*len(ref)
        for p in pred:
            now = [math.inf]
            for j,r in enumerate(ref,1):
                now.append(d[p][r]+min(prev[j-1],prev[j],now[-1]))
            prev = now
        close(row['ndtw'],math.exp(-prev[-1]/(3*len(ref))))
        print('Synthetic splice',i+1,'meters, default, nDTW',row['original'],1,row['ndtw'])


def small(c):
    fields = 'n mask ref pred rsteps psteps shortest original early perfect'
    rows = (r for i in (1,2) for r in records(f'small-{i}.csv',fields))
    totals = [0]*4
    for n in range(2,6):
        nodes = 'ABCDE'[:n]
        graphs = pairs = shortest = perfect = hit = 0
        for adj in c.graphs(nodes):
            graphs += 1
            mask = 0
            weights = {}
            for i,(u,v) in enumerate(combinations(nodes,2)):
                if v in adj[u]:
                    mask += 1<<i
                    weights[u+v] = 1
            paths = sorted(c.simple_paths(adj,nodes[0],nodes[-1]))
            best = min(map(len,paths))
            match = False
            for (a,r),(b,p) in permutations(enumerate(paths,1),2):
                row = next(rows)
                pairs += 1
                shortest += int(len(r)==best)
                require([row[k] for k in 'n mask ref pred rsteps psteps shortest'.split()]==
                        [n,mask,a,b,len(r)-1,len(p)-1,best-1])
                score = c.measure(weights,r,p)[-1]
                close(score,row['original'])
                require(row['early']==row['original'])
                require((set(r)==set(p)) == (row['original']==1) == bool(row['perfect']))
                require(row['perfect'] in (0,1))
                if row['perfect']:
                    require(len(r)>best)
                    perfect += 1
                    match = True
            hit += int(match)
        print('n, graphs, pairs, shortest, perfect, affected',n,graphs,pairs,shortest,perfect,hit)
        totals = [a+b for a,b in zip(totals,(graphs,pairs,shortest,perfect))]
    require(next(rows,None) is None and totals==[771,7782,1865,568],totals)


def actual():
    refs = {}
    fields = 'dataset split row scene points instructions simple meters shortest original swaps adjacent reorderings first_row'
    files = [('r2r',2,2),('r4r-train',8,4),('r4r-val',2,4)]
    for stem, pieces, ds in files:
        for j in range(1,pieces+1):
            part = list(records(f'{stem}-{j}.csv',fields))
            require(0 < len(part) <= 3300)
            for r in part:
                key = d,s,i = r['dataset'],r['split'],r['row']
                require(d==ds and s in (1,2,3) and i>0 and key not in refs)
                require(d==2 or ((s==1) == (stem=='r4r-train')))
                require(1<=r['scene']<=72 and r['points']>=2 and r['instructions']>0)
                require(r['original']==1 and r['simple'] in (0,1))
                require(0<=r['adjacent']<=r['swaps']<=r['reorderings'])
                require(0<=r['shortest']<=r['meters']+1e-10 and r['meters']>0)
                if not r['simple']:
                    require(r['reorderings']==0)
                require(1<=r['first_row']<=i)
                if r['first_row']<i:
                    saved = refs[d,s,r['first_row']]
                    for k in 'scene points simple meters shortest swaps adjacent reorderings first_row'.split():
                        require(r[k]==saved[k], 'inconsistent duplicate')
                refs[key]=r
    require(len(refs)==36860 and len({r['scene'] for r in refs.values()})==72)
    details = defaultdict(list)
    fields = ('dataset split row alternative moved i j adjacent meters original early '
              'default_weight diagnostic default_diagnostic ndtw unequal_certified gap24')
    for r in records('alternatives.csv',fields):
        key = r['dataset'],r['split'],r['row']
        require(key in refs and refs[key]['simple'])
        ref = refs[key]
        require(2<=r['moved']<=ref['points']-2)
        require(r['alternative']==len(details[key])+1)
        if r['moved']==2:
            require(0<r['i']<r['j']<ref['points']-1)
            require(r['adjacent']==int(r['j']==r['i']+1))
        else:
            require(r['i']==r['j']==r['adjacent']==0)
        length, actual = ref['meters'],r['meters']
        require(actual>=ref['shortest']-1e-10)
        require(isinstance(r['gap24'],int))
        close(actual-length,r['gap24']/GRID,1e-10)
        require(r['unequal_certified']==int(abs(r['gap24'])>=ref['points']-1)==1)
        v = length/(length+abs(length-actual))
        close(r['original'],v)
        require(0<r['original']==r['early']==r['diagnostic']<1)
        require(r['default_weight']==1 and r['default_diagnostic']==BELOW)
        require(0<r['ndtw']<1)
        details[key].append(r)
    for t,r in refs.items():
        group = details[t]
        require(len(group)==r['reorderings'])
        trans = [a for a in group if a['moved']==2]
        require(len({(a['i'],a['j']) for a in trans})==len(trans)==r['swaps'])
        require(sum(a['adjacent'] for a in trans)==r['adjacent'])
    fields = 'split matched at_three nearest_gap r2r simple2 changed2 orders2 r4r simple4 changed4 orders4'
    joins = list(records('joins.csv',fields))
    require([r['split'] for r in joins]==[1,2,3])
    for r in joins:
        require(r['matched']==r['r4r'] and r['at_three']==0 and r['nearest_gap']>1e-8)
    extra = {(s,i) for (d,s,i),r in refs.items() if d==2 and r['meters']-r['shortest']>1e-8}
    require(len(extra)==8 and all(s==3 for s,i in extra))
    skipped = 0
    for x in records('longer.csv','split row recorded meters shortest skip_one'):
        t = x['split'],x['row']
        require(t in extra)
        extra.remove(t)
        r = refs[(2,)+t]
        close(r['meters'],x['meters'])
        close(r['shortest'],x['shortest'])
        require(abs(x['recorded']-x['meters'])<=.00500001 and x['skip_one'] in (0,1))
        skipped += x['skip_one']
    require(not extra and skipped==7)
    print('R2R references > shortest by more than 1e-8 m:',8,'single deletion suffices:',skipped)
    cases = {
        (2,1):(4675,4675,4675,14039,0,0,0,0,0),
        (2,2):(340,340,340,1021,0,0,0,0,0),
        (2,3):(783,783,783,2349,0,0,0,0,0),
        (4,1):(25921,6483,6122,233532,884,1044,614,1014,2261),
        (4,2):(115,32,32,1035,0,0,0,3,3),
        (4,3):(5026,1256,1133,45234,161,171,128,176,262)}
    fields = ('dataset split moved rows simple distinct instructions eligible_instructions affected '
              'candidates adjacent default_one refs_one exact refs_999999 ge_999999 '
              'refs_999 ge_999 refs_99 ge_99')
    summary = list(records('counts.csv',fields))
    require(len(summary)==16)
    require(len({(r['dataset'],r['split'],r['moved']) for r in summary})==16)
    for d in (2,4):
        for s in (1,2,3,0):
            rows = [r for (ds,sp,i),r in refs.items() if ds==d and s in (0,sp)]
            good = [r for r in rows if r['simple']]
            unique = [r for r in good if r['first_row']==r['row']]
            stats = (len(rows),len(good),len(unique),sum(r['instructions'] for r in rows),
                     sum(r['swaps']>0 for r in good),sum(r['swaps'] for r in good),
                     sum(r['adjacent'] for r in good),sum(r['reorderings']>0 for r in good),
                     sum(r['reorderings'] for r in good))
            if s:
                require(stats==cases[d,s] and [r['row'] for r in rows]==list(range(1,len(rows)+1)))
                j = joins[s-1]
                require((j[f'r{d}r'],j[f'simple{d}'],j[f'changed{d}'],j[f'orders{d}'])==
                        (stats[0],stats[1],stats[-2],stats[-1]))
            print('dataset split / all simple distinct instructions swapRefs swaps adjacent reorderRefs reorderings',
                  d,s,*stats)
            for k in (2,0):
                choices = [[v for v in details[d,r['split'],r['row']] if k in (0,v['moved'])] for r in good]
                selected = [z for row in choices for z in row]
                raw = [d,s,k]+list(stats[:4])+[sum(r['instructions'] for r in good),
                       sum(bool(x) for x in choices),len(selected),stats[6],len(selected)]
                for t in (1,.999999,.999,.99):
                    raw.extend([sum(any(x['original']>=t for x in items) for items in choices),
                                sum(x['original']>=t for x in selected)])
                require(sum(list(row.values())==raw for row in summary)==1,raw)
                if d==4 and s==0:
                    print('moved (0 = any), refs and pairs at 1, .999999, .999, .99', k,*raw[-8:])
                    require(raw[-8:]==[0,0,0,0,10,10,161,162] if k else raw[-8:]==[0,0,0,0,13,13,207,218])
                    print('max score',max(x['original'] for x in selected))
                    require(sum(round(x['original'],4)==1 for x in selected)==1)
            if (d,s)==(4,0):
                require(sum(r['swaps']>0 for r in unique)==1036)
                require(sum(r['reorderings']>0 for r in unique)==1182)
                require(sum(r['adjacent']>0 for r in good)==742)
                require(sum(r['instructions'] for r in good if r['swaps'])==9405)
                require(sum(r['instructions'] for r in good if r['reorderings'])==10737)
                require(sum(abs(r['meters']-r['shortest'])<1e-8 for r in good)==1970)
    k = (4,1,23805)
    best = max((row for group in details.values() for row in group),key=lambda r:r['original'])
    require((best['dataset'],best['split'],best['row'])==k and best['adjacent']==1)
    print('Maximum at R4R / train / row 23805',refs[k]['meters'],best['meters'],best['original'],best['ndtw'])
    stress = list(records('sensitivity.csv','split row alternative moved original reverse horizontal ref_xy pred_xy'))
    expected = [x for k in sorted(details) for x in details[k]]
    require(len(stress)==len(expected)==2526)
    for u,v in zip(stress,expected):
        require(all(u[k]==v[k] for k in ('split','row','alternative','moved','original')))
        reverse_length = refs[4,u['split'],u['row']]['meters']
        close(u['reverse'],v['meters']/(v['meters']+abs(reverse_length-v['meters'])))
        a,b = u['ref_xy'],u['pred_xy']
        require(a>0 and b>0 and a<=reverse_length+1e-10 and b<=v['meters']+1e-10)
        close(u['horizontal'],a/(a+abs(a-b)))
        require(0<u['reverse']<1 and 0<u['horizontal']<1)
    for moved in [2,0]:
        a = [r for r in stress if not moved or r['moved']==moved]
        near = [sum(r[k]>=.99 for r in a) for k in ('original','reverse','horizontal')]
        require(near==([162,163,172] if moved else [218,219,229]))
        print('Sensitivity, moved n and >=0.99 counts for 3D, reversed, projected:',moved,len(a),*near)
    graphs = list(records('geometry.csv','scene r2r nodes edges pairs rational'))
    require([x['scene'] for x in graphs]==list(range(1,73)))
    sizes = defaultdict(int)
    for r in refs.values():
        if r['dataset']==2:
            sizes[r['scene']]+=1
    for g in graphs:
        n,m = g['nodes'],g['edges']
        require(all(type(v)==int for v in g.values()))
        require(n>2 and 2<=m<=n*(n-1)//2)
        require(g['r2r']==sizes[g['scene']]>0)
        require(g['pairs']==m*(m-1)//2 and g['rational']==0)
    totals = [sum(g[k] for g in graphs) for k in 'r2r nodes edges pairs rational'.split()]
    require(totals==[5798,8596,17563,3125394,0])
    print('Scene counts for exact check, r2r nodes edges pairs rational:',*totals)
    print('Map-level existence and anonymous row membership require the local source replay.')


def integrity():
    path = HOME/'SHA256SUMS.txt'
    names = set()
    for line in path.read_text(encoding='ascii').splitlines():
        digest, name = line.split('  ')
        require(name not in names and name not in ('','..') and Path(name).name == name)
        names.add(name)
        f = HOME/name
        require(f.is_file() and not f.is_symlink() and hashlib.sha256(f.read_bytes()).hexdigest()==digest,name)
    require({p.name for p in HOME.iterdir() if p.is_file() and p!=path}==names,'unexpected or missing evidence file')
    print('SHA-256 matched',len(names),'files (excluding manifest)')


if __name__ == '__main__':
    require(len(sys.argv)==1)
    c = helper()
    synthetic(c)
    small(c)
    actual()
    integrity()
    print('PASS. Arithmetic and digests do not establish the historical evaluation configuration.')
