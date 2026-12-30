"""Run the public BERT optimizer on a scalar. No model data or TPU required."""

from hashlib import sha256
from math import isclose, sqrt
import os
from pathlib import Path
import sys
from unittest.mock import patch

os.environ["TF_CPP_MIN_LOG_LEVEL"] = "2"
os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
import tensorflow as tf2  # noqa: E402

tf = tf2.compat.v1
tf.disable_v2_behavior()
src = (Path(sys.argv[1]) / "optimization.py").read_bytes()
assert (
    sha256(src).hexdigest() == "5b0943f0f068320f2902e3ba103289737389e6103de4bc24afe3baa6e486268f"
)
ns = {}
with patch.dict(sys.modules, {"tensorflow": tf}):
    exec(compile(src, "optimization.py", "exec"), ns)
eps = 1e-6
peak = 1e-4


def close(a, b, tol=2e-6):
    assert isclose(a, b, abs_tol=1e-15, rel_tol=tol), (a, b)


def reference(t, g, warm):
    alpha = peak * ((t - 1) / warm if t <= warm else 1 - (t - 1) / 1_000_000)
    m = (1 - 0.9**t) * g
    v = (1 - 0.999**t) * g * g
    raw = alpha * m / (sqrt(v) + eps)
    corrected = alpha * (m / (1 - 0.9**t)) / (sqrt(v / (1 - 0.999**t)) + eps)
    return m, v, alpha, raw, corrected


def factory(fetch_lr):
    # Keep the factory's actual train op. Save a reference to the LR tensor
    # while constructing the original class, without inserting graph ops.
    cls = ns["AdamWeightDecayOptimizer"]
    build = cls.__init__
    seen = []

    def remember(self, **kw):
        seen.append(kw["learning_rate"])
        return build(self, **kw)

    with tf.Graph().as_default(), patch.object(cls, "__init__", remember):
        x = tf.get_variable("bias", initializer=0.0)
        train = ns["create_optimizer"](x * 1.0, peak, 1_000_000, 10_000, False)
        vals = {v.name.split(":")[0]: v for v in tf.global_variables()}
        config = tf.ConfigProto(intra_op_parallelism_threads=1, inter_op_parallelism_threads=1)
        with tf.Session(config=config) as sess:
            sess.run(tf.global_variables_initializer())
            assert not any(sess.run(vals).values())
            print("create_optimizer, fetch_lr =", fetch_lr)
            print("t global_step m v abs_delta observed_lr inferred_lr")
            prev = 0.0
            for t in range(1, 4):
                if fetch_lr:
                    _, alpha = sess.run([train, seen[0]])
                else:
                    sess.run(train)
                    alpha = None
                obs = sess.run(vals)
                m, v = float(obs["bias/adam_m"]), float(obs["bias/adam_v"])
                x1 = float(obs["bias"])
                d = abs(x1 - prev)
                inferred = d * (sqrt(v) + eps) / m
                if alpha is not None:
                    close(d, float(alpha) * m / (sqrt(v) + eps))
                print(
                    t,
                    int(obs["global_step"]),
                    f"{m:.8g} {v:.8g} {d:.9g}",
                    ("-" if alpha is None else f"{alpha:.8g}"),
                    f"{inferred:.8g}",
                )
                prev = x1


def trial(g, warm, steps):
    with tf.Graph().as_default():
        x = tf.get_variable("bias", initializer=0.0)
        rate = tf.placeholder(tf.float32, shape=[])
        opt = ns["AdamWeightDecayOptimizer"](
            learning_rate=rate,
            weight_decay_rate=0.01,
            beta_1=0.9,
            beta_2=0.999,
            epsilon=eps,
            exclude_from_weight_decay=["LayerNorm", "layer_norm", "bias"],
        )
        train = opt.apply_gradients([(tf.constant(g), x)])
        vals = {v.name.split(":")[0]: v for v in tf.global_variables()}
        assert set(vals) == {"bias", "bias/adam_m", "bias/adam_v"}
        config = tf.ConfigProto(intra_op_parallelism_threads=1, inter_op_parallelism_threads=1)
        with tf.Session(config=config) as sess:
            sess.run(tf.global_variables_initializer())
            assert not any(sess.run(vals).values())
            print(f"apply_gradients, prescribed schedule: g={g:g} warmup={warm} steps={steps}")
            print("t measured_m measured_v measured_x measured_step_magnitude")
            print("  calculated: alpha raw_magnitude corrected_magnitude")
            total_raw = total_corrected = prev = 0.0
            for t in range(1, steps + 1):
                m, v, lr, raw, corr = reference(t, g, warm)
                total_raw += raw
                total_corrected += corr
                sess.run(train, feed_dict={rate: lr})
                if t not in (1, 2, 10, 100, 1000, steps) and t + 1 not in (10, 100, 1000, steps):
                    continue
                obs = sess.run(vals)

                param = float(obs["bias"])
                close(param, -total_raw, 2e-5)
                close(float(obs["bias/adam_m"]), m, 2e-5)
                close(float(obs["bias/adam_v"]), v, 2e-5)
                if t in (1, 2, 10, 100, 1000, steps):
                    magnitude = abs(param - prev)
                    close(magnitude, raw, 5e-4 if t > 2 else 2e-6)
                    print(
                        t,
                        *(
                            f"{z:.9g}"
                            for z in (obs["bias/adam_m"], obs["bias/adam_v"], param, magnitude)
                        ),
                    )
                    print("  calculated:", *(f"{z:.9g}" for z in (lr, raw, corr)))
                prev = param
            print(f"calculated totals, raw={total_raw:.9g} corrected={total_corrected:.9g}")
            if total_corrected:
                print(f"calculated cumulative ratio={total_raw / total_corrected:.7f}")


print("TF", tf2.__version__, "compat.v1 CPU; float32 measurement, Python float reference")
factory(False)
factory(True)
trial(1.0, 10_000, 10_000)
trial(0.0, 10_000, 2)
trial(1.0, 0, 2)
