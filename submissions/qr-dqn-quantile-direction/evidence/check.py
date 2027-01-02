"""Synthetic quantile losses, with an RLax 0.1.7 cross-check."""
import jax.numpy as jnp
import rlax


def paper(theta, tau, sample):
    error = sample - theta
    return error * (tau - int(error < 0))


for tau in (0.5, 0.75):
    for theta in (9., 11.):
        expected = paper(theta, tau, 10.)
        value = rlax.quantile_regression_loss(
            jnp.array([theta]), jnp.array([tau]), jnp.array([10.]), huber_param=0.
        )
        assert abs(float(value) - expected) < 1e-6
        slopes = []
        for h in (1e-3, 1e-4, 1e-5):
            slope = (paper(theta+h, tau, 10.) - paper(theta-h, tau, 10.)) / (2*h)
            slopes.append(round(slope, 6))
        print(f"tau={tau} estimate={theta:g} Eq8={expected:g} "
              f"RLax={float(value):g} derivative={slopes}")

for tau in (0.75, 0.25):
    # Two equally likely observations. Between 0 and 1 the risk is linear.
    risks = [sum(paper(theta, tau, z) for z in (0, 1)) / 2 for theta in (0, 1)]
    print(f"tau={tau} risk_at_0_and_1={risks}")
