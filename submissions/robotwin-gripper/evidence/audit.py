"""Replay two public Aloha AgileX clean_50 archives without rendering.

The archived plans drive real joints in the CPU PhysX simulation. The optional
paired trials both change the final command before the last descent. See
README.md for source checksums, isolation of trials and physical measurements.
"""

from __future__ import annotations

import argparse
import ast
import contextlib
import csv
import hashlib
import io
import json
import multiprocessing as mp
import os  # used by the upstream robot initializer
import pickletools
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from copy import deepcopy  # noqa: F401 - required by load_actors
from pathlib import Path
from types import SimpleNamespace as NS

import h5py
import numpy as np
import sapien
import transforms3d as t3d
import yaml
from mplib.sapien_utils import SapienPlanner, SapienPlanningWorld

SOURCE = Path(os.environ.get("ROBO_ROOT", "RoboTwin"))
ARM = Path(os.environ.get("ROBO_ARM", "embodiments/aloha-agilex")).resolve()
HASHES = {
    "blocks_ranking_rgb.py": "0e632df38d9024e7952c0df7a1f59e3d011b537724e6e6588455dee4d4e6074b",
    "blocks_ranking_size.py": "18ddb8ca5465f450ef03db292bcfc22e8e795fcb397f104fc24213a5fa063696",
    "utils/rand_create_actor.py": "6c409ff1d97528b9dc654d39cc34683f51af6e797c1c5d92c076c29c09f9bedb",
    "utils/transforms.py": "b8ec2a27275868dc476ca1e2c2c8264fdc2f8a907278ed531b53d13e82b338ca",
    "_base_task.py": "743a7d1edd7b8b5ad61a171c6cd86e593c975838e5a21060f7e6b901f4152660",
    "robot/robot.py": "abdbdcfe1e46c386c2001f9786f1ec366e324927062825a62346741b7a30e63a",
}


def extract(path, names):
    """Execute selected functions from a hash-pinned upstream revision."""
    data = (SOURCE / "envs" / path).read_bytes()
    if hashlib.sha256(data).hexdigest() != HASHES[path]:
        raise ValueError(f"Source mismatch: {path}")
    names = names.split()
    nodes = [
        n
        for n in ast.walk(ast.parse(data))
        if isinstance(n, ast.FunctionDef) and n.name in names
    ]
    if sorted(n.name for n in nodes) != sorted(names):
        raise ValueError(f"Not exactly one of each: {names}")
    scope = globals().copy()
    exec(compile(ast.Module(nodes, []), path, "exec"), scope)
    return {name: scope[name] for name in names}


rand_pose = extract("utils/rand_create_actor.py", "rand_pose")["rand_pose"]
cal_quat_dis = extract("utils/transforms.py", "cal_quat_dis")["cal_quat_dis"]
Robot = type(
    "Robot",
    (),
    extract(
        "robot/robot.py",
        """
    _init_robot_ init_joints move_to_homestate _entity_qf set_arm_joints
    get_normal_real_gripper_val set_gripper get_left_gripper_val get_right_gripper_val
    _trans_endpose get_left_arm_jointState get_right_arm_jointState is_left_gripper_open is_right_gripper_open
""",
    ),
)
Base = type(
    "Base",
    (),
    extract(
        "_base_task.py",
        """
    is_left_gripper_open is_right_gripper_open check_stable take_action take_dense_action together_move_to_pose
""",
    ),
)


def load_arm(scene):
    config = yaml.safe_load((ARM / "config.yml").read_bytes())
    src = ARM / config["urdf_path"]
    tree = ET.parse(src)
    for link in tree.findall("link"):
        for visual in link.findall("visual"):
            link.remove(visual)
        for mesh in link.findall("collision/geometry/mesh"):
            mesh.set("filename", str(src.parent / mesh.get("filename")))
    robot = Robot()
    with tempfile.TemporaryDirectory() as tmp:
        urdf = Path(tmp) / "physics.urdf"
        tree.write(urdf)
        config["urdf_path"] = str(urdf)
        robot._init_robot_(
            scene,
            left_robot_file=tmp,
            right_robot_file=tmp,
            left_embodiment_config=config,
            right_embodiment_config=config,
            dual_arm_embodied=True,
        )
    robot.init_joints()
    for link in robot.left_entity.get_links():
        link.set_mass(1)
    scene.step()
    robot.move_to_homestate()
    for val in np.pad(np.linspace(0, 1, 200), (0, 100), mode="edge"):
        robot.set_gripper(val, "left", 0.005)
        robot.set_gripper(val, "right", 0.005)
        scene.step()
    return robot, len(config["static_camera_list"])


def create_box(scene, pose, half_size, **kwargs):
    scene.halves.append(half_size[0])
    entity = sapien.Entity()
    entity.set_name(str(len(scene.halves)))
    entity.set_pose(pose)
    rigid = sapien.physx.PhysxRigidDynamicComponent()
    rigid.attach(
        sapien.physx.PhysxCollisionShapeBox(
            half_size=half_size, material=scene.scene.default_physical_material
        )
    )
    entity.add_component(rigid)
    entity.set_pose(pose)
    scene.scene.add_entity(entity)
    rigid.mass = 0.01  # Actor.__init__ -> set_mass in envs/utils/actor_utils.py.
    return entity


TASKS = {
    k: type(k, (Base,), extract(f"blocks_ranking_{k}.py", "load_actors check_success"))
    for k in ("rgb", "size")
}
STAGES = (
    "pregrasp",
    "approach",
    "close",
    "lift",
    "preplace",
    "place",
    "open",
    "retreat",
)
PACK = "aloha-agilex_clean_50/"


def plans(raw):
    # Only inspect opcodes and read little-endian f32 data. Never unpickle.
    ops = [op for op in pickletools.genops(raw) if op[0].name != "FRAME"]
    words = [v for op, v, _ in ops if "UNICODE" in op.name]
    if not {"f4", "<"} <= set(words) or words.index("position") >= words.index(
        "velocity"
    ):
        raise ValueError("Unexpected plan encoding")
    arms = {"left": [], "right": []}
    for k, (op, v, _) in enumerate(ops):
        if op.name == "SHORT_BINUNICODE" and v in (
            "left_joint_path",
            "right_joint_path",
        ):
            side = v.split("_")[0]
        if op.name != "BINBYTES":
            continue
        if ops[k - 1][0].name != "NEWFALSE":
            raise ValueError("Unexpected array order")
        j = next(
            j for j in range(k - 1, max(1, k - 32), -1) if ops[j][0].name == "TUPLE2"
        )
        shape = (ops[j - 2][1], ops[j - 1][1])
        a = np.frombuffer(v, dtype="<f4").reshape(shape)
        if shape[1] != 6 or not np.isfinite(a).all():
            raise ValueError("Invalid plan block")
        arms[side].append(a)
    out = {}
    for side, blocks in arms.items():
        if len(blocks) % 2 or any(
            a.shape != b.shape for a, b in zip(blocks[::2], blocks[1::2])
        ):
            raise ValueError("Invalid position/velocity pair")
        out[side] = [
            dict(position=p, velocity=v, status="Success")
            for p, v in zip(blocks[::2], blocks[1::2])
        ]
    return out


def load(task, ep):
    with zipfile.ZipFile(task + ".zip") as z:
        seed = int(z.read(PACK + "seed.txt").split()[ep])
        meta = json.loads(z.read(PACK + "scene_info.json"))[f"episode_{ep}"]["info"]
        arms = [meta[k] for k in ("{a}", "{b}", "{c}")]
        plan = plans(z.read(PACK + f"_traj_data/episode{ep}.pkl"))
        with h5py.File(io.BytesIO(z.read(PACK + f"data/episode{ep}.hdf5")), "r") as d:
            ref = np.hstack(
                [
                    d[k][:]
                    for k in [
                        "joint_action/vector",
                        "endpose/left_endpose",
                        "endpose/right_endpose",
                    ]
                ]
            )
    return seed, arms, plan, ref


def state(env):
    bot = env.robot
    g = bot.get_left_gripper_val() if env.arm == "left" else bot.get_right_gripper_val()
    # Both arms are in one articulation. Read physical position independently.
    vals = bot.left_entity.get_qpos()
    real = vals[
        bot.left_entity.get_active_joints().index(
            getattr(bot, env.arm + "_gripper")[0][0]
        )
    ]
    drive = bot.get_normal_real_gripper_val()[int(env.arm == "right")]
    # PhysX can emit speculative contacts with no force at positive separation.
    ids = []
    for c in env.world.get_contacts():
        names = sorted([b.entity.name for b in c.bodies])
        if not c.points or str(env.last + 1) not in names:
            continue
        names.remove(str(env.last + 1))
        if any(np.linalg.norm(pt.impulse) > 1e-6 for pt in c.points):
            ids.append(names[0])
    pose = env.blocks[env.last].get_pose()
    z = pose.p[2]
    extent = np.abs(t3d.quaternions.quat2mat(pose.q)[2]).sum() * env.halves[env.last]
    return (
        env.t,
        env.block,
        env.stage,
        int(env.check_success()),
        f"{g:.4f}",
        f"{drive:.5f}",
        f"{real:.6f}",
        f"{(z - 0.74 - extent) * 1e3:.4f}",
        int("T" in ids),
        "+".join(sorted(set(ids))),
        *[f"{x:.6f}" for block in env.blocks for x in block.get_pose().p],
    )


def init(task, seed, arms, plan, policy):
    env = TASKS[task]()
    env.scene = env.world = s = sapien.Scene([sapien.physx.PhysxCpuSystem()])
    s.set_timestep(1 / 250)
    s.default_physical_material = s.create_physical_material(0.5, 0.5, 0)
    s.add_ground(0, render=False)
    b = s.create_actor_builder()
    b.add_box_collision(
        pose=sapien.Pose([0, 0, -0.025]),
        half_size=[0.6, 0.35, 0.025],
        material=s.default_physical_material,
    )
    b.set_initial_pose(sapien.Pose([0, 0, 0.74]))
    b.build_static(name="T")
    env.robot, cameras = load_arm(s)
    if policy:
        for side in ("left", "right"):
            world = SapienPlanningWorld(s, [env.robot.left_entity])
            planner = SapienPlanner(world, getattr(env.robot, side + "_move_group"))
            setattr(env.robot, side + "_mplib_planner", planner)
    env.halves, env.table_z_bias = [], 0.0
    env.prohibited_area = []
    env.add_prohibit_area = lambda *a, **k: None
    # Match table height and two static camera draws on this clean setup.
    np.random.seed(seed)
    np.random.uniform(0, 0)
    for _ in range(cameras):
        np.random.randn(3)
        np.random.uniform(0, 0)
    env.load_actors()
    env.blocks = [env.block1, env.block2, env.block3]
    env.last = 2 if task == "rgb" else 0
    if ["left" if o.get_pose().p[0] < 0 else "right" for o in env.blocks] != arms:
        raise ValueError("arm mismatch")
    ok, _ = env.check_stable()
    if not ok:
        raise ValueError("unstable")
    env.save_freq = 15
    env.render_freq = 0
    env.eval_video_path = None
    env.take_action_cnt = 0
    env.step_lim = 1200
    env.eval_success = False
    env.plan_success = True
    env.need_plan = False
    env.left_cnt = env.right_cnt = 0
    env.left_joint_path = plan["left"]
    env.right_joint_path = plan["right"]
    env.t = 0
    env.first = None
    env.samples = []
    env._update_render = lambda: None

    def take_picture():
        bot = env.robot
        env.samples.append(
            bot.get_left_arm_jointState()
            + bot.get_right_arm_jointState()
            + bot._trans_endpose("left")
            + bot._trans_endpose("right")
        )

    def step():
        s.step()
        env.t += 1
        if env.first is None and env.check_success():
            env.first = state(env)

    env._take_picture = take_picture
    # Preserve all substeps and sample the predicate after each physics tick.
    env.scene = NS(step=step)
    return env


def advance(env, phase, cooperate):
    env.stage = phase
    if phase == "pregrasp" and cooperate:
        env.together_move_to_pose([0], [0])
        return
    side = env.arm
    cmd = dict(left_arm=None, left_gripper=None, right_arm=None, right_gripper=None)
    if phase in ("open", "close"):
        goal = int(phase == "open")
        cmd[side + "_gripper"] = dict(
            result=np.pad(np.linspace(1 - goal, goal, 200), (0, 100), mode="edge"),
            num_step=300,
            per_step=(2 * goal - 1) * 0.005,
        )
    else:
        n = getattr(env, side + "_cnt")
        cmd[side + "_arm"] = getattr(env, side + "_joint_path")[n]
        setattr(env, side + "_cnt", n + 1)
    env.take_dense_action(cmd)


def trial(arg):
    task, ep, mode = arg
    seed, arms, plan, ref = load(task, ep)
    env = init(task, seed, arms, plan, mode != "expert")
    last = None
    before = None
    entry = None
    for i in [0, 1, 2] if task == "rgb" else [2, 1, 0]:
        env.block = i + 1
        env.arm = arms[i]
        for stage in STAGES:
            advance(env, stage, last is not None and last != env.arm)
            if i == env.last and stage == "preplace":
                before = state(env)
                if mode != "expert":
                    break
        last = env.arm
    obs = np.array(env.samples)
    c = ref[: len(obs)]
    if obs.shape != c.shape or (mode == "expert" and obs.shape != ref.shape):
        raise ValueError((task, ep, obs.shape, c.shape, ref.shape))
    if not np.array_equal(obs[:, :14], c[:, :14]):
        raise ValueError("joint target mismatch")
    err = np.linalg.norm(
        obs[:, [14, 15, 16, 21, 22, 23]] - c[:, [14, 15, 16, 21, 22, 23]], axis=1
    )
    if mode != "expert":
        env.stage = "command"
        cmd = env.robot.get_left_arm_jointState() + env.robot.get_right_arm_jointState()
        cmd[6 if env.arm == "left" else 13] = 1.0
        if mode == "round":
            cmd = np.round(cmd, 4).tolist()
        # The last recorded HDF5 sample is the precise starting target.
        if not np.array_equal(
            c[-1, :14],
            env.robot.get_left_arm_jointState() + env.robot.get_right_arm_jointState(),
        ):
            raise ValueError("prefix did not end on its archived target")
        with contextlib.redirect_stdout(io.StringIO()):
            env.take_action(cmd)
        entry = state(env)
        env.stage = "settle"
        for _ in range(250):
            env.scene.step()
    finish = state(env)
    result = [
        task,
        ep,
        seed,
        mode,
        env.arm,
        len(obs),
        int((err == 0).sum()),
        f"{err.max() * 1000:.8f}",
        int(env.eval_success) if mode != "expert" else "",
    ]
    for values in [before, env.first, entry, finish]:
        values = values or [""] * 19
        if mode == "expert":
            values = values[:5] + values[6:]
        result.extend(values)
    env.scene = None
    env._take_picture = None
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("experiment", choices=["expert", "paired"])
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--episodes", type=int)
    args = ap.parse_args()
    if args.episodes is None:
        args.episodes = 50 if args.experiment == "expert" else 5
    if not 0 <= args.start < args.episodes <= 50:
        ap.error("expected 0 <= start < episodes <= 50")
    modes = ["expert"] if args.experiment == "expert" else ["round", "open"]
    fields = [
        "step",
        "block",
        "phase",
        "score",
        "grip_target",
        "drive",
        "grip_actual",
        "low_mm",
        "table",
        "contacts",
        *[a + str(i) for i in (1, 2, 3) for a in "xyz"],
    ]
    if args.experiment == "expert":
        fields.remove("drive")
    w = csv.writer(sys.stdout, lineterminator="\n")
    w.writerow(
        [
            "task",
            "ep",
            "seed",
            "mode",
            "arm",
            "frames",
            "exact",
            "ee_mm",
            "eval_success",
            *[k + "_" + f for k in ["pre", "first", "action", "end"] for f in fields],
        ]
    )
    items = [
        (t, i, m)
        for i in range(args.start, args.episodes)
        for t in ("rgb", "size")
        for m in modes
    ]
    with mp.get_context("spawn").Pool(args.workers) as pool:
        for row in pool.imap(trial, items):
            w.writerow(row)
            sys.stdout.flush()
