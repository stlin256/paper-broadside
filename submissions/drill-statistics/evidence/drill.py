"""DRILL arXiv 2610.30814v1, Tables 1 and 9, sections 5.2/5.5, E.1. Needs scipy and numpy."""
from itertools import permutations,product
import numpy as np
from scipy.stats import spearmanr,t,ttest_ind_from_stats
# WMPO, VLAW, RLVR-World, DRILL-VWI, DRILL-IMG, DRILL-IMG+RLVR-WM.
a=np.array([[64.2,71.8,38.5,67.4,55.1],[65.1,74,39.6,68.2,57.9],[70.8,75.3,42.7,72.9,61.6],[76.1,80.7,51.8,75.6,64],[81.3,83.1,55.7,79.4,63.1],[83.9,85.4,59.1,81.8,67.3]])
pur=np.array([1.42,1.37,.97,.73,.36,.29])
b=np.array([[59.7,66.9,34.7],[64.9,70.6,38.8],[72.1,75.8,48.7],[77.1,78.9,50.8]])
pur2=np.array([1.35,.94,.77,.43])
ma,mb=a.mean(axis=1),b.mean(axis=1)
print('T1 mean SR',ma,'gains',ma[4]-ma[[0,2]])
print('T9 mean SR',mb,'gain',mb[3]-mb[0])
print('T1 average Spearman',spearmanr(pur,ma).statistic,'min gaps',np.diff(ma).min(),min(-np.diff(pur)))
print('T1 by benchmark', [round(float(spearmanr(pur,col).statistic),6) for col in a.T])
print('T9 alone',spearmanr(pur2,mb).statistic,'T1+T9 rows',spearmanr(np.r_[pur,pur2],np.r_[ma,mb]).statistic)
print('T1 flattened',spearmanr(np.repeat(pur,5),a.ravel()).statistic)
def rho(x,y):
    return 1-6*sum((i-j)**2 for i,j in zip(x,y))/(6*35)
vals={round(rho(range(6),p),8) for p in permutations(range(6))}
print('attainable near -0.89',sorted(v for v in vals if -.96<v<-.8))
# Resampling pairs with replacement: strictly reversed ranks, identical tie classes.
def mid(x):
    return np.array([sum((a>b)-(a<b) for b in x) for a in x])
count=0
for idx in product(range(6),repeat=6):
    if len(set(idx))<2:continue
    x=mid(idx);y=mid([-i for i in idx])
    assert (x==-y).all()
    count+=1
print('nonconstant paired bootstrap resamples with rho=-1',count)
res=ttest_ind_from_stats(50.8,2.3,5,48.7,2.1,5,equal_var=False)
print('Welch two sided',res)
# df<=8 and upper bound t when rounded inputs are independently perturbed.
hi=2.2/np.sqrt((2.25**2+2.05**2)/5)
print('upper t, lower p',hi,2*t.sf(hi,8))
print('one sided p upper bound',t.sf(2/np.sqrt((2.35**2+2.15**2)/5),4))
