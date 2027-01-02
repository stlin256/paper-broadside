"""Paired, CPU-only audit of the RIQL baseline's D4RL timeout path.

Only the named definitions and training statements from digest-pinned sources
run. No simulator, untrusted checkpoints, telemetry or training launcher.
"""
import argparse
import ast
from collections import defaultdict
import copy
from dataclasses import dataclass
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import platform
import random
import sys
from types import SimpleNamespace
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.request import urlopen

import h5py
import numpy as np
import torch
from torch import nn
from torch.optim.lr_scheduler import CosineAnnealingLR

RDT = "865fb60632153ed7d8a49e7941b675f026480006"
DEP = "71a9549f2091accff93eeff68f1f3ab2c0e0a288"
CASE = "89141a689b0353b0dac3da5cba60da4b1b16254d"
BASE = f"https://raw.githubusercontent.com/jiawei415/RobustDecisionTransformer/{RDT}/"
D4 = "https://raw.githubusercontent.com/Farama-Foundation/D4RL/{}/d4rl/"
DATA = "walker2d_medium_replay-v2.hdf5"
FILES = {
    "case.py": (D4.format(CASE) + "__init__.py", "e9ecb8876c592bd94af05ba206be960b8bf51652215acb47ee5859ef30ceb01a"),
    "dep.py": (D4.format(DEP) + "__init__.py", "e553e6157ad01efd1e7bc43ffc6260211dd0d9792c5d47145bbd767948aca750"),
    "requirements.txt": (BASE + "requirements.txt", "c0ab05b21653486b29b5058a6fae9c642cdcddde88cfffeede82646cd6c539f7"),
    "RIQL.py": (BASE + "algos/RIQL.py", "a8f1f673bc8d631526f1ae6b05974c70b14f10919dcca866819b21f74dc96f27"),
    "networks.py": (BASE + "utils/networks.py", "03783ba76e52122794980c94e95615c7030b3c9d62e2bae526c8b6e5e6180d23"),
    "ratio_dataset.py": (BASE + "utils/ratio_dataset.py", "70158fb98ba01b67ac96b4c7e40e797e08a51803cf8ae7c1df0623a74379a436"),
    DATA: ("https://rail.eecs.berkeley.edu/datasets/offline_rl/gym_mujoco_v2/walker2d_medium_replay-v2.hdf5",
           "e75de96a4f77acf7d4e0d6fdf0d7ccb177c26c44bb4388e4fd99f543ccfa18db"),
}


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def inputs(cache, offline):
    cache.mkdir(exist_ok=True, parents=True)
    sources = {}
    for name, (url, expected) in FILES.items():
        path = cache / name
        if path.exists():
            data = path.read_bytes()
        else:
            check(not offline, f"Missing {name} in offline mode")
            with urlopen(url, timeout=180) as response:
                data = response.read()
        check(sha256(data).hexdigest() == expected, f"Input mismatch: {name}")
        if not path.exists():
            path.write_bytes(data)
        if name != DATA:
            sources[name] = data.decode("utf-8")
    return sources


def execute(nodes, filename, scope):
    code = compile(ast.Module(body=nodes, type_ignores=[]), filename, "exec")
    exec(code, scope)


def definitions(text, names, scope, filename):
    wanted = names.split()
    nodes = [n for n in ast.parse(text).body if isinstance(n, (ast.ClassDef, ast.FunctionDef))
             and n.name in wanted]
    check(len(nodes) == len(wanted), f"Missing definitions in {filename}")
    execute(nodes, filename, scope)
    return nodes


def load_code(src):
    check(DEP in src["requirements.txt"].splitlines()[23], "Unexpected D4RL pin")
    scope = dict(globals(), __file__="RIQL.py", TensorBatch=List[torch.Tensor], EXP_ADV_MAX=100.)
    segments = []
    for file in ("case.py", "dep.py"):
        node, = definitions(src[file], "qlearning_dataset", scope, file)
        segments.append(ast.get_source_segment(src[file], node))
    check(segments[0] == segments[1], "Converter changed")
    scope["d4rl"] = SimpleNamespace(qlearning_dataset=scope["qlearning_dataset"])
    definitions(src["networks.py"], "Squeeze MLP", scope, "networks.py")
    definitions(src["RIQL.py"], """
        TrainConfig soft_update compute_mean_std normalize_states ReplayBuffer
        smooth_l1_loss asymmetric_l2_loss VectorizedLinear DeterministicPolicy
        VectorizedQ ValueFunction ImplicitQLearning
    """, scope, "RIQL.py")
    nodes = next(n.body for n in ast.parse(src["RIQL.py"]).body
                 if isinstance(n, ast.FunctionDef) and n.name == "train")
    scope["setup"] = [n for n in nodes if 789 <= n.lineno <= 873]
    check((scope["setup"][0].lineno, scope["setup"][-1].lineno) == (789, 873), "Wrong slice")
    return scope, sha256(segments[0].encode()).hexdigest()


def sample(src, raw, config):
    # Original segmentation, sampling and concatenation. Adapt only I/O and progress.
    saved = {}
    local = dict(os=os, random=random, np=np, defaultdict=defaultdict,
                 gym=SimpleNamespace(make=lambda name: SimpleNamespace(get_dataset=lambda **kw: raw)),
                 torch=SimpleNamespace(save=lambda data, path: saved.update(data)),
                 trange=lambda n, **kw: range(n), print=lambda *args: None)
    definitions(src["ratio_dataset.py"], "ratio_dataset", local, "ratio_dataset.py")
    local["ratio_dataset"](".", config.env, config.sample_ratio)
    # Independently map each resulting record back to its original row.
    ends = np.flatnonzero(raw["terminals"] | raw["timeouts"])
    starts = np.r_[0, ends[:-1] + 1]
    chosen = random.Random(1234).sample(range(len(ends)), int(len(ends) * config.sample_ratio))
    ids = np.concatenate([np.arange(starts[k], ends[k]+1) for k in chosen])
    for key in ("terminals", "timeouts", "rewards", "actions", "observations"):
        np.testing.assert_array_equal(saved[key], raw[key][ids])
    check("next_observations" not in saved, "Stored successor retained")
    return saved, ids, chosen


def census(q, data, ids, raw):
    converted = q(None, data, terminate_on_end=True)
    done, timeout = data["terminals"][:-1], data["timeouts"][:-1]
    obs = converted["next_observations"]
    np.testing.assert_array_equal(converted["terminals"], done)
    np.testing.assert_array_equal(obs, data["observations"][1:])
    diff = np.any(obs != raw["next_observations"][ids[:-1]], axis=1)
    groups = {"timeout": timeout & ~done, "terminal": done & ~timeout,
              "both": done & timeout, "ordinary": ~(done | timeout)}
    result = {"rows": len(ids), "converted": len(obs),
              "last_timeout": bool(data["timeouts"][-1]), "last_terminal": bool(data["terminals"][-1])}
    for name, mask in groups.items():
        result[name] = dict(n=int(mask.sum()), done=int(done[mask].sum()),
                            next_diff=int(diff[mask].sum()))
    return result, groups


def setup(scope, config, part, seed):
    torch.manual_seed(seed)
    np.random.seed(seed)
    env = SimpleNamespace(seed=lambda n: None)
    scope.update(config=config, dataset=part, env=env, wrap_env=lambda env, **kw: env,
                 state_dim=17, action_dim=6, max_action=1.,
                 logger=SimpleNamespace(info=lambda *args: None))
    # Includes the original call with terminate_on_end=True, scaling, loading,
    # network construction, optimizers and trainer. Does not invoke Gym or logging.
    execute(scope["setup"], "RIQL.py", scope)
    buf = scope["replay_buffer"]
    np.testing.assert_array_equal(buf._dones.numpy().ravel(), part["terminals"][:-1])
    norm = scope["normalize_states"]
    np.testing.assert_array_equal(buf._next_states.numpy(),
                                  norm(part["observations"][1:], scope["state_mean"], scope["state_std"]))

    def make_trainer():
        torch.manual_seed(seed)
        execute([n for n in scope["setup"] if n.lineno >= 832], "RIQL.py", scope)
        return scope["trainer"]

    return buf, make_trainer


def at(buf, idx):
    return [array[idx] for array in (buf._states, buf._actions, buf._rewards,
                                     buf._next_states, buf._dones, buf._attack_indexes)]


def batches(buf, groups, size):
    # Enriched diagnostic batch, then a fixed block of draws, always at initialization.
    special = [np.flatnonzero(groups[k]) for k in ("timeout", "terminal")]
    idx = np.concatenate(special + [np.flatnonzero(groups["ordinary"])[:len(special[0])]])
    yield "boundary", idx, at(buf, idx), None
    shadow = np.random.RandomState(0)
    shadow.set_state(np.random.get_state())
    for draw in range(1, 33):
        idx = shadow.randint(0, buf._size, size=size)
        batch = buf.sample_index(size)
        for actual, expected in zip(batch, at(buf, idx)):
            check(torch.equal(actual, expected), "Random index alignment failed")
        name = "hit" if groups["timeout"][idx].any() else "miss"
        yield name, idx, batch, draw


def update(make_trainer, batch):
    model = make_trainer()
    initial = sha256()
    for net in (model.qf, model.vf, model.actor):
        for param in net.parameters():
            initial.update(param.detach().numpy().tobytes())
    captured = {}

    def observe(frame, event, arg):
        if event == "return" and frame.f_code is model._update_q.__code__:
            captured["qs"] = frame.f_locals["qs"].detach().clone()
            for key in ("targets", "next_v"):
                captured[key] = frame.f_locals[key].detach().reshape(-1).clone()

    old = sys.getprofile()
    try:
        sys.setprofile(observe)
        log = model.train(batch)
    finally:
        sys.setprofile(old)
    y = captured["targets"]
    v = captured["next_v"]
    prediction = (batch[2].flatten() + (1 - batch[4].flatten()) * .99 * v).clamp(-100, 1000)
    check(torch.equal(prediction, y) and torch.isfinite(y).all(), "Unexpected targets")
    weights = torch.cat([p.detach().flatten() for p in model.qf.parameters()])
    gradient = torch.cat([p.grad.flatten() for p in model.qf.parameters()])
    check(model.sigma == 1., "Unexpected loss scale")
    residual = captured["qs"] - y
    return dict(y=y, v=v, loss=log["q_loss"], weights=weights, grad=gradient, init=initial.digest(),
                residual=residual, slope=residual.clamp(-1., 1.))


def compare(model, batch, stored, mask):
    outcomes = {}
    for name in ("next", "done", "file", "both"):
        run = [b.clone() for b in batch]
        if name in ("done", "both"):
            run[4][mask, 0] = 1.
        if name in ("file", "both"):
            run[3] = stored.clone()
        outcomes[name] = update(model, run)
    ref = outcomes["next"]
    check(all(out["init"] == ref["init"] for out in outcomes.values()), "Unpaired weights")
    check(torch.equal(outcomes["done"]["y"], outcomes["both"]["y"]), "Mask control failed")
    summary = {}
    for name, result in outcomes.items():
        dy = (result["y"] - ref["y"]).abs()
        check(not dy[~mask].any(), "Unexpected non-timeout change")
        slopes = (result["slope"] != ref["slope"]).any(dim=0)
        if not slopes.any():
            check(torch.equal(result["grad"], ref["grad"]), "Unexpected gradient change")
        summary[name] = dict(q_loss=result["loss"], changed=int((dy != 0).sum()),
                             slope_changed=int(slopes.sum()),
                             min_abs_residual=float(result["residual"][:, mask].abs().min()) if mask.any() else None,
                             mean_abs_timeout=float(dy[mask].mean()) if mask.any() else None,
                             max_abs=float(dy.max()),
                             max_grad_diff=float((result["grad"] - ref["grad"]).abs().max()),
                             max_weight_diff=float((result["weights"] - ref["weights"]).abs().max()))
    check(torch.equal(outcomes["done"]["weights"], outcomes["both"]["weights"]), "Masked Q differs")
    if not mask.any():
        check(all(v["max_weight_diff"] == v["max_grad_diff"] == 0. for v in summary.values()),
              "Negative control failed")
    return summary, outcomes


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--offline", action="store_true")
    args = p.parse_args()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    src = inputs(args.cache, args.offline)
    scope, digest = load_code(src)
    with h5py.File(args.cache / DATA, "r") as f:
        raw = {k: f[k][:] for k in ("observations", "actions", "rewards", "terminals",
                                     "timeouts", "next_observations")}
    cfg = scope["TrainConfig"](device="cpu")
    check(cfg.env == "walker2d-medium-replay-v2" and cfg.sample_ratio == .1 and cfg.normalize
          and not cfg.normalize_reward and cfg.corruption_mode == "none", "Unexpected config")
    part, ids, chosen = sample(src, raw, cfg)
    cfg.buffer_size = len(ids) - 1
    q = scope["d4rl"].qlearning_dataset
    full, _ = census(q, raw, np.arange(len(raw["rewards"])), raw)
    subset, groups = census(q, part, ids, raw)
    result = dict(runtime=dict(python=platform.python_version(), torch=torch.__version__,
                               numpy=np.__version__, h5py=h5py.__version__, device="cpu", threads=1),
                  inputs={name: dict(url=url, sha256=h) for name, (url, h) in FILES.items()},
                  function_sha256=digest, full=full, subset=subset, trajectory_seed=1234,
                  selected_segments=chosen, tests=[], examples=[], draws=[])
    for seed in range(5):
        buf, trainer = setup(scope, cfg, part, seed)
        norm = scope["normalize_states"]
        stored = torch.from_numpy(norm(raw["next_observations"][ids[:-1]],
                                       scope["state_mean"], scope["state_std"]))
        for name, idx, batch, draw in batches(buf, groups, cfg.batch_size):
            mask = torch.from_numpy(groups["timeout"][idx])
            summary, outcomes = compare(trainer, batch, stored[idx], mask)
            if name == "boundary" or mask.any():
                result["tests"].append(dict(seed=seed, batch=name, draw=draw, size=len(idx),
                                            timeouts=int(mask.sum()), variants=summary,
                                            timeout_rows=idx[mask.numpy()].tolist()))
            if draw is not None:
                result["draws"].append(dict(seed=seed, draw=draw, timeouts=int(mask.sum()),
                                             max_dy=max(x["max_abs"] for x in summary.values()),
                                             max_dgrad=max(x["max_grad_diff"] for x in summary.values()),
                                             max_dw=max(x["max_weight_diff"] for x in summary.values())))
            if name != "boundary" or seed != 0:
                continue
            for pos, i in enumerate(idx):
                kind = next(k for k, sel in groups.items() if sel[i])
                row = dict(kind=kind, i=int(i), raw=int(ids[i]), following=int(ids[i+1]),
                           reward=float(batch[2][pos, 0]))
                for variant, record in outcomes.items():
                    if variant in ("next", "file"):
                        row["v_" + variant] = float(record["v"][pos])
                    row["y_" + variant] = float(record["y"][pos])
                result["examples"].append(row)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes((json.dumps(result, indent=2, allow_nan=False) + "\n").encode())
    print(full, subset)
    print("Output SHA256:", sha256(args.out.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
