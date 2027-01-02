"""Proportional replay weights, recomputed from the paper. Python 3.12."""
from fractions import Fraction


def probability(errors, epsilon):
    weights = [abs(error) + epsilon for error in errors]  # alpha = 1
    total = sum(weights)
    return str(weights[0] / total) if total else "undefined"


for pair in [(1, 1), (0, 1), (0, 0)]:
    print(f"errors={pair} Algorithm1={probability(pair, Fraction(0))} "
          f"section3.3={probability(pair, Fraction(1, 100))} "
          f"epsilon_1e-6={probability(pair, Fraction(1, 1000000))}")
