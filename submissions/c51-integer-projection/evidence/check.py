"""Paper equations versus RLax 0.1.7. All inputs are synthetic."""
import math

import jax.numpy as jnp
import numpy as np
import rlax


def algorithm_one(atoms, targets, probabilities):
    result = np.zeros_like(atoms)
    delta = (atoms[-1] - atoms[0]) / (len(atoms) - 1)
    for value, p in zip(np.clip(targets, atoms[0], atoms[-1]), probabilities):
        b = (value - atoms[0]) / delta
        lower, upper = math.floor(b), math.ceil(b)
        result[lower] += p * (upper - b)
        result[upper] += p * (b - lower)
    return result


for n, limit, reward in [(3, 1, 0.5), (3, 1, 0.), (3, 1, 2.), (51, 10, 0.)]:
    atoms = np.linspace(-limit, limit, n)
    targets = np.full(n, reward)  # gamma = 0
    probs = np.full(n, 1 / n)
    delta = (2 * limit) / (n - 1)
    distance = abs(atoms[:, None] - np.clip(targets, -limit, limit))
    formula = np.clip(1 - distance / delta, 0, 1) @ probs
    pseudo = algorithm_one(atoms, targets, probs)
    grid = jnp.array(atoms)
    projected = rlax.categorical_l2_project(jnp.array(targets), jnp.array(probs), grid)
    logits = jnp.zeros((1, n))
    actual_loss = rlax.categorical_q_learning(grid, logits, 0, reward, 0., grid, logits)
    np.testing.assert_allclose(projected, formula, rtol=0, atol=1e-6)
    np.testing.assert_allclose(actual_loss, math.log(n), rtol=0, atol=1e-6)
    print(f"N={n} reward={reward:g} Eq7={formula.sum():.8f} "
          f"Alg1={pseudo.sum():.8f} RLax={float(projected.sum()):.8f} "
          f"RLax_loss={float(actual_loss):.7f}")
