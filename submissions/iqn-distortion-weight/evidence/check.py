"""IQN, Section 3. Independent arithmetic only. Python 3.12 standard library."""
from math import sqrt


def compare(name, transform, inverse, cutoff, n=65536):
    # Quantile function is zero on (0, cutoff] and one above cutoff.
    count = sum(transform((i + 0.5) / n) > cutoff for i in range(n))
    sampler = count / n
    integral = transform(1) - transform(cutoff)
    corrected = inverse(1) - inverse(cutoff)
    assert abs(sampler - corrected) <= 1 / n
    print(f"{name} cutoff={cutoff:g} grid={count}/{n} "
          f"sample={sampler:.8f} d_beta={integral:.8f} d_inverse={corrected:.8f}")


for point in (0.25, 0.5):
    compare("identity", lambda t: t, lambda t: t, point)
    compare("Pow(1)", sqrt, lambda t: t * t, point)
