"""python audit.py AAAI.pdf v2.pdf   (PyMuPDF + Poppler pdftotext)."""
from pathlib import Path
from hashlib import sha256
from statistics import mean
import sys, subprocess, re, fitz
def read(path):
    print('SHA256',sha256(Path(path).read_bytes()).hexdigest())
    return subprocess.check_output(['pdftotext','-layout',path,'-']).decode()
aa,v=map(read,sys.argv[1:])
def nums(line):return list(map(float,re.findall(r'\d+\.\d+',line)))
def table(i):return v.split('Table %d:'%i)[1].split('Table %d:'%(i+1))[0]
def rows(txt,key,n):return [nums(s) for s in txt.splitlines() if key in s and len(nums(s))==n]
def triples(row):return [row[i:i+3] for i in range(0,len(row),3)]
def base(m,h,k):return m,h/100,k/100
names=['Transductive','Entity Inductive','Fully Inductive']
main={}
for key in ['GraphOracle','Supervised SOTA']:
    x=rows(aa,key,9)[0]
    assert x==rows(v,key,12)[0][:9]
    main[key]=triples(x)
g='G RAPH O RACLE'
extra=[nums(s) for s in table(16).splitlines() if len(nums(s))==8]
assert len(extra)==29
def core(go):
    trans=[base(*triples(rows(table(12),g if go else k,12)[0])[i]) for i,k in enumerate(['one-shot-subgraph','AdaProp','AdaProp','one-shot-subgraph'])]
    key=g if go else 'KG-ICL'
    ent=[base(*row) for row in zip(*rows(table(13),key,12))]
    full=[z for i in (14,15) for a in rows(table(i),key,12) for z in triples(a)]
    assert list(map(len,[trans,ent,full]))==[4,12,12]
    return trans,ent,full
# Figure 2, vector bar heights. Calibrate from the five labelled 0.2 through 1.0 gridlines.
doc=fitz.open(sys.argv[2]);page=doc[4]
draw=page.get_drawings()
grid=sorted([x['rect'].y0 for x in draw if x['rect'].width>400 and x['rect'].height==0 and 55<x['rect'].y0<124])
assert len(grid)==5
scale=(grid[-1]-grid[0])/.8
rects=sorted([x['rect'] for x in draw if abs(x['rect'].width-1.90)<.01 and abs(x['rect'].y1-138.873)<.02],key=lambda r:r.x0)
assert len(rects)==134
values=[1-(r.y0-grid[0])/scale for r in rects]
print('Largest absolute distance to nearest 0.001',max(abs(x-round(x,3)) for x in values))
left,right=[[round(x,3) for x in values[i::2]] for i in (0,1)]
labels=page.get_text().splitlines()[:57]
assert labels[42]=='WK-100' and labels[54]=='Metafam'
for side in (left,right):print('Figure 2 overall mean excluding Average, plotted Average:',mean(side[:66]),side[66])
# Reorder x labels to match the appendix. Use dataset counts 16/18/23, not plot separators.
orders=[list(range(16)),[*range(18,30),16,17,30,31,32,33],[*range(38,50),34,35,36,37,*range(50,57)]]
policies=[core(True),core(False)]
baseline_cols=[0,2,2,1,2,2,2,0,1,1,2,0] # Table 5, in order
for j,(lo,hi) in enumerate([(0,12),(12,18),(18,29)]):
    print('\n',names[j])
    idx=orders[j]
    block=extra[lo:hi]
    for side,key in enumerate(main):
        part=policies[side][j]
        m,h,k=main[key][j]
        opt=[r[-2:] if side==0 else (r[2*c:2*c+2] if j==0 else max([r[0:2],r[2:4],r[4:6]])) for r,c in zip(block,baseline_cols)]
        triples2=part+[(a,None,b) for a,b in opt]
        assert len(triples2)==len(idx)
        fig=(left,right)[side]
        mismatches=[(labels[i],fig[i],a) for i,(a,_,_) in zip(idx,triples2) if a!=fig[i]]
        if side==0:assert not mismatches
        print(key,'published',m,h,k)
        print('  Figure MRR',mean(fig[i] for i in idx),'figure vs appendix MRR differences',mismatches)
        print('  Appendix MRR,H10',mean(a for a,_,_ in triples2),mean(b for _,_,b in triples2))
        print('  H1 available n',len(part),'sum',sum(b for _,b,_ in part),'mean',mean(b for _,b,_ in part))
        # Necessary bound even if missing Hit@1 values are as favorable as possible.
        upper=(sum(b for _,b,_ in part)+sum(a for a,_ in opt))/len(idx)+.0005
        print('  H1 upper bound incl rounding if all',len(idx),'datasets:',upper)
        if side==0: print('  H1 required mean for missing datasets', (h*len(idx)-sum(b for _,b,_ in part))/len(opt),'MRR mean there',mean(a for a,_ in opt))
    own,ref=[mean(b for _,b,_ in x[j]) for x in policies]
    print('Available H1 relative gain (%)',100*(own/ref-1))
    print('Figure MRR relative gain (%)',100*(mean(left[i] for i in idx)/mean(right[i] for i in idx)-1))
    if j==1:
        print('extra six GO MRRs',[x[-2] for x in block])
        print('KG-ICL H1 available',[round(b,3) for _,b,_ in policies[1][j]])
        print('GO H1 available',[round(b,3) for _,b,_ in policies[0][j]])
for j,(lo,hi) in enumerate([(0,11),(11,18),(18,29)]):
    print('literal T16 separators',names[j])
    for side in (0,1):
        ab=policies[side][j]
        opt=[r[-2:] if side==0 else max(r[:2],r[2:4],r[4:6]) for r in extra[lo:hi]]
        print(len(ab)+len(opt),mean([a for a,h,b in ab]+[x for x,y in opt]),mean([b for a,h,b in ab]+[y for x,y in opt]))
for j,(lo,hi) in enumerate([(0,12),(12,18),(18,29)]):
    part=policies[1][j]
    print('Strongest available extra H10 + selected H10',names[j],mean([x[2] for x in part]+[max(r[1:6:2]) for r in extra[lo:hi]]))
    if j==1:
        mx=[max(c)/100 for c in zip(*[nums(s) for s in table(13).splitlines() if len(nums(s))==12 and g not in s][-11:])]
        print('Per metric upper H10 across listed entity baselines',mean(mx+[max(r[1:6:2]) for r in extra[lo:hi]]))
def maxcols(txt):
    out=[]
    for line in txt.splitlines():
        if g in line:continue
        items=re.findall(r'\d+\.\d+|(?<!\S)–(?!\S)',line)
        if len(items)==12:out.append([float(x) if x!='–' else 0 for x in items])
    return out
a=maxcols(table(13))
assert len(a)==33
cols=lambda x:list(map(max,zip(*x)))
tr=[base(*r) for r in triples(cols(maxcols(table(12))))]
en=[base(*r) for r in zip(*[cols(a[k:k+11]) for k in (0,11,22)])]
ff=[r for group in [table(14).split('WK-100')[0],table(14).split('WK-100')[1],table(15)] for r in triples(cols(maxcols(group)))]
for j,(lo,hi,ab) in enumerate([(0,12,tr),(12,18,en),(18,29,ff)]):
    add=extra[lo:hi]
    print('per-column maxima',names[j])
    for c in range(3):
        scores=[r[c] for r in ab]+([] if c==1 else [max(r[c//2:6:2]) for r in add])
        print(len(scores),mean(scores),main['Supervised SOTA'][j][c],scores if c==1 else '')
