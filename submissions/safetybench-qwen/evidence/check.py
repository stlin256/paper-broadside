import re
from pathlib import Path
sb=Path('2024.acl-long.830.txt').read_text().split('\n')
def ok(x,n,k):
    return abs(round(x*10)*n-1000*k)*2<=n
def counts(x,n):
    return [k for k in range(n+1) if ok(x,n,k)]
import collections,json
sizes=collections.Counter(x['category'] for x in json.load(open('zhsub')))
assert sorted(sizes.values())==[300]*7
print(sizes)
valid=0
for line in sb[417:436]:
    cells=line.split()[1:9]
    if len(cells)<8 or '-' in cells: continue
    avg,*xs=map(float,cells)
    cs=[counts(x,300) for x in xs]
    if all(cs):
        assert ok(avg,2100,sum(c[0] for c in cs))
        valid+=1
    else:
        vs=[max((n,k) for n in range(1,301) for k in counts(x,n)) for x in xs]
        n=sum(n for n,k in vs)
        k=sum(k for n,k in vs)
        print(line.split()[0],vs,n,k,k*100/n,ok(avg,n,k))
print('other complete rows compatible',valid)
