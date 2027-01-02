"""Usage: python versions.py AAAI.pdf v1.pdf v2.pdf. Python 3.10+ and Poppler.
Only displayed data. Enumerate paired row replacements, not actual run histories.
"""
from decimal import Decimal as D, ROUND_HALF_UP
from hashlib import sha256
import itertools, re, sys, subprocess
from pathlib import Path

def read(p):
    print('SHA256',sha256(Path(p).read_bytes()).hexdigest())
    return subprocess.check_output(['pdftotext','-layout',p,'-']).decode()
def numbers(s):
    return [D(x) for x in re.findall(r'\d+\.\d+',s)]
def tbl(txt,n):
    return txt.split(f'Table {n}:')[1].split(f'Table {n+1}:')[0]
def gm(txt,n):
    return [numbers(s) for s in tbl(txt,n).splitlines()
            if 'G RAPH O RACLE' in s and len(numbers(s))==12]
def triple(a):
    return [tuple(a[i:i+3]) for i in range(0,len(a),3)]
def fraction(a):
    return [(m,h/100,k/100) for m,h,k in a]
def means(a):
    return [sum(col)/len(col) for col in zip(*a)]
def rounded(a):
    return tuple(x.quantize(D('.0001'),rounding=ROUND_HALF_UP) for x in a)
def report(txt):
    return triple(next(numbers(s) for s in txt.splitlines() if 'GraphOracle' in s and '0.4486' in s))
aa,v1,v2=map(read,sys.argv[1:])
target=report(aa)
assert len(target)==3 and target==report(v2)[:3]
old=[triple(gm(v1,8)[0]),fraction(zip(*gm(v1,9))),[r for line in gm(v1,10) for r in triple(line)]]
new=[fraction(triple(gm(v2,12)[0])),fraction(zip(*gm(v2,13))),[r for n in [14,15] for line in gm(v2,n) for r in triple(line)]]
names=[['WN18RR','FB15k237','NELL-995','YAGO3-10'],
       [f'{s}_V{i}' for s in ['WN18RR','FB15k237','NELL'] for i in range(1,5)],
       [f'{s}-{i}' for s in ['Nell','WK','FB'] for i in [100,75,50,25]]]
extra=[numbers(s)[-2:] for s in tbl(v2,16).splitlines() if len(numbers(s))==8]
assert len(extra)==29
# Follow 16/18/23 in the text, assigning Hetionet to the first group.
adds=[extra[:12],extra[12:18],extra[18:]]
def summary(a,b):
    rows=a+[(m,None,k) for m,k in b]
    return [sum(values)/len(values) for col in zip(*rows)
            if (values:=[x for x in col if x is not None])]
def fmt(a):
    return ' '.join(map(str,a))
options=[]
for j,name in enumerate(['Transductive','Entity Inductive','Fully Inductive']):
    a,b,e=old[j],new[j],adds[j]
    assert len(a)==len(b)==len(names[j])
    changes=[i for i in range(len(a)) if a[i]!=b[i]]
    print(name,'denominators',len(b)+len(e),len(b),len(b)+len(e))
    for i in changes: print(names[j][i],fmt(a[i]),'->',fmt(b[i]))
    options.append([(j,i) for i in changes])
    print('T2',fmt(target[j]),'v2 only',fmt(rounded(summary(b,e))))
    print('v2 minus T2',fmt(x-y for x,y in zip(summary(b,e),target[j])))
    if j<2:
        limit=(sum(x[1] for x in b)+sum(r[0] for r in e))/(len(b)+len(e))+D('.0005')
        print('Full-coverage H1 upper accounting for rounding:',limit)
    if j<2:
        moved=[extra[:11],extra[11:18]][j]
        print('T16 literal grouping',len(b)+len(moved),fmt(rounded(summary(b,moved))))
pairs=sum(options,[])
hits=[]; best=-1; tolerable=[]; literal=[]
for flags in itertools.product([0,1],repeat=len(pairs)):
    selected=[a.copy() for a in new]
    replaced=[]
    for (j,i),flag in zip(pairs,flags):
        if flag:
            selected[j][i]=old[j][i]
            replaced.append(names[j][i])
    metrics=[summary(a,e) for a,e in zip(selected,adds)]
    score=sum(x==y for group,t in zip(metrics,target) for x,y in zip(rounded(group),t))
    if all(abs(x-y)<=D(".00055") for group,t in zip(metrics,target) for x,y in zip(group,t)):tolerable.append(replaced)
    alt=[summary(a,e) for a,e in zip(selected,[extra[:11],extra[11:18],extra[18:]])]
    literal.append(sum(x==y for group,t in zip(alt,target) for x,y in zip(rounded(group),t)))
    if score>best: best=score;hits=[]
    if score==best:hits.append((replaced,metrics))
print('Candidates',2**len(pairs),'best score',best,'of 9; number of best solutions',len(hits))
for replaced,metrics in hits[:5]:
    print('v1 substitutions',replaced)
    for vals in metrics:print(fmt(vals),'->',fmt(rounded(vals)))
print('Passing conservative rounding tolerance:',tolerable)
print('Literal T16 grouping best exact cells:',max(literal))
# Cross-check four standard-model columns in the conference ablation table.
aa3=triple(next(numbers(x) for x in aa.splitlines() if 'G RAPH O RACLE' in x and len(numbers(x))==12))
for (j,i),t in zip([(2,0),(2,4),(2,8),(0,3)],aa3):
    assert new[j][i]==t
    print('AAAI Table 3 matches v2:',names[j][i],fmt(t))
