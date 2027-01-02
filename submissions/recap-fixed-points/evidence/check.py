"""RECAP v1 Appendix A.2. Exact return gaps and constructed policy examples."""
from math import exp
from fractions import Fraction as F


def sig(x):
    return 1 / (1 + exp(-x))


base,maximum,c=F(9,10),F(99,100),F(105,100)
static=base**2*c-base
dynamic=base*maximum*c-base
print('preference gaps',float(static),float(dynamic))
assert static<0<dynamic
# For an interior stationary point try
# p(a+)=sigmoid(theta^3); p'(0)=0 for both objectives.
for t in (-2,0,2):
    for cubic in (False,True):
        p=sig(t**3 if cubic else t)
        deriv=p*(1-p)*(3*t*t if cubic else 1)
        print('theta',t,'cubic',cubic,'local w=1 and dynamic gradients',float(static)*deriv,float(dynamic)*deriv)
    if t == 0 and cubic:
        assert p == .5 and deriv == 0
