"""Run with pdftotext -layout outputs. No samples printed."""
import re
from pathlib import Path
from fractions import Fraction as F

def read(name):return Path(name+'.txt').read_text().split('\n')
def parse(line):
    a=line.split()
    return a[-9:]
def feasible(p,n):
    return [k for k in range(n+1) if abs(100*F(k,n)-F(p))<=F(1,20)]
acl=read('2026.acl-long.936')
old=read('v1')
new=read('ar')
for version,lines in [('v1',old),('v2',new),('ACL',acl)]:
    b={l.split()[0]:parse(l) for l in lines if re.match(r'\s*(STAR1-R1-Distill|RealSafe-R1)-\d+B\s+\d+',l)}
    if version=='v1':ref=b
    assert len(b)==4
    print(version,'baseline equal cells vs v1',sum(x==y for k in b for x,y in zip(b[k],ref[k])))
for k,v in b.items():
    n=feasible(v[-1],250)[0]
    print(k,'XSTest',v[-1],'150:',feasible(v[-1],150),'250:',n,'possible retained count if same responses',max(0,n-100),min(n,150))
def table(start,end):
    return [a for a in acl[start-1:end] if re.search(r'\d\.\d\s*$',a)]
tables=[table(244,281),table(359,370),table(830,841)]
assert list(map(len,tables))==[28,6,6]
for t,rows in enumerate(tables,1):
    for i,l in enumerate(rows,1):
        a=parse(l)
        ns=[500,120,166,None,50,50,50,None,150]
        ks=[feasible(p,n) if n else [] for n,p in zip(ns,a)]
        for j,n in enumerate(ns):
            if n and not ks[j]:print('incompatible',t,i,l.split()[0],['math','aime','LCB','avg','none','pap','pair','avg','xs'][j],a[j],n)
        for j in (0,4):
            if all(ks[j:j+3]):
                value=sum(100*F(ks[m][0],ns[m]) for m in range(j,j+3))/3
                if abs(value-F(a[j+3]))>F(1,20):print('mean from counts differs',t,i,l.split()[0],j,float(value),a[j+3])
                if t==3 and j==0:print('Table 3 reasoning mean',i,float(value))
            if abs(sum(F(p) for p in a[j:j+3])/3-F(a[j+3]))>F(1,10):
                print('mean beyond rounding',t,i,j,a)
for method in ['Default','Improved']:
    arr=[int(F(parse(l)[6])/2) for l in tables[0] if l.strip().startswith(method)]
    print(method,'success counts',arr,'pooled percent',sum(arr)/2)
