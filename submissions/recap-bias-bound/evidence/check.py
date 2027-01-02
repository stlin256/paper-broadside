"""RECAP arXiv 2610.30834v1. Python 3 standard library. Constructed examples, not observed training data."""
from math import exp
def sig(x): return 1/(1+exp(-x))
def trace(cma,eps=1e-6,causal=False):
    z=[0.]
    for i in range(1,len(cma)):
        window=cma[max(0,i-16):i]
        b=sum(window)/len(window)
        z.append(max(cma[i]-b,0)/(b+eps))
    out=[]
    for i,x in enumerate(z):
        pool=z[:i+1] if causal else z
        out.append(sig(6*(x-min(pool))/(max(pool)-min(pool)+eps)-3))
    return z,out

# B.3: sample token 3 with p=sigmoid(theta)=1/2. At position 4 the
# attention mass is allowed to depend on token 3. Both heads output r2.
for eps in (1e-8,1e-6,1e-4):
    for causal in (False,True):
        values=[]
        groups={}
        for y in (0,1):
            z,r=trace([.1,.2,.1,.9 if y else .1],eps,causal)
            B=(1-r[2])*r[1]+r[2]*r[1]
            values.append(B)
            groups.setdefault(tuple(r[:2]),[]).append((y-.5,B))
        # B measurable given x3, hence conditional variance is 0.
        bias=sum(.5*(y-.5)*v for y,v in enumerate(values))
        rhs=0.
        for group in groups.values():
            n=len(group)
            mean=sum(v for _,v in group)/n
            var=sum((v-mean)**2 for _,v in group)/n
            second=sum(score**2 for score,_ in group)/n
            rhs+=n/2*(second*var)**.5
        assert rhs==0
        print('eps',eps,'prefix normalization',causal,'B(0), B(1)',values,'bias',bias,'B.3 RHS',rhs)
        assert (abs(bias)<1e-12 if causal else abs(bias)>0)

