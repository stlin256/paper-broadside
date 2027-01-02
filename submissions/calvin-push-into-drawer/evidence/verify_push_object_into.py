#!/usr/bin/env python3
"""
Reproduce the type-mismatch bug in CALVIN's Tasks.push_object_into
(mees/calvin_env, calvin_env/envs/tasks.py L201-226).

Usage:
  1. Pure-logic check (no PyBullet / calvin_env clone required):
       python3 verify_push_object_into.py --synthetic
  2. Real PyBullet physics check against an unmodified clone of mees/calvin_env:
       python3 verify_push_object_into.py --calvin-env /path/to/calvin_env

Requires for --calvin-env mode: pybullet, numpy, scipy, omegaconf.
"""

from __future__ import annotations

import argparse
import pathlib
import sys


def fixed_push_object_into(
    obj_name, src_body, src_link, dest_body, dest_link, start_info=None, end_info=None
):
    """Minimal fix: compare robot_uid (int) against contact body IDs c[0] rather than (body_id, link_id) tuples."""
    if isinstance(obj_name, (list, tuple)):
        return any(
            fixed_push_object_into(
                ob, src_body, src_link, dest_body, dest_link, start_info, end_info
            )
            for ob in obj_name
        )
    robot_uid = start_info["robot_info"]["uid"]
    src_uid = start_info["scene_info"]["fixed_objects"][src_body]["uid"]
    src_link_id = start_info["scene_info"]["fixed_objects"][src_body]["links"][src_link]
    dest_uid = end_info["scene_info"]["fixed_objects"][dest_body]["uid"]
    dest_link_id = end_info["scene_info"]["fixed_objects"][dest_body]["links"][dest_link]

    start_contacts = set(
        (c[2], c[4]) for c in start_info["scene_info"]["movable_objects"][obj_name]["contacts"]
    )
    end_contacts = set(
        (c[2], c[4]) for c in end_info["scene_info"]["movable_objects"][obj_name]["contacts"]
    )
    contact_bodies = {body_id for body_id, _link_id in (start_contacts | end_contacts)}
    return (
        robot_uid not in contact_bodies
        and len(start_contacts) == 1
        and (src_uid, src_link_id) in start_contacts
        and (dest_uid, dest_link_id) in end_contacts
    )


def official_push_object_into_mirror(
    obj_name, src_body, src_link, dest_body, dest_link, start_info=None, end_info=None
):
    """Exact mirror of calvin_env/envs/tasks.py L201-226 for --synthetic mode."""
    if isinstance(obj_name, (list, tuple)):
        return any(
            official_push_object_into_mirror(
                ob, src_body, src_link, dest_body, dest_link, start_info, end_info
            )
            for ob in obj_name
        )
    robot_uid = start_info["robot_info"]["uid"]
    src_uid = start_info["scene_info"]["fixed_objects"][src_body]["uid"]
    src_link_id = start_info["scene_info"]["fixed_objects"][src_body]["links"][src_link]
    dest_uid = end_info["scene_info"]["fixed_objects"][dest_body]["uid"]
    dest_link_id = end_info["scene_info"]["fixed_objects"][dest_body]["links"][dest_link]

    start_contacts = set(
        (c[2], c[4]) for c in start_info["scene_info"]["movable_objects"][obj_name]["contacts"]
    )
    end_contacts = set(
        (c[2], c[4]) for c in end_info["scene_info"]["movable_objects"][obj_name]["contacts"]
    )
    return (
        robot_uid not in start_contacts | end_contacts
        and len(start_contacts) == 1
        and (src_uid, src_link_id) in start_contacts
        and (dest_uid, dest_link_id) in end_contacts
    )


def run_synthetic() -> None:
    robot_uid, table_uid, block_uid = 0, 1, 2
    links = {"base_link": -1, "drawer_link": 3}

    def cp(body_b: int, link_b: int):
        # PyBullet getContactPoints tuple schema:
        # (contactFlag, bodyUniqueIdA, bodyUniqueIdB, linkIndexA, linkIndexB, ...)
        return (0, block_uid, body_b, -1, link_b)

    def info(block_contacts):
        return {
            "robot_info": {"uid": robot_uid, "contacts": []},
            "scene_info": {
                "fixed_objects": {"table": {"uid": table_uid, "links": links}},
                "movable_objects": {"block_red": {"uid": block_uid, "contacts": block_contacts}},
            },
        }

    start_clean = info([cp(table_uid, -1)])
    start_touched = info([cp(table_uid, -1), cp(robot_uid, 10), cp(robot_uid, 12)])
    end_clean = info([cp(table_uid, 3)])
    end_robot_contact = info([cp(table_uid, 3), cp(robot_uid, 10), cp(robot_uid, 12)])

    cases = [
        ("A. Clean release inside drawer", start_clean, end_clean),
        ("B. Robot still touching/grasping block in drawer", start_clean, end_robot_contact),
        ("C. Robot touching block on table at start", start_touched, end_clean),
    ]
    print("=== Synthetic PyBullet-schema check ===")
    for name, s, e in cases:
        sc = set((c[2], c[4]) for c in s["scene_info"]["movable_objects"]["block_red"]["contacts"])
        ec = set((c[2], c[4]) for c in e["scene_info"]["movable_objects"]["block_red"]["contacts"])
        off = official_push_object_into_mirror(
            "block_red", "table", "base_link", "table", "drawer_link", s, e
        )
        fix = fixed_push_object_into(
            "block_red", "table", "base_link", "table", "drawer_link", s, e
        )
        print(f"{name}")
        print(f"  start_contacts={sc} | end_contacts={ec}")
        print(f"  buggy expr (robot_uid not in sc|ec) = {robot_uid not in (sc | ec)}")
        print(f"  official={off} | fixed={fix}")


def run_pybullet(calvin_env_dir: pathlib.Path) -> None:
    import numpy as np
    import pybullet as p

    sys.path.insert(0, str(calvin_env_dir))
    from calvin_env.envs.tasks import Tasks

    cid = p.connect(p.DIRECT)
    p.setGravity(0, 0, -9.8, physicsClientId=cid)
    p.setTimeStep(1.0 / 240.0, physicsClientId=cid)
    p.setAdditionalSearchPath(str(calvin_env_dir / "data"), physicsClientId=cid)

    robot_uid = p.loadURDF(
        str(calvin_env_dir / "data/franka_panda/panda_longer_finger.urdf"),
        basePosition=[-0.34, -0.46, 0.24],
        baseOrientation=p.getQuaternionFromEuler([0, 0, 0]),
        useFixedBase=True,
        physicsClientId=cid,
    )
    table_uid = p.loadURDF(
        str(calvin_env_dir / "data/calvin_table_D/urdf/calvin_table_D.urdf"),
        basePosition=[0, 0, 0],
        baseOrientation=p.getQuaternionFromEuler([0, 0, 0]),
        globalScaling=0.8,
        physicsClientId=cid,
    )
    block_uid = p.loadURDF(
        str(calvin_env_dir / "data/blocks/block_red_middle.urdf"),
        basePosition=[0.18, -0.10, 0.48],
        baseOrientation=p.getQuaternionFromEuler([0, 0, 0]),
        globalScaling=0.8,
        physicsClientId=cid,
    )

    links = {"base_link": -1}
    joints = {}
    for i in range(p.getNumJoints(table_uid, physicsClientId=cid)):
        ji = p.getJointInfo(table_uid, i, physicsClientId=cid)
        joints[ji[1].decode()] = i
        links[ji[12].decode()] = i

    # Open drawer to standard initial_condition["drawer"] == "open" (0.22 m)
    p.resetJointState(table_uid, joints["base__drawer"], 0.22, physicsClientId=cid)

    init_joints = [
        -1.21779206, 1.03987646, 2.11978261, -2.34205014, -0.87015947, 1.64119353, 0.55344866
    ]

    def reset_robot_neutral():
        for idx, val in enumerate(init_joints):
            p.resetJointState(robot_uid, idx, val, physicsClientId=cid)
            p.setJointMotorControl2(
                robot_uid, idx, p.POSITION_CONTROL, targetPosition=val, force=200, physicsClientId=cid
            )
        for fj in (9, 11):
            p.resetJointState(robot_uid, fj, 0.04, physicsClientId=cid)
            p.setJointMotorControl2(
                robot_uid, fj, p.POSITION_CONTROL, targetPosition=0.04, force=50, physicsClientId=cid
            )

    def move_tcp_and_grip(target_pos, finger_target=0.005, steps=60):
        ik = p.calculateInverseKinematics(
            robot_uid,
            15,
            target_pos,
            p.getQuaternionFromEuler([np.pi, 0, 0]),
            maxNumIterations=200,
            residualThreshold=1e-5,
            physicsClientId=cid,
        )
        for idx in range(7):
            p.resetJointState(robot_uid, idx, ik[idx], physicsClientId=cid)
            p.setJointMotorControl2(
                robot_uid, idx, p.POSITION_CONTROL, targetPosition=ik[idx], force=200, physicsClientId=cid
            )
        for fj in (9, 11):
            p.resetJointState(robot_uid, fj, 0.04, physicsClientId=cid)
            p.setJointMotorControl2(
                robot_uid, fj, p.POSITION_CONTROL, targetPosition=finger_target, force=100, physicsClientId=cid
            )
        for _ in range(steps):
            p.stepSimulation(physicsClientId=cid)

    def make_info():
        return {
            "robot_info": {
                "uid": robot_uid,
                "contacts": p.getContactPoints(bodyA=robot_uid, physicsClientId=cid),
            },
            "scene_info": {
                "fixed_objects": {"table": {"uid": table_uid, "links": links}},
                "movable_objects": {
                    "block_red": {
                        "uid": block_uid,
                        "contacts": p.getContactPoints(bodyA=block_uid, physicsClientId=cid),
                    }
                },
            },
        }

    reset_robot_neutral()
    for _ in range(120):
        p.stepSimulation(physicsClientId=cid)

    start_info = make_info()
    sc_start = set((c[2], c[4]) for c in start_info["scene_info"]["movable_objects"]["block_red"]["contacts"])
    drawer_aabb = p.getAABB(table_uid, links["drawer_link"], physicsClientId=cid)
    cx = 0.5 * (drawer_aabb[0][0] + drawer_aabb[1][0])
    cy = 0.5 * (drawer_aabb[0][1] + drawer_aabb[1][1])

    print("=== Real PyBullet CALVIN Scene D check ===")
    print(f"robot_uid={robot_uid} (type={type(robot_uid).__name__}), table_uid={table_uid}, block_uid={block_uid}")
    print(f"drawer_link id={links['drawer_link']}, AABB={np.round(drawer_aabb[0], 4)} -> {np.round(drawer_aabb[1], 4)}")
    print(f"START: block_pos={np.round(p.getBasePositionAndOrientation(block_uid, physicsClientId=cid)[0], 4)}, contacts={sc_start}")

    # A: Clean release inside drawer
    p.resetBasePositionAndOrientation(block_uid, [cx, cy, drawer_aabb[0][2] + 0.06], [0, 0, 0, 1], physicsClientId=cid)
    reset_robot_neutral()
    for _ in range(120):
        p.stepSimulation(physicsClientId=cid)
    end_a = make_info()
    ec_a = set((c[2], c[4]) for c in end_a["scene_info"]["movable_objects"]["block_red"]["contacts"])

    # B: Robot actively grasping block in contact with drawer bottom
    bpos = list(p.getBasePositionAndOrientation(block_uid, physicsClientId=cid)[0])
    move_tcp_and_grip(bpos, finger_target=0.005, steps=60)
    end_b = make_info()
    ec_b = set((c[2], c[4]) for c in end_b["scene_info"]["movable_objects"]["block_red"]["contacts"])
    bpos_b = np.round(p.getBasePositionAndOrientation(block_uid, physicsClientId=cid)[0], 4)

    # C: Robot holding block outside the drawer, pressing against exterior front handle/wall
    p.resetBasePositionAndOrientation(block_uid, [cx, drawer_aabb[0][1] - 0.01, 0.36], [0, 0, 0, 1], physicsClientId=cid)
    move_tcp_and_grip([cx, drawer_aabb[0][1] - 0.01, 0.36], finger_target=0.005, steps=30)
    end_c = make_info()
    ec_c = set((c[2], c[4]) for c in end_c["scene_info"]["movable_objects"]["block_red"]["contacts"])
    bpos_c = np.round(p.getBasePositionAndOrientation(block_uid, physicsClientId=cid)[0], 4)

    # D: Start-frame control (robot touching block on table at start, clean at end)
    p.resetBasePositionAndOrientation(block_uid, [0.18, -0.10, 0.46], [0, 0, 0, 1], physicsClientId=cid)
    move_tcp_and_grip([0.18, -0.10, 0.46], finger_target=0.005, steps=40)
    start_d = make_info()
    sc_d = set((c[2], c[4]) for c in start_d["scene_info"]["movable_objects"]["block_red"]["contacts"])

    scenarios = [
        ("A. Clean release inside drawer", start_info, end_a, sc_start, ec_a, None),
        ("B. Robot grasping block on drawer floor", start_info, end_b, sc_start, ec_b, bpos_b),
        ("C. Robot holding block against exterior front of drawer", start_info, end_c, sc_start, ec_c, bpos_c),
        ("D. Start-frame control (robot touching block at start)", start_d, end_a, sc_d, ec_a, None),
    ]
    for label, s_inf, e_inf, sc, ec, pos in scenarios:
        off = Tasks.push_object_into(
            "block_red", "table", "base_link", "table", "drawer_link", s_inf, e_inf
        )
        fix = fixed_push_object_into(
            "block_red", "table", "base_link", "table", "drawer_link", s_inf, e_inf
        )
        robot_in_end = robot_uid in {b for b, _ in ec}
        robot_in_start = robot_uid in {b for b, _ in sc}
        buggy_expr = robot_uid not in (sc | ec)
        print(f"\n[{label}]")
        if pos is not None:
            print(f"  block_pos={pos}")
        print(f"  start_contacts={sc} | end_contacts={ec}")
        print(f"  robot_in_start={robot_in_start}, robot_in_end={robot_in_end}, buggy(robot_uid not in sc|ec)={buggy_expr}")
        print(f"  official Tasks.push_object_into = {off} | fixed = {fix}")

    p.disconnect(cid)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--synthetic", action="store_true", help="Run zero-dependency synthetic schema check")
    parser.add_argument("--calvin-env", type=pathlib.Path, help="Path to unmodified mees/calvin_env checkout")
    args = parser.parse_args()
    if args.synthetic or args.calvin_env is None:
        run_synthetic()
    if args.calvin_env is not None:
        run_pybullet(args.calvin_env)


if __name__ == "__main__":
    main()
