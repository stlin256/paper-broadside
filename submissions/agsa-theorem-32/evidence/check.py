"""ICLR 2025 AGSA, Eq. (4), (18). Python 3.9+. All calculations exact."""
from fractions import Fraction as F
from itertools import product
g=F(99,100)
policies=[''.join(x) for x in product('LH',repeat=2)]
def solve(m,b):
    a,c=m[0]
    d,e=m[1]
    den=a*e-c*d
    return ((e*b[0]-c*b[1])/den,(a*b[1]-d*b[0])/den)

def audit(p,q,u,w):
    # states S,B; L=learner's action, H=human's action
    # each cell contains (true reward, probability of next B)
    env=[dict(L=(u,p),H=(F(1,2),q)),dict(L=(0,0),H=(F(1,2),1))]
    def avg(v):return (1-w)*v[0]+w*v[1]
    def row(i,a,gate,stop):
        r,b=env[i][a]
        probs=(1-b,b)
        if gate is None:return r,probs
        # Terminate the learner's segment when control is taken at next state.
        return -sum(z for z,h in zip(probs,gate) if h=='H'),tuple(
            0 if stop and h=='H' else z for z,h in zip(probs,gate))
    def value(pi,gate=None,stop=True):
        R,P=zip(*(row(i,a,gate,stop) for i,a in enumerate(pi)))
        return solve([[int(i==j)-g*P[i][j] for j in range(2)] for i in range(2)],R)
    def Q(v,i,a,gate=None,stop=True):
        r,P=row(i,a,gate,stop)
        return r+g*sum(z*t for z,t in zip(P,v))
    V=value('LH')
    def best_gate(candidate):
        # enumerate stationary gates. Eq.(1) breaks ties toward the learner.
        for gate in policies:
            v=value(''.join('H' if h=='H' else a for h,a in zip(gate,candidate)))
            if all((Q(v,i,'H')>Q(v,i,candidate[i]))==(gate[i]=='H') for i in range(2)):
                return gate
        raise AssertionError
    assert best_gate('LL')=='LH'
    assert best_gate('HH')=='LL'
    print('p,q,u,initial B:',p,q,u,w)
    for i in range(2):
        print('gate at','SB'[i],'Ql,Qh:',Q(V,i,'L'),Q(V,i,'H'))
    for stop in (True,False):
        v=value('LL','LH',stop)
        gaps=[Q(v,i,'L','LH',stop)-Q(v,i,'H','LH',stop) for i in range(2)]
        assert min(gaps)>0
        print('fixed gate; stop=',stop,'strict proxy advantages S,B:',*gaps)
    for pi in policies:
        h=best_gate(pi)
        print(pi,'true',avg(value(pi)),'fixed proxy',avg(value(pi,'LH')),
              'recomputed gate',h,'recomputed proxy',avg(value(pi,h)))
    assert avg(value('LL'))<avg(value('HH'))==50
    assert avg(value('LL','LH'))==(0 if p==0 else -F(100,101))
    assert avg(value('LL'))==(F(12000,299) if p else F(99699,2000))
    assert avg(value('HH',best_gate('HH')))==0
    occupancy=((1-g)*w+g*p)/(1+g*p)
    assert avg(value('LL'))-avg(V)==occupancy*(Q(V,1,'L')-V[1])/(1-g)
    print('human minus solo learner:',avg(value('HH'))-avg(value('LL')))
    print('discounted fraction in B:',occupancy)
    print('Eq.19 advantage at B:',Q(V,1,'L')-V[1])
    assert Q(V,1,'L')-V[1]<0
    print()
audit(F(1,2),F(3,4),F(3,5),F(0))
audit(F(0),F(1),F(501,1000),F(1,2))
