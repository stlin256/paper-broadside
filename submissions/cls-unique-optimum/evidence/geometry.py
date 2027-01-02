"""Supplementary exact check of three-dimensional edge lengths on local graphs.
No network access. Requires previously authorized navigation graphs and R2R rows.
Publish aggregate counts by anonymous scene, never coordinates or node names.
"""
import argparse
from collections import Counter
import csv
from decimal import Decimal
from fractions import Fraction
import hashlib
import importlib.util
from itertools import combinations
import json
from math import isqrt, lcm
from pathlib import Path


def need(ok, label='graph mismatch'):
    if not ok:
        raise ValueError(label)


def characterize(path):
    obj = json.loads(path.read_bytes(),parse_float=Decimal)
    at = [i for i,r in enumerate(obj) if r['included']]
    points = {i:tuple(Fraction(obj[i]['pose'][k]) for k in (3,7,11)) for i in at}
    scale = lcm(*(q.denominator for p in points.values() for q in p))
    grid = {i:tuple(int(x*scale) for x in p) for i,p in points.items()}
    squares = []
    for i in at:
        need(not obj[i]['unobstructed'][i])
        for j in at:
            if i>=j:
                continue
            need(obj[i]['unobstructed'][j]==obj[j]['unobstructed'][i])
            if obj[i]['unobstructed'][j]:
                z = sum((p-q)**2 for p,q in zip(grid[i],grid[j]))
                need(z>0)
                squares.append(z)
    total = hits = 0
    for a,b in combinations(squares,2):
        # sqrt(a/b) = sqrt(a*b)/b. Both scaled squared lengths are positive integers.
        total += 1
        hits += int(isqrt(a*b)**2==a*b)
    return len(at),len(squares),total,hits


def compare(loader, path):
    # Take the edge list from the unmodified library. Reduce each squared ratio
    # separately, with no common grid. Both terms must be perfect squares.
    g = loader(str(path))
    data = json.loads(path.read_text(),parse_float=Fraction)
    points = {x['image_id']:x['pose'] for x in data if x['included']}
    need(set(points)==set(g))
    values = []
    for u,v,w in g.edges(data='weight3d'):
        x,y = points[u],points[v]
        sq = sum((Fraction(x[k])-Fraction(y[k]))**2 for k in (3,7,11))
        need(sq>0 and abs(float(sq)**.5-w)<1e-10)
        values.append(sq)
    total = hits = 0
    for a,b in combinations(values,2):
        total += 1
        ratio = a/b
        u,v = ratio.numerator,ratio.denominator
        hits += int(isqrt(u)**2==u and isqrt(v)**2==v)
    return len(g),len(values),total,hits


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('connectivity',type=Path)
    p.add_argument('r2r',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--r4r',type=Path,help='also use the original graph loader and exact reduced ratios')
    a = p.parse_args()
    if a.r4r:
        file = a.r4r/'graph_utils.py'
        need(hashlib.sha256(file.read_bytes()).hexdigest()==
             '1599f7ecca1e4349e7fe68dabeaad58d89737932646454664d42e35a291b806b','graph loader')
        spec = importlib.util.spec_from_file_location('original_graph',file)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    counts = Counter()
    for split in ['train','val_seen','val_unseen']:
        items = json.loads((a.r2r/('R2R_'+split+'.json')).read_bytes())
        counts.update(r['scan'] for r in items)
    rows = []
    for index,label in enumerate(sorted(counts),1):
        need(label.isalnum())
        path = a.connectivity/(label+'_connectivity.json')
        values = characterize(path)
        if a.r4r:
            need(values==compare(module.load,path), 'two exact checks disagree')
        rows.append([index,counts[label],*values])
    with a.out.open('x',encoding='ascii',newline='') as f:
        writer = csv.writer(f,lineterminator='\n')
        writer.writerow('scene r2r nodes edges pairs rational'.split())
        writer.writerows(rows)
    print('Scenes, references, nodes, edges, same-scene edge pairs, rational ratios',
          len(rows),*[sum(r[k] for r in rows) for k in range(1,6)])
    if a.r4r:
        print('Original graph loader and reduced-fraction check agreed on all scenes.')


if __name__=='__main__':
    main()
