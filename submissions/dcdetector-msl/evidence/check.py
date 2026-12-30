"""Python 3. DCdetector arXiv:2306.10347v2, Tables 1, 2, 8 and 11."""
from fractions import Fraction as F
from itertools import product
# Each Table 11 row is a separate input (Acc, precision, recall, F1).
rows = {90: ('0.9894','0.9204','0.9882','0.9531'),
        105: ('0.9906','0.9369','0.9969','0.9660')}
d=F(1,20000)
max_pos=int(73729*F('0.1055'))
print('max positives if Table 8 AR refers to test labels:',max_pos)

def metrics(tp,fp,fn,tn):
    return (F(tp+tn,tp+tn+fp+fn),F(tp,tp+fp),F(tp,tp+fn),F(2*tp,2*tp+fp+fn))

for w,inputs in rows.items():
    a,p,r,f=target=tuple(map(F,inputs))
    rates=[(1-x)/(1-2*z+z/y) for x,y,z in product((a-d,a+d),(p-d,p+d),(r-d,r+d))]
    print('Table 11 window',w,'inputs',*inputs)
    print('single-run prevalence bounds',float(min(rates)),float(max(rates)))
    lengths={73729//(w*b)*(w*b) for b in (64,128)}
    assert len(lengths)==1
    n=lengths.pop()
    feasible=[]
    for positives in range(int(n*min(rates)),int(n*max(rates))+1):
        for tp in range(int(positives*(r-d)),int(positives*(r+d))+1):
            for err in range(int(n*(1-a-d)),int(n*(1-a+d))+1):
                fn=positives-tp
                fp=err-fn
                if not 0<=fp<=n-positives: continue
                cm=(tp,fp,fn,n-positives-fp)
                if all(abs(x-y)<=d for x,y in zip(metrics(*cm),target)):
                    feasible.append((positives,cm))
    print('retained',n,'minimum and maximum compatible positives',min(feasible)[0],max(feasible)[0])
    if w==90:
        assert min(feasible)[0]==7511
        example=(7437,643,89,60951)
        assert (7526,example) in feasible
        assert all(abs(x-y)<d for x,y in zip(metrics(*example),target))
        print('compatible with 7526 positives, TP FP FN TN:',*example)
    else:
        assert min(feasible)[0]==8950>max_pos
        assert F(max_pos,n)<F('.116')
        print('minimum excess over conditional maximum:',min(feasible)[0]-max_pos)

# The mean argument applies ONLY to the window 105 metrics.
a,p,r,f=map(F,rows[105])
print('window 105 only, equal-weight means, 1 to 250 runs')
# Equal-weight mean of m <= 250 runs on fixed labels. See README for derivation.
kmin,kmax=(r-d)/(p+d),(r+d)/(p-d)
B=(2*(p+d)*(r+d)/(p+r+2*d)-(f-d))*(1+kmax)**2/2
m=250
C=F('3.5')
one=(1-m*(1-r+d))*(C-kmax)**2/(C*(1+C))
assert one>m*B
upper=(C-kmin)*(1-r+d)+(1+C)*B
lower=(1-a-d)/F('.116')-1+2*(r-d)-kmax
print('outlier contribution vs total bound',float(one),float(m*B))
print('mean(t)-k lower vs upper',float(lower),float(upper))
assert lower>upper
