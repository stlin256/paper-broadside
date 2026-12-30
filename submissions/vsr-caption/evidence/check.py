"""Python 3.10+. Pass path to data/splits in cambridgeltl/visual-spatial-reasoning."""
import json, sys, hashlib, random, statistics
from pathlib import Path
from collections import Counter

root=Path(sys.argv[1])
def read(split,part):
    path=root/split/(part+'.jsonl')
    print(split,part,hashlib.sha256(path.read_bytes()).hexdigest())
    return [json.loads(line) for line in path.read_text().splitlines()]

def fit(captions,labels):
    balance=Counter()
    for c,y in zip(captions,labels):
        balance[c]+=2*y-1
    return balance

for split in ('random','zeroshot'):
    train,dev,test=[read(split,s) for s in ('train','dev','test')]
    caps=[x['caption'] for x in train]
    imgs={x['image'] for x in train}
    pairs={(x['image'],x['caption']) for x in train}
    y=[x['label'] for x in train]
    assert 2*sum(y)>len(y)
    b=fit(caps,y)
    counts=Counter(caps)
    print('train positive, total',sum(y),len(y))
    for part in (dev,test):
        # No image, ID, test label, or other test example used by this rule.
        pred=[int(b[x['caption']]<=0) for x in part]
        truth=[x['label'] for x in part]
        hit=[i==j for i,j in zip(pred,truth)]
        print('correct, total, always true, ties false, ordinary majority',
              sum(hit),len(hit),sum(truth),
              sum(int(b[x['caption']]<0)==x['label'] for x in part),
              sum(int(b[x['caption']]>=0)==x['label'] for x in part))
        for group,mask in [
            ('seen caption',[counts[x['caption']]>0 for x in part]),
            ('non-tie',[b[x['caption']]!=0 for x in part]),
            ('seen once',[counts[x['caption']]==1 for x in part]),
            ('image unseen',[x['image'] not in imgs for x in part]),
            ('same image-caption pair',[(x['image'],x['caption']) in pairs for x in part])]:
            print(group,sum(v and m for v,m in zip(hit,mask)),sum(mask))
    if split=='random':
        rng=random.Random(20261230)
        control=[]
        for _ in range(1000):
            shuffled=y.copy()
            rng.shuffle(shuffled)
            scores=fit(caps,shuffled)
            control.append(sum(int(scores[x['caption']]<=0)==x['label'] for x in test)/len(test))
        print('shuffled train labels: mean, maximum',statistics.mean(control),max(control))
