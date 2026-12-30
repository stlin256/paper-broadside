"""Python 3.9+, exact arithmetic. AGSA Eq. (1), (22): single state loops."""
from fractions import Fraction as F

def case(label, gamma, model, sign):
    # order: human control, learner control
    cost = (F(0), F(1))
    eps = max(abs(sign*c-p) for c,p in zip(cost,model))
    V = max(model)/(1-gamma)
    Q = tuple(p+gamma*V for p in model)
    choice = 0 if Q[0]>Q[1] else 1
    assert Q[choice]==V
    C = tuple(c/(1-gamma) for c in cost)
    ceiling = min(C)+eps/(1-gamma)**2
    doubled = min(C)+2*eps/(1-gamma)**2
    print(label, 'gamma',gamma,'epsilon',eps,'Qhuman',Q[0],'Qlearner',Q[1],
          'Cbehavior',C[choice],'ceiling',ceiling,'doubled',doubled)
    return C[choice]>ceiling,C[choice]>doubled

assert case('as printed',F(99,100),(0,1),1)==(True,True)
# Alternative interpretation: modeling negative cost, with a 0.51 error
negative=(F(-51,100),F(-49,100))
assert case('sign repaired',F(1,4),negative,-1)==(True,False)
assert case('sign repaired',F(99,100),negative,-1)==(False,False)
assert case('exact negative cost',F(99,100),(0,-1),-1)==(False,False)
