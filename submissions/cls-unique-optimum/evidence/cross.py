"""Second calculation on authorized local graphs and a separate R4R release.
No NetworkX or Google source is used here. No route or scene names are exported.
"""
import argparse
from collections import Counter, defaultdict
import csv
from functools import lru_cache
import hashlib
from heapq import heappop, heappush
import itertools
import json
import math
from pathlib import Path

PARTS = ('train', 'val_seen', 'val_unseen')


def need(test, reason='comparison failed'):
    if not test:
        raise ValueError(reason)


def sha(f):
    with f.open('rb') as h:
        return hashlib.file_digest(h, 'sha256').hexdigest()


def graph(f):
    raw = json.loads(f.read_bytes())
    xyz = {x['image_id']: tuple(x['pose'][i] for i in (3, 7, 11)) for x in raw if x['included']}
    g = {u: {} for u in xyz}
    for x in raw:
        u = x['image_id']
        if u not in g:
            continue
        for ok, other in zip(x['unobstructed'], raw, strict=True):
            v = other['image_id']
            if ok and v in g:
                g[u][v] = math.dist(xyz[u], xyz[v])
    need(all(g[v].get(u) == w and w > 0 for u in g for v,w in g[u].items()))
    return g


def dijkstra(g, start):
    answer = {start: 0.0}
    queue = [(0.0, start)]
    while queue:
        length, node = heappop(queue)
        if length > answer[node]:
            continue
        for nex, wt in g[node].items():
            score = length + wt
            if score < answer.get(nex, math.inf):
                answer[nex] = score
                heappush(queue, (score, nex))
    return answer


def count(g, r):
    """Subset dynamic programming on the induced subgraph, without listing paths."""
    targets = {v:i for i,v in enumerate(r)}
    n = len(r)
    adj = [[targets[w] for w in g[u] if w in targets] for u in r]
    # (used, end) -> count. Do not visit the destination until the end.
    state = {(1, 0):1}
    for _ in range(n-2):
        following = defaultdict(int)
        for (mask, u), ways in state.items():
            for v in adj[u]:
                if v != n-1 and not mask & (1 << v):
                    following[mask | (1 << v), v] += ways
        state = following
    total = sum(k for (_, u), k in state.items() if n-1 in adj[u])
    need(total >= 1)
    return total - 1


def path_digest(items):
    h = hashlib.sha256()
    for x in items:
        v = [x['scan'], x['path_id'], x['first_path_id'], x['second_path_id'],
             x['path'], len(x['instructions'])]
        h.update(json.dumps(v, separators=(',', ':')).encode('ascii') + b'\n')
    return h.hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for k in ('graphs','r2r','archive','scored','out'):
        p.add_argument(k, type=Path)
    args = p.parse_args()
    args.out.mkdir(exist_ok=False, parents=True)
    fingerprints = {s:d for d,s in (t.split() for t in (args.scored/'data.sha256').read_text().splitlines())}
    with (args.scored/'references.csv').open() as f:
        refs = {(int(x['dataset']), int(x['split']), int(x['row'])):x for x in csv.DictReader(f)}
    joins, slips = [], []
    graph_cache, hashes = {}, {}
    for split, part in enumerate(PARTS, 1):
        source = args.r2r / ('R2R_' + part + '.json')
        need(fingerprints['R2R/'+source.name] == sha(source))
        base = json.loads(source.read_bytes())
        file = args.archive / ('R4R_' + part + '_enc.json')
        hashes[file.name] = sha(file)
        extended = json.loads(file.read_bytes())
        digest = path_digest(extended)
        need(digest == fingerprints['routes/R4R_'+part], 'different ordered route fingerprints')
        print('R4R',part,len(extended),'ordered fingerprint',digest,flush=True)
        @lru_cache(maxsize=1)
        def get_graph(s):
            need(s.isalnum())
            f = args.graphs / (s + '_connectivity.json')
            need(sha(f) == fingerprints['connectivity/'+f.name])
            g = graph(f)
            graph_cache[s] = len(g)
            return g, {u:dijkstra(g,u) for u in g}
        by_scene = defaultdict(list)
        for i,x in enumerate(base, 1):
            by_scene[x['scan']].append(x)
        possible, eq, delta = set(), 0, math.inf
        for s, values in by_scene.items():
            g,d = get_graph(s)
            for a,b in itertools.product(values, repeat=2):
                meters = d[a['path'][-1]][b['path'][0]]
                gap = abs(meters-3)
                delta = min(delta, gap)
                eq += gap == 0
                if meters <= 3:
                    key = s, a['path_id'], b['path_id']
                    need(key not in possible)
                    possible.add(key)
        observed = {(x['scan'],x['first_path_id'],x['second_path_id']) for x in extended}
        need(possible == observed and len(possible) == len(extended), 'join membership')
        need(delta > 1e-10, 'threshold could be sensitive to floating-point rounding')
        counts = []
        for ds, rows in ((2,base),(4,extended)):
            nt = diff = total = 0
            grouped = defaultdict(list)
            for i,x in enumerate(rows,1):
                grouped[x['scan']].append((i,x))
            for s, cases in grouped.items():
                g,d = get_graph(s)
                for index,x in cases:
                    ref = refs.pop((ds,split,index))
                    r = x['path']
                    meters = math.fsum(g[u][v] for u,v in zip(r, r[1:]))
                    shortest = d[r[0]][r[-1]]
                    need(abs(meters-float(ref['meters'])) < 1e-10)
                    need(abs(shortest-float(ref['shortest'])) < 1e-10)
                    need(len(x['instructions']) == int(ref['instructions']))
                    need(len(r) == int(ref['points']))
                    is_simple = len(r) == len(set(r))
                    need(is_simple == int(ref['simple']))
                    if ds == 2:
                        need(abs(meters - x['distance']) <= .00500001, 'reference vs supplied distance')
                        if meters-shortest > 1e-8:
                            # A deletion is not a reordering of the full set of nodes.
                            direct = []
                            for j in range(1,len(r)-1):
                                if r[j+1] in g[r[j-1]]:
                                    skip = r[:j]+r[j+1:]
                                    v = math.fsum(g[u][v] for u,v in zip(skip,skip[1:]))
                                    direct.append(v)
                            slips.append((split, index, x['distance'], meters, shortest,
                                          int(any(abs(v-shortest) < 1e-10 for v in direct))))
                    if is_simple:
                        ways = count(g, r)
                        need(ways == int(ref['reorderings']), 'DP vs DFS')
                        nt += 1
                        total += ways
                        diff += int(ways > 0)
            counts.extend((len(rows), nt, diff, total))
        print('Split, joins, exact 3m, min |distance-3|, base and spliced counts',
              split,len(possible),eq,delta,*counts,flush=True)
        joins.append([split,len(possible),eq,delta]+counts)
        del extended
    need(not refs)
    for name,header,rows in [
        ('joins.csv', 'split matched at_three nearest_gap r2r simple2 changed2 orders2 r4r simple4 changed4 orders4', joins),
        ('longer.csv','split row recorded meters shortest skip_one', sorted(slips)),
    ]:
        with (args.out/name).open('x',newline='') as stream:
            out = csv.writer(stream,lineterminator='\n')
            out.writerow(header.split())
            out.writerows(rows)
    (args.out/'archive.sha256').write_text(''.join(v+'  '+k+'\n' for k,v in sorted(hashes.items())))
    print('Graphs checked / R2R longer than shortest',len(graph_cache),len(slips))


if __name__ == '__main__':
    main()
