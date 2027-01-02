"""Compare the two frequency grids. No network or model weights needed.

python 01-check.py                     # standard library, no upstream execution
python 01-check.py --t2t SOURCE_ROOT   # also run the original v1.0.3 functions
SOURCE_ROOT is the checked-out Tensor2Tensor directory containing tensor2tensor/.
"""
import argparse
import copy
from fractions import Fraction
import math
from pathlib import Path
import platform
import sys


def grid(d):
    m = d // 2
    # The two exponents are constructed independently. Exact fractions let us
    # compare sets across all possible pair orderings, without a float cutoff.
    paper = [Fraction(k, d) for k in range(0, d, 2)]
    inclusive = [Fraction(i, m - 1) for i in range(m)]
    common = set(paper).intersection(inclusive)
    assert common == {0}
    print("d={}  pairs={}  common_exponents={}  different={}".format(
        d, m, sorted(map(str, common)), m - len(common)))
    return [[10000.0 ** -float(a) for a in exps] for exps in (paper, inclusive)]


def vector(freq, p):
    # Interleaved order as printed in section 3.5.
    return [f(p * w) for w in freq for f in (math.sin, math.cos)]


def dot(x, y):
    return math.fsum(float(a) * float(b) for a, b in zip(x, y))


def describe(name, w):
    zero, one = vector(w, 0), vector(w, 1)
    print("  {:9} last_scale={:.9f}  sin_last(1)={:.12g}  dot(0,1)={:.9f}"
          .format(name, 1 / w[-1], one[-2], dot(zero, one)))


def recover(raw):
    # Tensor2Tensor groups sines then cosines. At position 1 each angle
    # is in (0,1] radians, so atan2 recovers it without a wrap ambiguity.
    m = len(raw[1]) // 2
    return [math.atan2(s, c) for s, c in zip(raw[1, :m], raw[1, m:])]


def train_path(tf, np, config, reference):
    """One synthetic forward pass. Trace the loss inputs, no weight update."""
    from tensor2tensor.data_generators import problem_hparams
    from tensor2tensor.utils import modality, registry

    with tf.Graph().as_default() as graph, tf.Session(config=config) as sess:
        tf.set_random_seed(7)
        h = registry.hparams("transformer_base")()
        task = problem_hparams.default_problem_hparams()
        task.input_modality = {"inputs": modality.SymbolModality(h, 32)}
        task.target_modality = modality.SymbolModality(h, 32)
        task.input_space_id, task.target_space_id = 3, 8
        h.add_hparam("problems", [task])
        model = registry.model("transformer")(h, task)
        ids = tf.reshape(tf.constant([2, 3]), [1, 2, 1, 1])
        _, loss, _ = model.model_fn({"inputs": ids, "targets": ids,
                                     "target_space_id": tf.constant(8)}, train=True)
        seen, pending = set(), [loss.op]
        while pending:
            op = pending.pop()
            if op not in seen:
                seen.add(op)
                pending.extend(t.op for t in op.inputs)
        nodes = [op for op in graph.get_operations()
                 if op in seen and op.type in ("Sin", "Cos")]
        assert [op.type for op in nodes] == ["Sin", "Cos"] * 2
        sess.run(tf.global_variables_initializer())
        value, waves = sess.run([loss, [op.outputs[0] for op in nodes]])
        assert np.isfinite(value)
        for start in (0, 2):
            pair = np.concatenate(waves[start:start + 2], axis=1)
            assert np.array_equal(pair, reference)
        print("  model_fn(train=True)  finite_loss=yes  matching_Sin_Cos_pairs=2/2")


def execute(root, grids):
    import numpy as np
    import tensorflow as tf

    sys.path.insert(0, str(root))
    from tensor2tensor.models import common_attention as ca
    from tensor2tensor.models import transformer as tr
    for mod in (ca, tr):
        assert Path(mod.__file__).resolve().parent == root / "tensor2tensor" / "models"

    print("Python {}  TensorFlow {}  NumPy {}  CPU float32".format(
        platform.python_version(), tf.__version__, np.__version__))
    hp = tr.transformer_base()
    print("transformer_base  hidden_size={}  pos={}".format(hp.hidden_size, hp.pos))
    assert hp.hidden_size == 512 and hp.pos == "timing"
    config = tf.ConfigProto(device_count={"GPU": 0}, intra_op_parallelism_threads=1,
                            inter_op_parallelism_threads=1)
    with tf.Graph().as_default(), tf.Session(config=config) as sess:
        # Nonzero synthetic embeddings. Hold the target-space variable fixed
        # between the on/off calls, and isolate only the added positional term.
        x = tf.fill([1, 2, hp.hidden_size], 0.25)
        off = copy.copy(hp)
        off.pos = "none"

        def prepare(h):
            enc = tr.transformer_prepare_encoder(x, tf.constant(8), h)[0]
            dec = tr.transformer_prepare_decoder(x, h)[0]
            return enc, dec

        with tf.variable_scope("probe", initializer=tf.constant_initializer(0.125)) as scope:
            on_e, on_d = prepare(hp)
            scope.reuse_variables()
            off_e, off_d = prepare(off)
        direct = ca.add_timing_signal_1d(tf.zeros_like(x))
        sess.run(tf.global_variables_initializer())
        for name, delta in (("encoder", on_e - off_e), ("decoder", on_d - off_d)):
            err = sess.run(tf.reduce_max(tf.abs(delta - direct)))
            print("  {} d=512  max_abs_error((timing-none)-direct)={:.3g}".format(name, err))
            assert err <= 2e-7

        for d, (paper, inclusive) in grids:
            m = d // 2
            raw = sess.run(ca.add_timing_signal_1d(tf.zeros([1, 2, d])))[0]
            # Grouped sines, then cosines -> interleaved sin, cos by pair.
            zero, one = raw.reshape(2, 2, m).transpose(0, 2, 1).reshape(2, d)
            assert np.array_equal(zero, vector(paper, 0))
            assert abs(one[0] - math.sin(1)) < 1e-6
            obs = recover(raw)
            rel = max(abs(a / b - 1) for a, b in zip(obs, inclusive))
            hits = sum(any(abs(w / ref - 1) <= 2e-6 for ref in paper) for w in obs)
            measured = dot(raw[0], raw[1])
            print("  d={}  p0_exact=yes  sin_last(1)={:.12g}  dot(0,1)={:.9f}"
                  .format(d, one[-2], measured))
            print("  matches_any_paper_frequency={}/{}  max_rel_error_inclusive={:.3g}"
                  .format(hits, m, rel))
            assert rel <= 2e-6 and hits == 1
            assert abs(measured - sum(map(math.cos, inclusive))) <= 1e-5
            assert abs(measured - sum(map(math.cos, paper))) > 1e-5
            ratios = [1 - w / ref for w, ref in zip(obs, paper)]
            assert ratios.index(max(ratios)) == m - 1
            assert abs(max(ratios) - (1 - 10000 ** (-1 / m))) <= 2e-6
            print("  max_drop_vs_same_index_paper={:.5%}  pair_index={}"
                  .format(max(ratios), m - 1))

            # Positive control: adjust only the upper scale to the last
            # scale actually attained by the paper's printed formula.
            upper = 1 / paper[-1]
            alt = sess.run(ca.add_timing_signal_1d(
                tf.zeros([1, 2, d]), max_timescale=upper))[0]
            errors = [abs(a / b - 1) for a, b in zip(recover(alt), paper)]
            count = sum(error <= 2e-6 for error in errors)
            print("  max_timescale={:.9f}  aligned={}/{}  max_rel_error_paper={:.3g}"
                  .format(upper, count, m, max(errors)))
            assert count == m

            if d == 512:
                reference = raw
                # Additional check at a position within the base length limit.
                y = sess.run(ca.add_timing_signal_1d(tf.zeros([1, 101, d])))[0]
                print("  position=100  pair_index=128  sin_paper={:.9f}  sin_T2T={:.9f}"
                      .format(math.sin(100 * paper[128]), y[100, 128]))
                assert abs(y[100, 128] - math.sin(100 * inclusive[128])) <= 2e-6
    train_path(tf, np, config, reference)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--t2t", type=Path, help="path to the trusted v1.0.3 source tree")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Run without -O so all comparisons are checked.")
    print("Independent arithmetic, position indices 0 and 1")
    grids = []
    for d in (4, 512):
        paper, inclusive = grid(d)
        describe("paper", paper)
        describe("inclusive", inclusive)
        grids.append((d, (paper, inclusive)))
    if args.t2t:
        print("Upstream function execution")
        execute(args.t2t.resolve(), grids)
    else:
        print("Arithmetic only. No Tensor2Tensor code was run.")


if __name__ == "__main__":
    main()
