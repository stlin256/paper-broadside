"""Optional standard-library recalculation on authorized local trajectories.
Read private maps / guide / follower / predictions. Print only aggregate errors.
No simulator, graph library, model weights, or network calls.
"""
import argparse
from collections import defaultdict
import csv
import gzip
from heapq import heappush,heappop
import json
from math import dist,exp,fsum,inf,isfinite
from pathlib import Path


def need(ok,reason='path mismatch'):
    if not ok:
        raise ValueError(reason)


def graph(path):
    raw = json.loads(path.read_bytes())
    xyz = {i:tuple(d['pose'][k] for k in (3,7,11)) for i,d in enumerate(raw) if d['included']}
    names = {i:raw[i]['image_id'] for i in xyz}
    adj = {names[i]:{} for i in xyz}
    need(len(adj)==len(xyz))
    for i in xyz:
        for j,visible in enumerate(raw[i]['unobstructed']):
            if visible and j in xyz:
                need(raw[j]['unobstructed'][i])
                length = dist(xyz[i],xyz[j])
                need(length>0)
                adj[names[i]][names[j]]=length
    return adj


def distances(g):
    cache = {}
    def get(source,target):
        if source not in cache:
            best = {source:0.}
            queue = [(0.,source)]
            while queue:
                d,u = heappop(queue)
                if d!=best[u]:
                    continue
                for v,w in g[u].items():
                    new = d+w
                    if new<best.get(v,inf):
                        best[v]=new
                        heappush(queue,(new,v))
            cache[source]=best
        return cache[source][target]
    return get


def warp(ref,walk,d):
    prev = [0.] + [inf]*len(walk)
    for u in ref:
        now = [inf]
        for j,v in enumerate(walk):
            now.append(d(u,v)+min(now[-1],prev[j],prev[j+1]))
        prev = now
    return exp(-prev[-1]/(3*len(ref)))


def aligned(rows,key):
    result = {}
    for row in rows:
        k = row[key]
        need(k not in result,'duplicate')
        result[k]=row
    return result


def check_one(ref,walk,g,d,row,errors):
    need(ref[0]==walk[0])
    def length(seq):
        return fsum(g[x][y] for x,y in zip(seq,seq[1:]))
    D,R,P,ne = d(ref[0],ref[-1]),length(ref),length(walk),d(ref[-1],walk[-1])
    s = int(ne<3)
    norm = warp(ref,walk,d)
    need(D>.01 and R>=D-1e-10)
    values = dict(ref_steps=len(ref)-1,steps=len(walk)-1,same=int(walk==ref),
                  ref_gaps=0,pred_gaps=0,D=D,R=R,P=P,ne=ne,success=s,
                  original=s*min(1.,R/P) if P else s,
                  shortest=s*min(1.,D/P) if P else s,ndtw=norm,sdtw=s*norm)
    for key,value in values.items():
        delta = abs(float(row[key])-value)
        need(isfinite(delta) and delta<1e-9,'check '+key)
        errors[key]=max(errors[key],delta)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('graphs','rxr','predictions','scored'):
        p.add_argument(name,type=Path)
    p.add_argument('--limit',type=int,default=0)
    a = p.parse_args()
    need(a.limit>=0)
    columns = {}
    for source in ['model','reference','followers']:
        with (a.scored/(source+'.csv')).open(encoding='ascii',newline='') as file:
            rows = list(csv.DictReader(file))
        columns[source] = {(int(r['split']),int(r['id'])):r for r in rows}
        need(len(rows)==len(columns[source]))
    processed = set()
    for sid,part,n in [(1,'seen',8813),(2,'unseen',13652)]:
        def read(role):
            with gzip.open(a.rxr/('rxr_val_'+part+'_'+role+'.jsonl.gz'),'rb') as file:
                return aligned(map(json.loads,file),'instruction_id')
        guide, human = read('guide'),read('follower')
        need(len(guide)==n and guide.keys()==human.keys() and a.limit<=n)
        file = a.predictions/('submit_val_'+part+'.json')
        predicted = aligned(json.loads(file.read_bytes()),'instr_id')
        ids = sorted(guide)[:a.limit or n]
        keys = {i:str(guide[i]['path_id'])+'_'+str(i) for i in ids}
        need(set(predicted)==set(keys.values()),'coverage')
        by_scene = defaultdict(list)
        for i in ids:
            by_scene[guide[i]['scan']].append(i)
        errors = defaultdict(float)
        for scene,members in by_scene.items():
            need(scene.isalnum())
            g = graph(a.graphs/(scene+'_connectivity.json'))
            lookup = distances(g)
            for i in members:
                ref = guide[i]['path']
                model = [v[0] for v in predicted[keys[i]]['trajectory']]
                variants = [('model',model),('reference',ref),('followers',human[i]['path'])]
                for kind,walk in variants:
                    check_one(ref,walk,g,lookup,columns[kind][sid,i],errors)
                processed.add((sid,i))
        print('Trace check',part,len(ids),'x 3 paths. Maximum absolute differences')
        for fields in ['D R P ne','original shortest ndtw sdtw']:
            print(*[k+'='+format(errors[k],'.3g') for k in fields.split()])
    need(processed==set(columns['model']))
    if not a.limit:
        need(all(processed==set(table) for table in columns.values()))
    print('PASS. Valid starting points and edges. Same inputs, separate numerical implementation.')


if __name__=='__main__':
    main()
