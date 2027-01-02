"""Qi et al., ACL 2022, Table 7 on page 1922. Units are percentage points.
Data below are the sw column, five runs per model. This only checks the table.
"""
from statistics import mean, pstdev, stdev
from math import sqrt

rows = [
    ('PCT-XLM-Rbase', [65.2,65.9,65.7,66.9,65.7], 65.9,2.34),
    ('PCT-XLM-Rlarge',[73.0,73.8,73.6,73.6,73.8],73.6,0.33),
    ('INFOXLM-Rlarge',[75.4,75.9,75.7,75.9,75.2],75.6,0.31)
]
for name, xs, reported_mean, reported_sd in rows:
    n=len(xs)
    # Each printed score has uncertainty <=0.05. Range grows by at most 0.10.
    # Mean minimizes the sum of squared deviations. Compare with the midrange.
    width=max(xs)-min(xs)+0.10
    upper=width/2*sqrt(n/(n-1))
    print(name, xs)
    print('mean %.3f reported %.1f; population sd %.6f sample sd %.6f' %
          (mean(xs),reported_mean,pstdev(xs),stdev(xs)))
    print('range <= %.3f, sd <= %.7f, reported sd %.2f (lower %.3f), exceeds bound: %s' %
          (width,upper,reported_sd,reported_sd-0.005,reported_sd-0.005>upper))
    assert abs(mean(xs)-reported_mean)<=0.10
    if name=='PCT-XLM-Rbase':
        assert reported_sd-0.005>upper
    else:
        assert abs(stdev(xs)-reported_sd)<=0.005
