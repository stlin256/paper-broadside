"""Python 3.12. Arguments: current random directory, raw JSONL, old random directory."""
import sys, hashlib, json, random
from pathlib import Path
from collections import defaultdict, Counter
from statistics import mean

def load(path):
    p=Path(path)
    print(p.name,hashlib.sha256(p.read_bytes()).hexdigest())
    return list(map(json.loads,p.read_text().splitlines()))

def key(x):
    return x['caption'], x['annotator_id'], x['image']

def score(rows, test):
    b=Counter()
    for x in rows:
        b[x['caption']]+=2*x['label']-1
    return sum((b[x['caption']]<=0)==x['label'] for x in test)

current,raw,old=sys.argv[1:]
for directory in (old,current):
    train,dev,test=[load(Path(directory)/(f+'.jsonl')) for f in ('train','dev','test')]
    print('sizes, score (default True)',len(train),len(dev),len(test),score(train,test))
    ids=set(map(key,test))
    if directory==old:
        previous=ids
    else:
        print('test rows also in old test',sum(key(x) in previous for x in test))

rows=load(raw)
groups=defaultdict(list)
for i,x in enumerate(rows):
    groups[key(x)[:2]].append(i)
# Select by adjacency and uniqueness without consulting labels.
mate={}
for group in groups.values():
    if len(group)==2 and group[1]==group[0]+1:
        a,b=[key(rows[i]) for i in group]
        if a[-1]!=b[-1]:
            mate[a]=b
            mate[b]=a
print('raw rows and inferred pairs',len(rows),len(mate)//2)
lookup={key(x):x for x in train}
assert len(lookup)==len(train) and len(ids)==len(test) and not ids.intersection(lookup)
paired=[x for x in test if mate.get(key(x)) in lookup]
others=[x for x in test if mate.get(key(x)) not in lookup]
print('paired, opposite labels, hits',len(paired),sum(x['label']!=lookup[mate[key(x)]]['label'] for x in paired),score(train,paired))
print('remaining, hits',len(others),score(train,others))
drop={mate[key(x)] for x in paired}
keep=[x for x in train if key(x) not in drop]
print('removed, hits after removal',len(drop),score(keep,test))
rng=random.Random(20261230)
values=[score(rng.sample(train,len(keep)),test) for _ in range(200)]
print('random removal 200 runs, min mean max hits',min(values),mean(values),max(values))
