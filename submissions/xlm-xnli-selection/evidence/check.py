"""ACL 2020, 2020.acl-main.747, Table 1, p. 8446.
Recalculate rows as printed. No checkpoints or author scripts used.
"""
from statistics import mean

langs = "en fr es de el bg ru tr ar vi th zh hi sw ur".split()
multiple = [83.7,76.2,76.6,73.7,72.4,73.0,72.1,68.1,68.4,72.0,68.2,71.5,64.5,58.0,62.4]
single = [83.2,76.7,77.7,74.0,72.7,74.1,72.7,68.7,68.6,72.9,68.9,72.5,65.6,58.2,62.4]
# Positive control in the same block. This is XLM-R, not the XLM baseline.
xlmr = [89.1,84.1,85.1,83.9,82.9,84.0,81.2,79.6,79.8,80.8,78.1,80.2,76.9,73.9,73.8]
for label, scores, printed in [('N',multiple,71.3),('1',single,70.7),('XLM-R',xlmr,80.9)]:
    assert len(scores)==len(langs)==15
    print(label, 'sum %.1f mean %.5f published %.1f without-en %.5f' %
          (sum(scores),mean(scores),printed,mean(scores[1:])))
delta=[b-a for a,b in zip(multiple,single)]
print('positive, equal, negative:',sum(d>0 for d in delta),delta.count(0),sum(d<0 for d in delta))
print('delta reported -0.60, recomputed %+.2f, rounded-input interval [%.2f, %.2f]' %
      (mean(delta),mean(delta)-0.10,mean(delta)+0.10))
print('same language dropped, delta range: %.5f to %.5f' %
      (min((sum(delta)-d)/14 for d in delta),max((sum(delta)-d)/14 for d in delta)))
assert all(d>=0 for d in delta[1:])
# A shared nonnegative normalized weighting must also fit the N-model average.
# U is an upper bound on the weight placed on English. Other languages >= 58.0-0.05.
u=(71.35-(min(multiple)-0.05))/(multiple[0]-min(multiple))
lower=min(delta[1:])*(1-u)+delta[0]*u-0.10
print('max en weight %.7f, lower bound on weighted delta %.7f, reported upper bound -0.50' % (u,lower))
assert lower>-0.5
assert round(mean(multiple),1)==70.7 and round(mean(single),1)==71.3
assert abs(mean(xlmr)-80.9)<=0.10
