"""Find matching initial draws. Optionally replay high-frequency plans.
Only the separate collision.py experiment uses the policy interface.
"""
import argparse
import ast
import csv
from copy import deepcopy
from pathlib import Path
import sys
from types import SimpleNamespace
import zipfile

import numpy as np

import audit
import collision


def seeds(path, digest):
    with zipfile.ZipFile(path) as z:
        raw = collision.checked(z.read(collision.PACK + "seed.txt"), digest)
    return list(map(int, raw.split()))


def sample(source, seed):
    """Run the original sampler with a capture callback before settling."""
    tree = ast.parse(source)
    node, = [n for n in ast.walk(tree)
             if isinstance(n, ast.FunctionDef) and n.name == "load_actors"]
    ns = dict(np=np, deepcopy=deepcopy, rand_pose=audit.rand_pose,
              create_box=lambda **kwargs: kwargs)
    exec(compile(ast.Module([node], []), "load_actors", "exec"), ns)
    env = SimpleNamespace(prohibited_area=[], add_prohibit_area=lambda *a, **k: None,
                          table_z_bias=0.0)
    np.random.seed(seed)
    np.random.uniform(0, 0)
    for _ in range(2):
        np.random.randn(3)
        np.random.uniform(0, 0)
    ns["load_actors"](env)
    poses = np.stack([np.r_[block["pose"].p[:2], block["pose"].q]
                      for block in (env.block1, env.block2, env.block3)])
    return poses, 2 * env.block1["half_size"][0]


def matched(rgb, stack):
    base = Path(audit.SOURCE) / "envs"
    a = "blocks_ranking_rgb.py"
    rgb_src = collision.checked((base / a).read_bytes(), audit.HASHES[a])
    stack_src = collision.checked((base / "stack_blocks_three.py").read_bytes(),
                                  collision.STACK_SRC)
    rgb_seeds = seeds(rgb, collision.RGB_SEEDS)
    for i, seed in enumerate(seeds(stack, collision.STACK_SEEDS)):
        if seed not in rgb_seeds:
            continue
        poses, edge = sample(rgb_src, seed)
        other, _ = sample(stack_src, seed)
        if np.array_equal(poses, other):
            yield i, rgb_seeds.index(seed), seed, edge


def dense_trial(path, ep, stack_check):
    seed, arms, plan, ref = audit.load(path, ep)
    env = audit.init("rgb", seed, arms, plan, False)
    prev = None
    for i, side in enumerate(arms):
        env.block, env.arm = i + 1, side
        for stage in audit.STAGES:
            audit.advance(env, stage, prev is not None and prev != side)
        prev = side
    obs = np.array(env.samples)
    if obs.shape != ref.shape or not np.array_equal(obs[:, :14], ref[:, :14]):
        raise ValueError("Recorded joint targets do not match dense replay")
    for _ in range(250):
        env.scene.step()
    xs = [b.get_pose().p[0] for b in env.blocks]
    result = [len(obs), int(env.first is not None), int(env.check_success()),
              int(stack_check(env)), *(f"{x:.9f}" for x in xs)]
    env.scene = env._take_picture = None
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rgb", type=Path)
    parser.add_argument("stack", type=Path)
    parser.add_argument("--dense", action="store_true")
    args = parser.parse_args()
    rows = sorted(matched(args.rgb, args.stack), key=lambda r: -r[3])
    _, check = collision.load(args.rgb, args.stack)
    w = csv.writer(sys.stdout, lineterminator="\n")
    fields = ["stack_episode", "rgb_episode", "seed", "rgb_edge_m"]
    if args.dense:
        fields += ["joint_frames", "rgb_ever", "rgb_after", "stack_after",
                   "x1_after", "x2_after", "x3_after"]
    w.writerow(fields)
    for ep, rgb_ep, seed, edge in rows:
        result = [ep, rgb_ep, seed, f"{edge:.9f}"]
        if args.dense:
            result += dense_trial(args.stack, ep, check) if edge > 0.038 else [""] * 7
        w.writerow(result)
        sys.stdout.flush()
