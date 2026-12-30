"""Run a deterministic, open-loop qpos sequence in the RGB ranking scene.

Use the same Python, ROBO_ROOT and ROBO_ARM as audit.py. Give the paths to
the ALOHA-AgileX clean_50 archive for blocks_ranking_rgb, then the archive for
stack_blocks_three. Read only hashes listed below. No pickle data is loaded.
"""
import argparse
import ast
import contextlib
import csv
import hashlib
import io
import sys
import zipfile
from pathlib import Path

import h5py
import numpy as np

import audit

PACK = "aloha-agilex_clean_50/"
RGB_SEEDS = "3a5603d2b7003642732334b8dec9ea496d402775625a44a4e398912bbc68f74d"
STACK_SEEDS = "11a384237e6721047d2f46ecb80b25cb51ad0aec6d554f2b241df5b782c15c30"
STACK_DATA = "7ace1b94ff6eeda473d5a092cb92a27a80da6d2574618b919bc98743f61552bb"
STACK_SRC = "b19f1f1c5a3a2c7c7312a4e1b2e577ccd269ebb0c444c287fecbc16ff5b47fb9"


def checked(raw, digest):
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("Input hash mismatch")
    return raw


def load(rgb, stack):
    for path, digest in ((rgb, RGB_SEEDS), (stack, STACK_SEEDS)):
        with zipfile.ZipFile(path) as z:
            seeds = checked(z.read(PACK + "seed.txt"), digest)
            if int(seeds.split()[5]) != 5:
                raise ValueError("Unexpected episode index")
    with zipfile.ZipFile(stack) as z:
        raw = checked(z.read(PACK + "data/episode5.hdf5"), STACK_DATA)
    with h5py.File(io.BytesIO(raw), "r") as f:
        actions = f["joint_action/vector"][:]
    if actions.shape != (466, 14) or not np.isfinite(actions).all():
        raise ValueError("Unexpected action data")
    source = Path(audit.SOURCE) / "envs" / "stack_blocks_three.py"
    tree = ast.parse(checked(source.read_bytes(), STACK_SRC))
    node, = [n for n in ast.walk(tree)
             if isinstance(n, ast.FunctionDef) and n.name == "check_success"]
    ns = {"np": np}
    exec(compile(ast.Module([node], []), str(source), "exec"), ns)
    return actions, ns["check_success"]


def write_state(writer, env, stack_check, delta, phase):
    names = ("1", "2", "3", "T")
    contacts = set()
    for c in env.world.get_contacts():
        pair = sorted(b.entity.name for b in c.bodies)
        if not any(name in names[:3] for name in pair):
            continue
        if any(np.linalg.norm(p.impulse) > 1e-6 for p in c.points):
            contacts.add("+".join(pair))
    positions = np.array([b.get_pose().p for b in env.blocks])
    writer.writerow([delta, phase, env.take_action_cnt, env.t, int(env.eval_success),
                     int(env.check_success()), int(stack_check(env)),
                     int(env.is_left_gripper_open()), int(env.is_right_gripper_open()),
                     "|".join(sorted(contacts)), f"{2 * env.halves[0]:.9f}",
                     *(f"{v:.9f}" for v in positions.flat)])
    sys.stdout.flush()


def trial(actions, stack_check, delta, writer):
    # All actuation is through the policy interface. There are no expert
    # segments. The unused joint paths are empty.
    env = audit.init("rgb", 5, ["left", "right", "right"], {"left": [], "right": []}, True)
    env.block, env.arm, env.stage = 3, "right", "commands"
    write_state(writer, env, stack_check, delta, "initial")
    for i, cmd in enumerate(actions.copy()):
        # Offsets are in radians. Action indices are zero-based. Joint 1 on
        # each arm rotates around a vertical axis. Leave green unchanged.
        cmd[0] += delta * np.interp(i, [84, 115, 163, 190], [0, 1, 1, 0])
        cmd[7] -= delta * np.interp(i, [393, 419], [0, 1])
        with contextlib.redirect_stdout(io.StringIO()):
            env.take_action(cmd)
        if i in (160, 320):
            write_state(writer, env, stack_check, delta, "intermediate")
        if env.eval_success:
            break
    write_state(writer, env, stack_check, delta, "stop")
    # The next second is diagnostic only. No action or reward update.
    for _ in range(250):
        env.scene.step()
    write_state(writer, env, stack_check, delta, "plus_1s")
    env.scene = env._take_picture = None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rgb", type=Path)
    parser.add_argument("stack", type=Path)
    parser.add_argument("--offset", type=float, nargs="+", default=[0, 0.023])
    args = parser.parse_args()
    actions, score = load(args.rgb, args.stack)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["offset_rad", "phase", "calls", "physics_step", "latched",
                     "rgb", "stack", "left_open", "right_open", "contacts", "edge_m",
                     *(axis + str(i) for i in (1, 2, 3) for axis in "xyz")])
    for offset in args.offset:
        trial(actions, score, offset, writer)
