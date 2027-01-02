"""PIR-2026-000140. Exact-neighbour lookup on Squirrel. Standard library only.
Pass a local input directory. Use --fetch to populate missing files from
one pinned upstream commit. Each compressed file is verified before use.
"""
import argparse
import ast
import hashlib
import json
import random
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
from urllib.request import urlopen

REV = "f1fc0d14b3b019c562737240d06ec83b07d16a8f"
ROOT = "https://raw.githubusercontent.com/graphdml-uiuc-jlu/geom-gcn/" + REV + "/"
FILES = ["new_data/squirrel/out1_graph_edges.txt",
         "new_data/squirrel/out1_node_feature_label.txt"] + [
    f"splits/squirrel_split_0.6_0.2_{i}.npz" for i in range(10)]
DIGESTS = """
453d8e96754d68e2ab0a7ebb56f93506b59531d95abaec7a2b46fe1eae7c39cd
ac15ab755983717a187992eef8ce2017aae33ea444fd655b07e4662690dcc03a
f112b88d3354e86d164d4d915b6a1f695c10f0e01e3e6b9893fc7b09bb93191d
2486c687c8befb55930a6237f76f1d86ce2ba345782eda6157f4e752d05f304f
d62ff83862ad96022d3400dfc9b7ca405834ca62767319d97c36b3f02db978c0
af3d90e0b2718ac7417e10e8b5b382443667412e846cabc3cc4e4a592f4cedae
fbe848298bb72b88db0704050cf216e2a93c916540d577906f3e644b679a6a2c
cd04fab46a181151ddd97ce93c65fe79558fb79ffa230b62f488ebfaf5fdcd75
b9189f7903ca7556a025c54dd5be6c00ec5952d4299e71630bc9876157676412
ea7fb3ca5d5aa45b917b99fb7d64d4e87322b2b5303a0156c547aa3f1a6c8941
b43faa190ca6dd4885a39dfc2a93d59f56f5174f3567bdbc49b18dd9cd9b7fb4
529ade4b86fd191908a96011f25c454653083674b6d4f090b3fdd27af2d14f62
""".split()
N = 5201
SEEDS = 100


def inputs(cache, fetch):
    if fetch:
        cache.mkdir(parents=True, exist_ok=True)
    assert len(FILES) == len(DIGESTS)
    for path, digest in zip(FILES, DIGESTS):
        p = cache / Path(path).name
        if not p.exists() and fetch:
            with urlopen(ROOT + path, timeout=120) as reply:
                data = reply.read(23000000)
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError("Unexpected download: " + p.name)
            with p.open("xb") as f:
                f.write(data)
        if hashlib.sha256(p.read_bytes()).hexdigest() != digest:
            raise ValueError("Unexpected input: " + p.name)
        yield p


def graph(edges, labels):
    y = [None] * N
    with labels.open() as f:
        next(f)
        for line in f:
            node, _, label = line.split()
            assert y[int(node)] is None
            y[int(node)] = int(label)
    assert set(y) == set(range(5))
    nb = [set() for _ in range(N)]
    with edges.open() as f:
        next(f)
        for line in f:
            a,b = map(int, line.split())
            if a != b:
                nb[a].add(b)
                nb[b].add(a)
    assert all(nb)
    keys = [frozenset(s) for s in nb]
    groups = defaultdict(list)
    for v, key in enumerate(keys):
        groups[key].append(v)
    return y, keys, list(groups.values())


def read_split(path):
    # All 30 arrays in the pinned archives are 1D uint8, NPY v1.0.
    split = []
    with zipfile.ZipFile(path) as archive:
        for part in ('train', 'val', 'test'):
            array = archive.read(part + '_mask.npy')
            assert array[:8] == b'\x93NUMPY\x01\x00'
            end = 10 + int.from_bytes(array[8:10], 'little')
            header = ast.literal_eval(array[10:end].decode('ascii'))
            assert header['descr'] == '|u1' and header['shape'] == (N,)
            mask = array[end:]
            assert len(mask) == N and set(mask) == {0,1}
            split.append([v for v,bit in enumerate(mask) if bit])
    return split


def mode(hist):
    return min(hist, key=lambda v: (-hist[v],v))


def evaluate(y, keys, split, isolated=False):
    train, val, test = split
    assert sorted(train+val+test) == list(range(len(y)))
    if isolated:
        a, b, c = ({keys[v] for v in ids} for ids in split)
        assert not (a & b or a & c or b & c)
    votes = defaultdict(Counter)
    for v in train:
        votes[keys[v]][y[v]] += 1
    fallback = mode(Counter(y[v] for v in train))
    pred = {key: mode(hist) for key,hist in votes.items()}
    found = matched = correct = prior = 0
    for v in test:
        prior += int(y[v] == fallback)
        if keys[v] in pred:
            found += 1
            matched += int(pred[keys[v]] == y[v])
        correct += int(pred.get(keys[v],fallback) == y[v])
    if isolated:
        assert found == matched == 0 and correct == prior
    return dict(n=len(test), found=found, exact_correct=matched,
                correct=correct, majority_correct=prior, majority=fallback)


def partition(groups, y, seed, stratified):
    # No scores enter assignment. With stratification, labels are used only
    # to fix class counts at split construction, never by test-time lookup.
    rng = random.Random(seed)
    if stratified:
        capacity = []
        for c in range(5):
            # Largest remainders for 60/20/20. Ties: train, validation, test.
            q = [y.count(c)*w for w in (3,1,1)]
            sizes = [n//5 for n in q]
            for j in sorted(range(3),key=lambda j: -(q[j]%5))[:y.count(c)-sum(sizes)]:
                sizes[j] += 1
            capacity.append(sizes)
    else:
        capacity = [[2496,1664,1041]]
    split = [[],[],[]]
    multi = [g for g in groups if len(g)>1]
    singles = [g[0] for g in groups if len(g)==1]
    rng.shuffle(multi)
    for g in multi:
        need = Counter(y[v] for v in g) if stratified else {0:len(g)}
        # Choose a bin in proportion to remaining places among bins that fit.
        bins = [j for j in range(3) if all(capacity[c][j]>=a for c,a in need.items())]
        assert bins
        j = rng.choices(bins, weights=[sum(row[k] for row in capacity) for k in bins])[0]
        split[j].extend(g)
        for c,a in need.items():
            capacity[c][j]-=a
    rng.shuffle(singles)
    for c, (a,b,d) in enumerate(capacity):
        pool = [v for v in singles if not stratified or y[v] == c]
        assert len(pool) == a+b+d
        for part,ids in zip(split,(pool[:a],pool[a:a+b],pool[a+b:])):
            part.extend(ids)
    return split


def paired_control(grouped,y,seed):
    # Within each class, reassign individual pages while keeping the exact
    # counts in train/val/test and hence the identical majority fallback.
    rng = random.Random(10000+seed)
    result = [[],[],[]]
    for c in range(5):
        pool = [i for i,v in enumerate(y) if v == c]
        rng.shuffle(pool)
        pos = 0
        for ids,out in zip(grouped,result):
            n = sum(y[v] == c for v in ids)
            out.extend(pool[pos:pos+n])
            pos += n
        assert pos == len(pool)
    return result


def summary(rows):
    totals = {k:sum(r[k] for r in rows)
              for k in ['n','found','exact_correct','correct','majority_correct']}
    assert len({r['n'] for r in rows}) == 1
    rates = [100*r['correct']/r['n'] for r in rows]
    return dict(splits=len(rows), totals=totals,
                accuracy_pct=round(100*totals['correct']/totals['n'],6),
                exact_only_pct=round(100*totals['exact_correct']/totals['n'],6),
                majority_pct=round(100*totals['majority_correct']/totals['n'],6),
                min_max_pct=[round(f(rates),6) for f in [min,max]],
                majority_class_counts=dict(sorted(Counter(r['majority'] for r in rows).items())))


def main(cache, fetch):
    assert mode(Counter([3,2])) == 2
    toy = evaluate([2,0,0,2,1], ["ab","a","b","ab","ac"], [[0,1,2],[],[3,4]])
    assert (toy['found'],toy['exact_correct'],toy['majority_correct']) == (1,1,0)
    edges,labels,*masks = inputs(cache,fetch)
    y, keys, groups = graph(edges,labels)
    public = [read_split(f) for f in masks]
    assert all(list(map(len,s)) == [2496,1664,1041] for s in public)
    baseline = [evaluate(y,keys,s) for s in public]
    out = dict(case='PIR-2026-000140', commit=REV, pages=len(y), groups=len(groups),
               singletons=sum(len(g)==1 for g in groups), largest=max(map(len,groups)),
               public=summary(baseline), public_by_split=baseline)
    for stratified in [False, True]:
        blocked, control = [], []
        for seed in range(SEEDS):
            g = partition(groups,y,seed,stratified)
            p = paired_control(g,y,seed)
            assert all(Counter(y[i] for i in x)==Counter(y[i] for i in z)
                       for x,z in zip(g,p))
            blocked.append(evaluate(y,keys,g,True))
            control.append(evaluate(y,keys,p))
            assert blocked[-1]['majority_correct'] == control[-1]['majority_correct']
        out['class_60_20_20' if stratified else 'public_sizes'] = dict(
            sizes=list(map(len,g)),grouped=summary(blocked),paired=summary(control),
            paired_wins=sum(b['correct']>a['correct'] for a,b in zip(blocked,control)),
            by_seed_columns=['group_majority','group_correct','paired_found',
                             'paired_exact_correct','paired_correct'],
            by_seed=[[a['majority'],a['correct'],b['found'],b['exact_correct'],b['correct']]
                     for a,b in zip(blocked,control)])
    return out


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run without -O to keep validation active')
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('cache',type=Path)
    cli.add_argument('--fetch',action='store_true')
    args = cli.parse_args()
    print(json.dumps(main(args.cache,args.fetch),ensure_ascii=False,indent=1))
