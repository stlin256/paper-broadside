"""Compare SimCLR Algorithm 1 with three pinned upstream Python files, on CPU.

Run: python check.py /path/to/simclr
Python 3.10, numpy==1.26.4 and tensorflow==2.16.2. No network or datasets.
The argument is the extracted source tree of the commit printed below.
"""
import argparse
import hashlib
import math
import platform
from pathlib import Path
from types import ModuleType

import numpy as np
import tensorflow as tf

COMMIT = "383d4143fd8cf7879ae10f1046a9baeb753ff438"
HASHES = {
    "objective.py": "0b24eebfe2b6493bfaa622977bfbe1b190e7a693c21977a8a607c5e9e622762e",
    "tf2/objective.py": "c6972e30da4dbc2b871fe9875b9a6a57be62eeb92c6077c3082adc177ef23c97",
    "lars_optimizer.py": "a6f777a0fff9651f9e42741eb9a4439c0ccdd2088bee825fd63de9e9cc0d6485",
}
v1 = tf.compat.v1


def load_pinned(root, rel):
    # Execute exactly the reviewed bytes, only after the file digest matches.
    data = (root / rel).read_bytes()
    if hashlib.sha256(data).hexdigest() != HASHES[rel]:
        raise ValueError(f"Check upstream version or line endings: {rel}")
    module = ModuleType(rel.replace("/", "_"))
    exec(compile(data, rel, "exec"), vars(module))
    return module


def paper(x, tau):
    # Reorder [A1,...,AN,B1,...,BN] into the paper's adjacent pairs.
    n = len(x) // 2
    z = np.stack((x[:n], x[n:]), axis=1).reshape(2 * n, -1).astype(np.float64)
    z /= np.linalg.norm(z, axis=1, keepdims=True)
    scores = z @ z.T / tau
    np.fill_diagonal(scores, -np.inf)
    rows = np.arange(2 * n)
    positive = scores[rows, rows ^ 1]
    loss = np.logaddexp.reduce(scores, axis=1) - positive
    return loss.mean(), loss[::2].mean(), loss[1::2].mean()


def graph_result(mod, x, tau, weight=1.0):
    # Fresh graph per run. No supervised terms or regularizers.
    with tf.Graph().as_default(), tf.device("/CPU:0"), v1.Session() as sess:
        hidden = tf.constant(x, dtype=tf.float32)
        value, _, _ = mod.add_contrastive_loss(hidden, temperature=tau, weights=weight)
        terms = v1.losses.get_losses()
        if len(terms) != 2:
            raise AssertionError(f"Expected two directional losses, saw {len(terms)}")
        total = v1.losses.get_total_loss()
        grad = tf.gradients(total, hidden)[0]
        return sess.run((value, total, terms, grad))


def eager_result(mod, x, tau, strategy):
    with tf.device("/CPU:0"), tf.GradientTape() as tape:
        hidden = tf.constant(x, dtype=tf.float32)
        tape.watch(hidden)
        value, _, _ = mod.add_contrastive_loss(hidden, temperature=tau, strategy=strategy)
    return value.numpy(), tape.gradient(value, hidden).numpy()


def central_difference(x, tau, step):
    grad = np.zeros_like(x, dtype=np.float64)
    for i in np.ndindex(x.shape):
        delta = np.zeros_like(grad)
        delta[i] = step
        grad[i] = (paper(x + delta, tau)[0] - paper(x - delta, tau)[0]) / (2 * step)
    return grad


def lars_step(mod, name, mult):
    # Separate synthetic optimizer probe, independent of the projection samples.
    with tf.Graph().as_default(), tf.device("/CPU:0"), v1.Session() as sess:
        w = v1.get_variable(name, initializer=[3.0, 4.0])
        g = tf.constant([0.0, float(mult)])
        opt = mod.LARSOptimizer(learning_rate=1.0, weight_decay=0.0,
                                exclude_from_weight_decay=["batch_normalization",
                                                           "bias", "head_supervised"])
        train = opt.apply_gradients([(g, w)])
        sess.run(v1.global_variables_initializer())
        before = sess.run(w)
        sess.run(train)
        return before - sess.run(w)


def main(root):
    tf.config.set_visible_devices([], "GPU")
    tf.get_logger().setLevel("ERROR")
    old, new, lars = [load_pinned(root, f) for f in HASHES]
    strategy = tf.distribute.MirroredStrategy(devices=["/CPU:0"])
    if strategy.num_replicas_in_sync != 1:
        raise AssertionError("This check requires one replica")
    print("google-research/simclr", COMMIT, "3 file digests verified")
    print("Python", platform.python_version(), "TensorFlow", tf.__version__,
          "NumPy", np.__version__, "CPU", platform.machine())
    print("float64 reference / float32 upstream, atol=2e-6 (large_tie: 5e-6), rtol=0")
    e, f = [1, 0], [0, 1]
    cases = [
        ("one", [e, e], 1.0),
        ("tie", [e, e, e, e], 1.0),
        ("matched", [e, f, e, f], 1.0),
        ("asymmetric", [e, f, [1, 1], [-1, 2]], 0.5),
        ("large_tie", [[1] + [0] * 127] * 1024, 0.5),
    ]
    print("case N tau paper graph_A graph_B graph_return graph_total eager_return")
    for name, rows, tau in cases:
        x = np.array(rows, dtype=np.float64)
        ref, a, b = paper(x, tau)
        value, total, (ga, gb), graph_grad = graph_result(old, x, tau)
        eager, eager_grad = strategy.run(lambda: eager_result(new, x, tau, strategy))
        print(name, len(x)//2, tau, *(f"{v:.9f}" for v in (ref, ga, gb, value, total, eager)))
        atol = 5e-6 if name == "large_tie" else 2e-6
        np.testing.assert_allclose([ga, gb, value, total, eager],
                                   [a, b, 2*ref, 2*ref, 2*ref], atol=atol, rtol=0)
        if name == "tie":
            np.testing.assert_allclose(ref, math.log(3), atol=1e-12, rtol=0)
            half = graph_result(old, x, tau, 0.5)
            np.testing.assert_allclose(half[:2], [ref, ref], atol=2e-6, rtol=0)
            print("  graph weights=0.5 return %.9f total %.9f" % half[:2])
        if name == "asymmetric":
            for h in (1e-3, 1e-4, 1e-5):
                d = central_difference(x, tau, h)
                errors = [np.max(np.abs(g - 2*d)) for g in (graph_grad, eager_grad)]
                print("  h=%g max|grad - 2*FD| graph=%.3g eager=%.3g" % (h, *errors))
                if not np.all(np.array(errors) <= 2e-6):
                    raise AssertionError("gradient mismatch")
    print("LARS first step: w=[3,4], grad=[0,m], lr=1, decay=0, delta=before-after")
    for name in ("kernel", "bias"):
        for mult in (1, 2):
            delta = lars_step(lars, name, mult)
            print("%s m=%d delta=[%.9f, %.9f]" % (name, mult, *delta))
            expected = 0.005 if name == "kernel" else mult
            np.testing.assert_allclose(delta, [0, expected], atol=2e-6, rtol=0)
    print("PASS")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    main(parser.parse_args().root)
