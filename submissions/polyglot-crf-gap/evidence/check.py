"""CoNLL, Polyglot rows. 2020.acl-main.720 p.8095 Table 1.
Order: English, German, Dutch, Spanish. No private predictions needed.
"""
from statistics import mean

char=[83.38,70.86,79.38,81.64]
byte=[83.79,71.54,79.43,80.25]
for title,x,reported in [('Character CRF',char,77.85),('Byte CRF',byte,78.75)]:
    print(title,x,'sum %.2f mean %.4f reported %.2f without-en %.5f' %
          (sum(x),mean(x),reported,mean(x[1:])))
gaps=[b-c for b,c in zip(byte,char)]
delta=78.75-77.85
print('Byte minus Character per language',*[round(x,2) for x in gaps])
print('equal-weight gap %+.4f; reported %+.2f'%(mean(gaps),delta))
# Rounding to two decimals gives 0.005 at each end of a difference.
print('common-weight upper bound %.2f; published lower bound %.2f' %
      (max(gaps)+0.01,delta-0.01))
assert max(gaps)+0.01<delta-0.01
assert abs(mean(byte)-78.75)<=0.01
