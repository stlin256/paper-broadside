"""Exact-neighborhood lookup. Offline. Python 3.12 + numpy 2.3.5.
Input: root of graphdml-uiuc-jlu/geom-gcn at f1fc0d14b3b019c562737240d06ec83b07d16a8f.
"""
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np

COMMIT = 'f1fc0d14b3b019c562737240d06ec83b07d16a8f'


def check(ok):
    if not ok:
        raise ValueError('Input or consistency check failed')


def vote(values):
    counts = Counter(values)
    return min(counts, key=lambda label: (-counts[label], label))


def predict(keys, known, test):
    # No test or validation labels passed here.
    index = defaultdict(list)
    for i, c in known.items():
        if keys[i]:
            index[keys[i]].append(c)
    mode = vote(known.values())
    memo = {k: vote(v) for k, v in index.items()}
    return mode, {i: memo[keys[i]] for i in test if keys[i] in memo}


def score(keys, known, test, y):
    mode, hits = predict(keys, known, test)
    right = sum(c == y[i] for i, c in hits.items())
    rest = sum(mode == y[i] for i in test if i not in hits)
    return dict(hit=len(hits), hit_right=right, miss_right=rest, correct=right+rest,
                mode=mode, majority_right=sum(mode == y[i] for i in test))


def masks(path, n):
    with np.load(path, allow_pickle=False) as f:
        a = np.stack([f[s+'_mask'] for s in ('train','val','test')])
    check(a.shape == (3, n) and np.isin(a, (0,1)).all() and (a.sum(axis=0) == 1).all())
    return [np.flatnonzero(x).tolist() for x in a]


def graph(root, d):
    paths = {}
    def read(rel):
        p = root / rel
        paths[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
        return p
    def rows(name):
        return read('new_data/'+d+'/out1_'+name+'.txt').read_text().splitlines()[1:]
    labels = {}
    for s in rows('node_feature_label'):
        i, _, c = s.split('\t')
        check(int(i) not in labels)
        labels[int(i)] = int(c)
    n = len(labels)
    check(sorted(labels) == list(range(n)) and set(labels.values()) == set(range(5)))
    y = [labels[i] for i in range(n)]
    raw = set(tuple(map(int, s.split())) for s in rows('graph_edges'))
    simple = {(i,j) for u,v in raw if u != v for i,j in ((u,v),(v,u))}
    graph_edges, typed = set(), {}
    with read(f'structural_neighborhood/outf_nodes_space_relation_{d}_poincare.txt').open() as f:
        next(f)
        for line in f:
            ends, space, rel = line.split()
            a,b = map(int, ends.split(','))
            if space == 'graph':
                graph_edges.add((a,b))
            typed[a,b] = (space, int(rel))
    check(simple == graph_edges)
    # Last relation per ordered edge, remove self, keep original node IDs.
    keys = {name: [set() for _ in y] for name in
            ('simple', 'outgoing', 'combined_out', 'combined_in', 'typed_in')}
    for a,b in raw:
        if a != b:
            keys['outgoing'][a].add(b)
            keys['simple'][a].add(b)
            keys['simple'][b].add(a)
    for (a,b), kind in typed.items():
        if a != b:
            keys['combined_out'][a].add(b)
            keys['combined_in'][b].add(a)
            keys['typed_in'][b].add((a, kind))
    keys = {k:list(map(frozenset, v)) for k,v in keys.items()}
    check(all(keys['simple']))
    splits = [masks(read(f'splits/{d}_split_0.6_0.2_{i}.npz'), n) for i in range(10)]
    return y, keys, splits, dict(nodes=n, raw_edges=len(raw), graph_pairs=len(simple),
                                combined_pairs=sum(map(len,keys['combined_in'])), sha256=paths)


def summarize(rows, name):
    mean = lambda f: round(sum(f(r[name])/r['test'] for r in rows)*100/len(rows), 6)
    return dict(accuracy=mean(lambda x:x['correct']), floor=mean(lambda x:x['hit_right']),
                coverage=mean(lambda x:x['hit']), majority=mean(lambda x:x['majority_right']),
                sums={k:sum(r[name][k] for r in rows) for k in ('hit','hit_right','miss_right','correct')})


def run(root, d):
    y, keys, splits, meta = graph(root,d)
    K = keys['simple']
    rows = []
    for s, (train, val, test) in enumerate(splits):
        known = {i:y[i] for i in train}
        row = dict(split=s, train=len(train), val=len(val), test=len(test))
        for name, kk in keys.items():
            row[name] = score(kk,known,test,y)
        # Remove every train node matching any test key. Keep test fixed.
        banned = {K[i] for i in test}
        keep = {i:c for i,c in known.items() if K[i] not in banned}
        row['removed'] = len(known)-len(keep)
        row['blocked'] = score(K,keep,test,y)
        check(row['blocked']['hit'] == 0)
        # Negative controls: shuffle labels, or delete the same count per class at random.
        rng = np.random.default_rng(1000+s)
        pools = [[i for i in train if y[i] == c] for c in range(5)]
        counts = Counter(keep.values())
        shuffle, random_delete = [], []
        for _ in range(30):
            fake = dict(zip(train,rng.permutation(list(known.values())).tolist()))
            shuffle.append(score(K,fake,test,y)['correct'])
            retained = {i:y[i] for c,pool in enumerate(pools)
                        for i in rng.choice(pool,counts[c],replace=False).tolist()}
            check(Counter(retained.values()) == counts)
            random_delete.append(score(K,retained,test,y)['correct'])
        row['shuffle_correct'] = shuffle
        row['random_delete_correct'] = random_delete
        rows.append(row)
    # Synthetic splits, not the authors' seeds. Round to nearest within class.
    fresh = []
    for seed in range(10):
        rng = np.random.default_rng(seed)
        train, test = [], []
        for c in range(5):
            ids = rng.permutation([i for i,v in enumerate(y) if v==c]).tolist()
            train += ids[:round(.6*len(ids))]
            test += ids[-round(.2*len(ids)):]
        check(not set(train).intersection(test))
        fresh.append(dict(seed=seed, train=len(train), test=len(test), val=len(y)-len(train)-len(test),
                          simple=score(K,{i:y[i] for i in train},test,y)))
    summary = {k:summarize(rows,k) for k in [*keys, 'blocked']}
    for k in ('shuffle','random_delete'):
        summary[k] = round(100*np.mean([np.mean(r[k+'_correct'])/r['test'] for r in rows]),6)
    summary['fresh_60_20_20'] = summarize(fresh,'simple')
    return dict(meta=meta, percent_and_counts=summary, splits=rows, fresh=fresh)


if __name__ == '__main__':
    # Only one member changes. Vote for class 2 when equal, else fall back to 0.
    toy = [frozenset(x) for x in [(5,6),(5,),(6,),(5,6),(5,7)]]
    check(predict(toy,{0:2,1:0,2:0},[3,4]) == (0,{3:2}))
    print(json.dumps(dict(commit=COMMIT, datasets={d:run(Path(sys.argv[1]),d)
                    for d in ('squirrel','chameleon')}),indent=2))
