"""Headless CPU replay. See README for versions and data preparation.
The modes use separate, freshly initialized scenes. The measured bottle
is always a free, dynamic rigid body. No keyframes or attachments are used.
"""
from __future__ import annotations

import argparse
import ast
from contextlib import redirect_stdout
from copy import deepcopy
import csv
from hashlib import sha256
import io
import multiprocessing as mp
import os
import sys
from uuid import uuid4
from pathlib import Path
from urllib.request import urlopen
import xml.etree.ElementTree as ET

import numpy as np
import sapien
from sapien import Pose
import transforms3d as t3d
import yaml
from mplib.sapien_utils import SapienPlanner, SapienPlanningWorld

REV = "c971390b50c863002dccf0f62c28890bacb5336c"
TASKS = ("shake_bottle", "shake_bottle_horizontally")
HASH = {
    "robot/robot": "abdbdcfe1e46c386c2001f9786f1ec366e324927062825a62346741b7a30e63a",
    "utils/rand_create_actor": "6c409ff1d97528b9dc654d39cc34683f51af6e797c1c5d92c076c29c09f9bedb",
    "_base_task": "743a7d1edd7b8b5ad61a171c6cd86e593c975838e5a21060f7e6b901f4152660",
    TASKS[0]: "2e37395b302eb37ecac39b2a676ea119c4bf7a1dcc9e6df75cd683a5cf37b026",
    TASKS[1]: "def5f373a3a289c946bb32c6d01145672432dbe1d2b71a10992e5280d5f8dead",
}
STAGES = ("pregrasp", "approach", "close", "lift", "rotate", "shake", "return")


def sources(root):
    for stem, digest in HASH.items():
        path = f"envs/{stem}.py"
        file = root / "src" / path
        if not file.exists():
            url = f"https://raw.githubusercontent.com/RoboTwin-Platform/RoboTwin/{REV}/{path}"
            with urlopen(url, timeout=60) as stream:
                data = stream.read()
            if sha256(data).hexdigest() != digest:
                raise ValueError(path)
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(data)
        if sha256(file.read_bytes()).hexdigest() != digest:
            raise ValueError(path)


def extract(root, stem, names):
    path = root / "src/envs" / (stem + ".py")
    data = path.read_bytes()
    if sha256(data).hexdigest() != HASH[stem]:
        raise ValueError(path)
    wanted = names.split()
    nodes = [n for n in ast.walk(ast.parse(data)) if isinstance(n, ast.FunctionDef) and n.name in wanted]
    if sorted(n.name for n in nodes) != sorted(wanted):
        raise ValueError(names)
    scope = dict(os=os, np=np, sapien=sapien, deepcopy=deepcopy, t3d=t3d)
    exec(compile(ast.Module(nodes, []), str(path), "exec"), scope)
    return {name: scope[name] for name in wanted}


class Observer:
    render_freq = 0
    save_freq = 15
    table_z_bias = 0.
    eval_video_path = None
    step_lim = 700
    take_action_cnt = 0
    eval_success = False

    def _update_render(self):
        pass

    def _take_picture(self):
        self.samples.append(self.robot._trans_endpose(self.arm))

    def step(self):
        # The original controller calls self.scene.step(). Forward one PhysX
        # step and observe the predicate without terminating the expert replay.
        self.world.step()
        pose = self.bottle.get_pose()
        self.trace.append((self.stage, *pose.p, *pose.q, int(self.check_success())))


def configure(root):
    global ROOT, Robot, CT, rand_pose
    ROOT = root
    keys = ("_trans_endpose _init_robot_ init_joints move_to_homestate _entity_qf "
            "set_arm_joints get_normal_real_gripper_val set_gripper get_left_gripper_val "
            "get_right_gripper_val get_left_arm_jointState get_right_arm_jointState")
    Robot = type("Robot", (), extract(root, "robot/robot", keys))
    rand_pose = extract(root, "utils/rand_create_actor", "rand_pose")["rand_pose"]
    methods = extract(root, "_base_task", "take_dense_action take_action")
    CT = {t: type(t, (Observer,), {**methods, **extract(root, t, "check_success")}) for t in TASKS}


def init_robot(s):
    ag = ROOT / "assets/embodiments/aloha-agilex"
    cfg = yaml.safe_load((ag / "config.yml").read_bytes())
    original = ag / cfg["urdf_path"]
    tree = ET.parse(original)
    # Strip only render geometry. Keep joint, inertia and collision elements.
    for link in tree.findall("link"):
        for visual in link.findall("visual"):
            link.remove(visual)
    dst = original.with_name(f"physics_{uuid4().hex}.urdf")
    tree.write(dst, encoding="utf-8")
    cfg["urdf_path"] = str(dst.relative_to(ag))
    bot = Robot()
    try:
        bot._init_robot_(s, left_robot_file=str(ag), right_robot_file=str(ag),
                         left_embodiment_config=cfg, right_embodiment_config=cfg,
                         dual_arm_embodied=True)
    finally:
        dst.unlink()
    bot.init_joints()
    for link in bot.left_entity.get_links():
        link.set_mass(1)
    s.step()
    bot.move_to_homestate()
    for value in np.pad(np.linspace(0, 1, 200), (0, 100), mode="edge"):
        bot.set_gripper(value, "left", .005)
        bot.set_gripper(value, "right", .005)
        s.step()
    return bot


def sample_object(seed):
    # In a clean scene the table and both cameras consume RNG calls despite
    # zero randomization amplitude. Reproduce those calls before load_actors.
    np.random.seed(int(seed))
    np.random.uniform(0, 0)
    for _ in range(2):
        np.random.randn(3)
        np.random.uniform(0, 0)
    while True:
        pose = rand_pose([-.15, .15], [-.15, -.05], [.785], qpos=[0, 0, 1, 0],
                         rotate_rand=True, rotate_lim=[0, 0, np.pi/4])
        if abs(pose.p[0]) >= .1:
            break
    model = np.random.choice(list(range(20)))
    return pose, int(model)


def start(task, plan, policy, stability_check=None):
    env = CT[task]()
    env.arm = str(plan["arm"])
    env.world = s = sapien.Scene([sapien.physx.PhysxCpuSystem()])
    s.set_timestep(1/250)
    s.default_physical_material = s.create_physical_material(.5, .5, 0)
    s.add_ground(0, render=False)
    builder = s.create_actor_builder()
    builder.add_box_collision(pose=Pose([0, 0, -.025]), half_size=[.6, .35, .025],
                              material=s.default_physical_material)
    builder.set_initial_pose(Pose([0., 0., .74]))
    builder.build_static(name="table")
    env.robot = bot = init_robot(s)
    if policy:
        for side in ("left", "right"):
            world = SapienPlanningWorld(s, [bot.left_entity])
            planner = SapienPlanner(world, getattr(bot, side + "_move_group"))
            setattr(bot, side + "_mplib_planner", planner)
    pose, model = sample_object(plan["seed"])
    if model != int(plan["bottle_id"]) or env.arm != ("left" if pose.p[0] < 0 else "right"):
        raise ValueError("Scene metadata mismatch")
    obj = ROOT / "assets/objects/001_bottle"
    scale = json_file(obj / f"model_data{model}.json")["scale"]
    b = s.create_actor_builder()
    b.add_multiple_convex_collisions_from_file(filename=str(obj / f"collision/base{model}.glb"),
                                               scale=scale)
    b.set_initial_pose(pose)
    env.bottle = b.build(name="001_bottle")
    for c in env.bottle.get_components():
        if isinstance(c, sapien.physx.PhysxRigidDynamicComponent):
            c.mass = .01
    if stability_check is None:
        for _ in range(2500):
            s.step()
    else:
        env.scene = s
        env.stable, _ = stability_check(env)
    env.samples, env.trace = [], []
    env.scene = env
    return env


def json_file(path):
    import json
    return json.loads(path.read_bytes())


def segment(env, plan, phase, index):
    env.stage = STAGES.index(phase)
    cmd = dict(left_arm=None, right_arm=None, left_gripper=None, right_gripper=None)
    if index is None:
        cmd[env.arm + "_gripper"] = dict(result=np.pad(np.linspace(1, 0, 200), (0, 100), mode="edge"),
                                         num_step=300, per_step=-.005)
    else:
        cmd[env.arm + "_arm"] = dict(position=plan[f"q{index}"], velocity=plan[f"v{index}"])
    env.take_dense_action(cmd)


def vertical(bot, arm, up):
    entity = bot.left_entity
    chain = entity.create_pinocchio_model()
    indices = [entity.get_active_joints().index(j) for j in getattr(bot, arm + "_arm_joints")]
    end = entity.get_links().index(getattr(bot, arm + "_ee").child_link)
    mask = np.zeros(entity.dof, np.int32)
    mask[indices] = 1
    q = entity.qpos.copy()
    chain.compute_forward_kinematics(q)
    start_pose = chain.get_link_pose(end)
    goal = Pose(start_pose.p + [0, 0, up], start_pose.q)
    qout, ok, residual = chain.compute_inverse_kinematics(
        end, goal, initial_qpos=q, active_qmask=mask, eps=1e-6)
    if not ok:
        return None
    cmd = np.array(bot.get_left_arm_jointState() + bot.get_right_arm_jointState())
    offset = 0 if arm == "left" else 7
    cmd[offset:offset + 6] = qout[indices]
    return cmd


def trial(params):
    task, ep, mode, dump = params
    with np.load(ROOT / task / "plans" / f"episode{ep}.npz", allow_pickle=False) as ds:
        plan = dict(ds)
    with np.load(ROOT / task / "joints" / f"episode{ep}.npz", allow_pickle=False) as ds:
        ref = ds[str(plan["arm"])]
        actions = ds["action"]
    env = start(task, plan, mode != "expert")
    start_z = float(env.bottle.get_pose().p[2])
    log = dict(task=task, episode=ep, seed=int(plan["seed"]), arm=env.arm,
               model=int(plan["bottle_id"]), mode=mode, start_z=f"{start_z:.8f}")
    if mode != "sparse":
        for stage, index in [("pregrasp", 0), ("approach", 1), ("close", None)]:
            segment(env, plan, stage, index)
    if mode == "expert":
        segment(env, plan, "lift", 2)
        lift_end = len(env.trace)
        n = 10 + int(task == TASKS[1])
        for i in range(3, n):
            phase = "rotate" if i == 3 and n == 11 else ("return" if i == n-1 else "shake")
            segment(env, plan, phase, i)
        a = np.array(env.trace)
        close = np.flatnonzero(a[:, 0] == STAGES.index("close"))[-1]
        shake = np.flatnonzero(a[:, 0] == STAGES.index("shake"))[0]
        obs = np.array(env.samples)
        if obs.shape != ref.shape:
            raise ValueError((obs.shape, ref.shape))
        err = np.linalg.norm(obs[:, :3] - ref[:, :3], axis=1)
        hits = np.flatnonzero(a[:, -1])
        log.update(frames=len(obs), max_ee_mm=f"{err.max()*1000:.9g}",
                   xyz_exact_frames=int(np.sum(err == 0)), first_step=int(hits[0]+1) if hits.size else "",
                   phase=STAGES[int(a[hits[0], 0])] if hits.size else "none",
                   lift_end_step=lift_end, by_lift=int(a[:lift_end, -1].any()),
                   at_lift_end=int(a[lift_end-1, -1]), at_end=int(a[-1, -1]),
                   first_shake_step=shake+1, close_end_step=close+1,
                   z_at_close=f"{a[close, 3]:.8f}", peak_before_lift=f"{a[:close+1, 3].max():.8f}")
    elif mode == "vertical":
        prefix = len(env.trace)
        initial = env.bottle.get_pose()
        seen = any(r[-1] for r in env.trace)
        z10, after10, failure = "", "", 0
        if not seen:
            for j, up in enumerate((.010, .040)):
                env.stage = 3
                cmd = vertical(env.robot, env.arm, up)
                if cmd is None:
                    failure = j + 1
                    break
                with redirect_stdout(io.StringIO()):
                    env.take_action(cmd)
                if j == 0:
                    z10 = f"{env.bottle.get_pose().p[2]:.8f}"
                    after10 = int(env.eval_success)
                if env.eval_success:
                    break
        pts = np.array(env.trace[prefix:])
        xy = angle = fall = ""
        if len(pts):
            xy = 1000*np.linalg.norm(pts[:, 1:3]-initial.p[:2], axis=1).max()
            q = pts[:, 4:8]
            q0 = initial.q.astype(float)
            dot = np.abs(q @ q0) / (np.linalg.norm(q, axis=1)*np.linalg.norm(q0))
            angle = np.rad2deg(2*np.arccos(np.clip(dot, 0., 1.))).max()
            z = np.r_[initial.p[2], pts[:, 3]]
            fall = 1000*(np.maximum.accumulate(z) - z).max()
            xy, angle, fall = [f"{v:.6f}" for v in (xy, angle, fall)]
        log.update(prefix_pass=int(seen), ik_failed_at=failure, z_before=f"{initial.p[2]:.8f}",
                   z_after_10=z10, pass_after_10=after10, commands=env.take_action_cnt,
                   steps=len(pts), eval_success=int(env.eval_success) if not seen else "",
                   final_z=f"{env.bottle.get_pose().p[2]:.8f}", max_xy_mm=xy,
                   max_angle_deg=angle, max_drop_mm=fall)
    elif mode == "sparse":
        # Additional sensitivity test, re-time the stored 14D targets as
        # individual qpos actions up through the final recorded lift frame.
        stop = sum((n+14)//15+2 for n in (len(plan["q0"]), len(plan["q1"]), 300, len(plan["q2"])))
        if stop > env.step_lim:
            raise ValueError("Replay prefix exceeds task budget")
        env.stage = -1  # Re-timed commands, not the dense demonstration stages.
        for cmd in actions[:stop]:
            with redirect_stdout(io.StringIO()):
                env.take_action(cmd)
            if env.eval_success:
                break
        log.update(prefix_frames=stop, calls=env.take_action_cnt, steps=len(env.trace),
                   eval_success=int(env.eval_success), final_z=f"{env.bottle.get_pose().p[2]:.8f}")
    if dump:
        dest = dump / f"{mode}-{TASKS.index(task)}-{ep}.npz"
        np.savez(dest, trace=np.array(env.trace), endpose=np.array(env.samples))
    # Drop the self-reference before the next independent scene.
    env.scene = None
    return log


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("data", type=Path)
    parser.add_argument("mode", choices=["expert", "vertical", "sparse"])
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--episodes", type=int, default=50)
    parser.add_argument("--traces", type=Path)
    args = parser.parse_args()
    root = args.data.resolve()
    sources(root)
    if args.traces:
        args.traces.mkdir(parents=True, exist_ok=True)
    cases = [(task, ep, args.mode, args.traces) for ep in range(args.episodes) for task in TASKS]
    with mp.get_context("spawn").Pool(args.workers, initializer=configure, initargs=(root,)) as pool:
        for index, row in enumerate(pool.imap(trial, cases)):
            if index == 0:
                writer = csv.DictWriter(sys.stdout, fieldnames=list(row), lineterminator="\n")
                writer.writeheader()
            writer.writerow(row)
            sys.stdout.flush()


if __name__ == "__main__":
    main()
