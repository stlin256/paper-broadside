"""PIR-2026-000155. Exact arithmetic for the mixture in Kitamura et al.
NeurIPS 2025, Sec. 2 and App. (Lemmas 3, 24 and 26). No network.
The factor m replaces B in the lemma's bonus by m*B, not Cu itself.
"""
from fractions import Fraction as Q
from itertools import product
from math import log, sqrt
import json


def require(ok):
    if not ok:
        raise ValueError("A mathematical check failed")


def compare(b, xi, cu, safe_radius, opt_radius, safe_r, opt_r, multiplier):
    require(b > 0 and xi > 0 and cu > 0 and min(safe_radius, opt_radius) >= 0)
    require(-b <= safe_r <= opt_r <= b and multiplier >= 0)
    a = xi - 2 * cu * safe_radius
    require(a >= 0 and a + 2 * cu * opt_radius > 0)
    alpha = a / (a + 2 * cu * opt_radius)
    w = 1 - alpha
    mean_radius = w * safe_radius + alpha * opt_radius
    mix = w * safe_r + alpha * opt_r
    bonus = multiplier * b * 2 * cu * mean_radius / xi
    slack = mix + bonus - opt_r
    require(2 * cu * mean_radius == w * xi)
    require(slack == w * (multiplier * b - (opt_r - safe_r)))
    return {"weight_safe": w, "reward_mix": mix, "bonus": bonus,
            "lhs": mix + bonus, "rhs": opt_r, "slack": slack}


def main():
    # Actions -1 and +1. B=d=rho=1, utility parameter 0, constraint -1.
    # Deterministic zero noise permits R=1/sqrt(ln(400)).
    k, delta, xi = 25, Q(1, 4), Q(1)
    log_term = log(4 * k / float(delta))
    r = 1 / sqrt(log_term)
    require(abs(1 + r * sqrt(log_term) - 2) < 1e-12)
    cu = Q(2)
    # Every action squares to 1. Hence the design is 25 for all histories.
    radius = Q(1, 5)
    require(radius**2 * (1 + k - 1) == 1)
    require(cu * radius < xi / 2 and 0 - 2 * cu * radius >= -1)
    examples = []
    for theta, m in [(0, 1), (Q(1, 4), 1), (Q(1, 2), 1),
                     (Q(3, 4), 1), (1, 1), (1, Q(199, 100)), (1, 2)]:
        z = compare(Q(1), xi, cu, radius, radius, -theta, theta, m)
        examples.append({"theta": str(theta), "m": str(m),
                         **{k: str(v) for k, v in z.items()}})
    require([x["slack"] for x in examples] ==
            ["4/5", "2/5", "0", "-2/5", "-4/5", "-1/125", "0"])
    # Algebra only. Not all parameter tuples need be realizable bandit histories.
    cases = zero_weight = 0
    vals = [Q(i, 4) for i in range(-4, 5)]
    for s, t, x, y in product(range(6), range(9), vals, vals):
        if x > y or (s == 5 and t == 0):
            continue
        z = compare(Q(1), xi, cu, Q(s, 20), Q(t, 20), x, y, Q(1))
        require((z["slack"] >= 0) == (t == 0 or y-x <= 1))
        require(compare(Q(1), xi, cu, Q(s, 20), Q(t, 20), x, y, Q(2))["slack"] >= 0)
        cases += 1
        zero_weight += int(t == 0)
    return {"case": "PIR-2026-000155", "examples": examples,
            "algebra_grid": {"tuples": cases, "zero_safe_weight": zero_weight,
                             "failed_checks": 0}}


if __name__ == "__main__":
    print(json.dumps(main(), indent=2))
