"""Exact finite MDP check. Python 3.9+; no network, packages or input files."""
from fractions import Fraction as F
from itertools import product
from collections import Counter

S = (F(-1,10), F(0), F(1,10))
A = S
gamma = F(9,10)
def move(s,k):
    return S[(S.index(s)+k)%3]

def T(i,s,a):
    if not i or a == move(s,1):
        return a
    return move(s,-1) if a == s else s

def r(s,a,y):
    return int(y == move(s,1))

def evaluate(i,pi):
    # Exact discounted occupancies via finite prefix and geometric cycle.
    d = Counter()
    for start in S:
        path = []
        x = start
        while x not in path:
            path.append(x)
            x = T(i,x,pi[S.index(x)])
        j = path.index(x)
        for t,s in enumerate(path):
            factor = 1 if t < j else 1-gamma**(len(path)-j)
            d[s] += (1-gamma)*gamma**t/(len(S)*factor)
    edge = Counter()
    for s,a in zip(S,pi):
        edge[s,T(i,s,a)] += d[s]
    assert sum(d.values()) == 1
    for y in S:
        assert d[y] == (1-gamma)/len(S)+gamma*sum(edge[s,y] for s in S)
    ret = sum(d[s]*r(s,a,T(i,s,a)) for s,a in zip(S,pi))/(1-gamma)
    return tuple(d[s] for s in S),ret,edge

learner = S
expert = tuple(move(s,1) for s in S)
shift = max(abs(T(0,s,a)-T(1,s,a)) for s,a in product(S,A))
eps_m = F(21,100)
assert shift < eps_m
print('max shift',shift,'<',eps_m)
for i in (0,1):
    for s in S:
        # Every endpoint reachable in one step, so N=M=1 and Rs=0.
        assert {T(i,s,a) for a in A} == set(S)
        for a,b in product(A,A):
            assert abs(a-b) <= 2*abs(T(i,s,a)-T(i,s,b))
            for y in S:
                assert r(s,a,y) == r(s,b,y)
    scores = {pi:evaluate(i,pi)[1] for pi in product(A,repeat=len(S))}
    d,v,e = evaluate(i,expert)
    q,w,f = evaluate(i,learner)
    assert d == q == (F(1,3),)*3 and not (e & f)
    assert v == max(scores.values()) == 1/(1-gamma) and w == 0
    print('T',i,'policies',len(scores),'optima',list(scores.values()).count(v))
    print('shared marginal',*[str(x) for x in d],'KL=JS=0; edge TV=1')
    print('expert',v,'learner',w)
# Exact zero divergence. Also verify loose positive parameters:
# epsilon_s = 1/10000, sqrt(2)*sqrt(epsilon_s) < 2/100.
for L in [F(0), F(1,100)]:
    eps = L**2
    sr = v-(L*2*eps_m+2*L+2*L)/(1-gamma)
    asor = v-(2*L+6*L+2*eps)/(1-gamma) # allow Rs=L
    assert w < sr and w < asor
    print('L=Rs=',L,'eps=',eps,'SRPO conservative floor',sr,'ASOR floor',asor)
