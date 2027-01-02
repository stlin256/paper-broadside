"""Post hoc weighting and argument order checks with the unmodified CLS.
Uses an authorized local R4R archive and the published numeric results.
"""
import argparse
from ast import literal_eval
from collections import defaultdict
import csv
import hashlib
import json
from pathlib import Path
import runpy

import networkx as nx

HERE = Path(__file__).resolve().parent


def need(ok, message='sensitivity input or score mismatch'):
    if not ok:
        raise ValueError(message)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('current','initial','graphs','archive','out'):
        p.add_argument(name,type=Path)
    a = p.parse_args()
    need(not a.out.exists() and not a.out.is_symlink(), "choose a new output file")
    lib = runpy.run_path(str(HERE/'replay.py'))
    cls,_,_,loader,_ = lib['load'](a.current.resolve(),a.initial.resolve())
    sample = cls(nx.grid_graph([3,4]))
    lines = (a.current/'cls.py').read_text().splitlines()
    ref,test = [literal_eval(lines[i].split(' = ',1)[1]) for i in (33,37)]
    print('Grid control, doctest order / signature order',sample(ref,test),sample(test,ref))
    by_key = defaultdict(list)
    with (HERE/'alternatives.csv').open(encoding='ascii',newline='') as file:
        for r in csv.DictReader(file):
            by_key[int(r['split']),int(r['row'])].append(r)
    hashes = {s:d for d,s in (t.split() for t in (HERE/'inputs.txt').read_text().splitlines())}
    grouped = defaultdict(list)
    for s,part in enumerate(['train','val_seen','val_unseen'],1):
        filename = 'R4R_'+part+'_enc.json'
        data = (a.archive/filename).read_bytes()
        need(hashlib.sha256(data).hexdigest()==hashes['archive/'+filename],filename)
        for row,guide in enumerate(json.loads(data),1):
            if (s,row) in by_key:
                grouped[guide['scan']].append((s,row,guide['path']))
    results = []
    for label in sorted(grouped):
        need(label.isalnum())
        graph = loader(a.graphs/(label+'_connectivity.json'))
        xyz = cls(graph,weight='weight3d')
        xy = cls(graph,weight='weight2d')
        def distance(seq):
            return sum(graph[u][v]['weight2d'] for u,v in zip(seq,seq[1:]))
        for s,row,ref in grouped[label]:
            offsets = [v for v in lib['permutations'](graph,ref) if v!=tuple(range(len(ref)))]
            need(len(offsets)==len(by_key[s,row]))
            for idx,(offset,x) in enumerate(zip(offsets,by_key[s,row]),1):
                pred = [ref[i] for i in offset]
                normal,back,horiz = xyz(pred,ref),xyz(ref,pred),xy(pred,ref)
                need(int(x['alternative'])==idx and float(x['original'])==normal)
                need((back==1)==(normal==1))
                results.append((s,row,idx,int(x['moved']),normal,back,horiz,
                                float(distance(ref)),float(distance(pred))))
    need(len(results)==sum(map(len,by_key.values())))
    results.sort()
    lib['table'](a.out,'split row alternative moved original reverse horizontal ref_xy pred_xy',results)
    for key in (2,0):
        sub = [x for x in results if not key or x[3]==key]
        print('moved',key,'n',len(sub))
        for j,name in enumerate(('3D as specified','3D reversed','2D projected'),4):
            print(name,'one, >= .99, >= .999, maximum',sum(x[j]==1 for x in sub),
                  sum(x[j]>=.99 for x in sub),sum(x[j]>=.999 for x in sub),max(x[j] for x in sub))


if __name__=='__main__':
    main()
