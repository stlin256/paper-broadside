"""Offline CPU probe. Run with a local ACT Git clone containing both commits.
Only the hash-checked argument parser, main, eval_bc and constants are loaded.
No trained policy, external checkpoint, simulator or hardware is used.
"""

import argparse
import ast
import contextlib
import hashlib
import io
import math
import os
import pickle
import subprocess
import sys
import tempfile
import types
from pathlib import Path
from unittest.mock import patch

import numpy as np
import torch

BASE = "742c753c0d4a5d87076c8f69e5628c79a8cc5488"
FIX = "15ae97802f75266b27ed8e4f90558fb85545080c"
HASHES = {
    BASE: "f2b057cd497f3fef20bdc4197879d1c02e1c751f83154cce0183fcc10f7e2540",
    FIX: "d7d861e1f318b59138d6c71d956d33f8883db0d75d111b2051ac62817f3ddad9",
    "constants": "2e27d4412e2b7e1f2e4148105fdf514d8c52ec6c8f1c86ef0549c475e8b91d86",
}
D, K, T = 14, 100, 400
MU, SD, TOL = 0.25, 0.125, 1e-10


def source(repo, rev, path, digest):
    data = subprocess.check_output(["git", "-C", repo, "show", rev + ":" + path])
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Source hash mismatch: " + path)
    return data.decode("utf8")


def paper(rows):
    """RSS 2023, Algorithm 2, oldest first. Include each written prediction."""
    w = [math.exp(-0.01 * i) for i in range(len(rows))]
    return np.array(
        [math.fsum(a * b for a, b in zip(w, col)) / math.fsum(w) for col in zip(*rows)]
    )


def inputs():
    """Each tuple gives the old and new rows at t=1, then the observed axis."""
    cases = []
    for name, old, new in [
        ("dense", 1, 1),
        ("zero", 1, 0),
        ("plus", 1, 1e-6),
        ("minus", 1, -1e-6),
        ("old_zero", 0, 1),
        ("both", 0, 0),
    ]:
        cases.append((name, [old] + [1] * 13, [new, 3] + [1] * 12, 1))
    for i in range(D):
        for r in range(2):
            a, b = [1] * D, [1] * D
            j = (i + 1) % D
            b[j] = 3
            (a, b)[r][i] = 0
            cases.append((f"axis{i + 1}_{'new' if r else 'old'}", a, b, j))
    # Fill the remaining 16 slots in eval_bc's 50 rollouts with nonzero controls.
    for p in range(1, 9):
        for sign in (-1, 1):
            x = sign * 2.0 ** (-p)
            cases.append((f"x={x}", [1] * D, [x, 3] + [1] * 12, 1))
    return cases


class Probe:
    """Send synthetic chunks. Capture the unmodified eval_bc -> env.step boundary."""

    task = types.SimpleNamespace(max_reward=1)
    obs = types.SimpleNamespace(observation={"images": {}, "qpos": np.zeros(D)}, reward=0)

    def __init__(self):
        self.steps, self.calls = [], []

    def reset(self):
        self.steps.append([])
        self.calls.append([])
        return self.obs

    def step(self, target):
        self.steps[-1].append(target.copy())
        return self.obs

    def __call__(self, *_):
        r, t = len(self.steps) - 1, len(self.steps[-1])
        self.calls[-1].append(t)
        chunk = torch.ones((1, K, D), dtype=torch.float32)
        if t == 0:
            chunk[0, 1] = torch.tensor(CASES[r][1])
            if r == 5:
                chunk[0, 0, :2] = torch.tensor([0, 3])
        elif t == 1:
            chunk[0, 0] = torch.tensor(CASES[r][2])
        elif t == K:
            chunk[0, 0, :2] = torch.tensor([0 if r % 2 else 1, 3])
        return chunk

    def load_state_dict(self, _):
        pass

    def cuda(self):
        pass

    def eval(self):
        pass


def run(repo, rev, ensemble):
    src = source(repo, rev, "imitate_episodes.py", HASHES[rev])
    tree = ast.parse(src)
    tree.body = [
        n
        for n in tree.body
        if isinstance(n, ast.If)
        or (isinstance(n, ast.FunctionDef) and n.name in {"main", "eval_bc"})
    ]
    code = compile(tree, "imitate_episodes.py", "exec")
    const = types.ModuleType("constants")
    const.__file__ = "constants.py"
    exec(source(repo, rev, "constants.py", HASHES["constants"]), vars(const))
    probe = Probe()
    fake_env = types.SimpleNamespace(make_sim_env=lambda _: probe)

    def noop(*a, **kw):
        return None

    ns = dict(
        __name__="__main__",
        argparse=argparse,
        torch=torch,
        np=np,
        os=os,
        pickle=pickle,
        exit=sys.exit,
        set_seed=noop,
        BOX_POSE=[None],
        sample_box_pose=noop,
        get_image=noop,
        make_policy=lambda *_: probe,
        plt=types.SimpleNamespace(close=noop),
        DT=const.DT,
        save_videos=noop,
    )
    with tempfile.TemporaryDirectory() as tmp, contextlib.ExitStack() as stack:
        # Only a locally generated stats file, no third-party pickle or model.
        with (Path(tmp) / "dataset_stats.pkl").open("wb") as f:
            pickle.dump(
                dict(
                    qpos_mean=np.zeros(D),
                    qpos_std=np.ones(D),
                    action_mean=np.full(D, MU),
                    action_std=np.full(D, SD),
                ),
                f,
            )
        args = ["imitate_episodes.py", "--ckpt_dir", tmp] + (
            "--task_name sim_transfer_cube_scripted --policy_class ACT --kl_weight 10 "
            "--chunk_size 100 --hidden_dim 512 --batch_size 8 --dim_feedforward 3200 "
            "--num_epochs 2000 --lr 1e-5 --seed 0 --eval"
        ).split()
        if ensemble:
            args.append("--temporal_agg")
        stack.enter_context(patch.dict(sys.modules, {"constants": const, "sim_env": fake_env}))
        stack.enter_context(patch.object(sys, "argv", args))
        stack.enter_context(patch.object(torch.Tensor, "cuda", lambda self: self))
        stack.enter_context(patch.object(torch, "load", noop))
        stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        try:
            exec(code, ns)
        except SystemExit as exc:
            if exc.code not in (None, 0):
                raise
    expected_calls = list(range(0, T, 1 if ensemble else K))
    assert probe.calls == [expected_calls] * len(CASES)
    out = np.asarray(probe.steps)
    assert out.shape == (50, T, D) and np.isfinite(out).all()
    return (out - MU) / SD, out


def check(repo):
    main, targets = run(repo, BASE, True)
    fixed, _ = run(repo, FIX, True)
    off, _ = run(repo, BASE, False)
    ref, no_te = np.ones_like(main), np.ones_like(off)
    print("case axis1based paper main pr57 main_target main_noTE")
    for r, (name, a, b, j) in enumerate(CASES):
        ref[r, 1] = paper([a, b])
        no_te[r, 1] = a
        if r == 5:
            ref[r, 0, :2] = no_te[r, 0, :2] = [0, 3]
        last = [0 if r % 2 else 1, 3] + [1] * 12
        ref[r, K] = paper([[1] * D] * (K - 1) + [last])
        no_te[r, K] = last
        values = [arr[r, 1, j] for arr in (ref, main, fixed, targets, off)]
        print(name, j + 1, *(f"{v:.12f}" for v in values))
    # Check all coordinates, including the unmodified spans and expired chunks.
    np.testing.assert_allclose(fixed, ref, atol=TOL, rtol=0)
    np.testing.assert_allclose(off, no_te, atol=TOL, rtol=0)
    predicted = ref.copy()
    for r, (_, a, b, _) in enumerate(CASES):
        keep = [v for v in [a, b] if 0 not in v]
        predicted[r, 1] = paper(keep) if keep else np.zeros(D)
    predicted[5, 0] = 0
    predicted[1::2, K] = 1
    np.testing.assert_allclose(main, predicted, atol=TOL, rtol=0)
    different = np.any(np.abs(main - ref) > TOL, axis=2)
    print("t=1 axis sweep mismatches", int(different[6:34, 1].sum()), "/ 28")
    print(
        "t=0 only row, second coordinate (paper/main/pr57/target)",
        *(arr[5, 0, 1] for arr in (ref, main, fixed, targets)),
    )
    for r in (0, 1):
        print(
            "t=100 newest x=",
            int(no_te[r, K, 0]),
            "second (paper/main/pr57/noTE)",
            *(f"{arr[r, K, 1]:.12f}" for arr in (ref, main, fixed, off)),
        )
    print("Calls per synthetic rollout (main/pr57/noTE): 400/400/4 verified")
    print("max_abs_error: main_dense_t1_vs_paper, pr57_vs_paper, off_vs_chunk_only")
    controls = [0, 2, 3] + list(range(34, 50))
    print(
        *(
            f"{x:.3g}"
            for x in [
                np.abs(main[controls, 1] - ref[controls, 1]).max(),
                np.abs(fixed - ref).max(),
                np.abs(off - no_te).max(),
            ]
        )
    )
    print("PASS. Synthetic inputs only. No measured task success rates.")


CASES = inputs()
if __name__ == "__main__":
    if len(sys.argv) != 2 or not __debug__:
        raise SystemExit("Usage: python check.py PATH_TO_ACT_CLONE (without -O)")
    print("Python", sys.version.split()[0], "torch", torch.__version__, "numpy", np.__version__)
    print("CPU", "main", BASE, "pr57", FIX, "atol", TOL)
    check(sys.argv[1])
