#!/usr/bin/env python3
"""Check TwoArmPegInHole success at zero insertion depth.

Original verification code, license MITNC-1.0. Output data: CC BY 4.0.

The script does not import robosuite or MuJoCo. It reads the fixed commit's
source through git, extracts only TwoArmPegInHole._check_success and
._compute_orientation into memory, and runs them against a hand-built stub
simulator state (body_xpos / body_xmat for two bodies). No third-party source
is embedded in this file.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from types import SimpleNamespace

import numpy as np

COMMIT = "5ce6643f3092639d08f7b0f90ed1c6a84f50552c"
REL = "robosuite/environments/manipulation/two_arm_peg_in_hole.py"
DEFAULT_PEG_LENGTH = 0.13  # constructor default; MuJoCo cylinder half-length
PLATE_HALF_THICKNESS = 0.01  # plate-with-hole.xml geoms use size z = 0.01
TRUE_HOLE_LOCAL_X = 0.11  # gap in plate-with-hole.xml spans local x 0.06..0.16


def git(repo: str, *args: str) -> bytes:
    proc = subprocess.run(
        ["git", "-C", repo, *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=True,
    )
    return proc.stdout


def load_methods(repo: str):
    head = git(repo, "rev-parse", "HEAD").decode().strip()
    if head != COMMIT:
        raise SystemExit(f"HEAD is {head}, expected fixed commit {COMMIT}")

    blob = git(repo, "show", f"{COMMIT}:{REL}")
    text = blob.decode("utf-8")
    digest = hashlib.sha256(blob).hexdigest()

    tree = ast.parse(text)
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "TwoArmPegInHole")
    methods = {n.name: n for n in cls.body if isinstance(n, ast.FunctionDef)}

    ns = {"np": np}
    out = {}
    for name in ("_check_success", "_compute_orientation"):
        node = methods[name]
        mod = ast.Module(body=[node], type_ignores=[])
        ast.fix_missing_locations(mod)
        exec(compile(mod, f"<git {COMMIT}:{REL}>", "exec"), ns)
        out[name] = node
    fake_cls = type(
        "FakeTwoArmPegInHole",
        (),
        {
            "_check_success": ns["_check_success"],
            "_compute_orientation": ns["_compute_orientation"],
        },
    )
    return text, digest, fake_cls, out


def make_state(peg_above_midplane: float, peg_length_for_note: float = DEFAULT_PEG_LENGTH):
    """Return a stub env with a vertical peg axis along world -z.

    The hole board is held with its root body at world (0, 0, 0.8) and rotated
    90 degrees about z (the task's _load_model sets quat 0 0 0.707 0.707).
    The peg's root body is the centre of a cylinder of half-length peg_length
    along its local +z axis (CylinderObject size[1] is half-length). The peg is
    aligned with the *true* hole centre: hole root + R_hole @ [0.11, 0, 0].
    """
    rz = np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
    rx = np.array([[1.0, 0.0, 0.0], [0.0, -1.0, 0.0], [0.0, 0.0, -1.0]])
    hole_pos = np.array([0.0, 0.0, 0.8])
    true_center = hole_pos + rz @ np.array([TRUE_HOLE_LOCAL_X, 0.0, 0.0])
    peg_pos = true_center + np.array([0.0, 0.0, peg_above_midplane])

    env = object.__new__(make_state.fake_cls)
    env.peg_body_id = 0
    env.hole_body_id = 1
    env.peg_length = peg_length_for_note  # only interpreted in the report; not read by the real function
    data = SimpleNamespace(
        body_xpos=np.stack([peg_pos, hole_pos]),
        body_xmat=np.stack([rx.reshape(9), rz.reshape(9)]),
    )
    env.sim = SimpleNamespace(data=data)
    return env, peg_pos, hole_pos, true_center


def run_case(h: float, peg_length: float = DEFAULT_PEG_LENGTH):
    env, peg_pos, hole_pos, true_center = make_state(h, peg_length)
    t, d, cos = env._compute_orientation()
    ok = bool(env._check_success())
    tip_above_midplane = h - peg_length
    tip_rel_top = tip_above_midplane - PLATE_HALF_THICKNESS
    return {
        "h": h,
        "peg_length": peg_length,
        "t": float(t),
        "d": float(d),
        "cos": float(cos),
        "ok": ok,
        "tip_above_midplane": tip_above_midplane,
        "tip_rel_top": tip_rel_top,
        "tip_z": float(peg_pos[2] - peg_length),
        "top_z": float(hole_pos[2] + PLATE_HALF_THICKNESS),
    }


def max_success_h():
    """Bisection on the real _check_success with the peg aligned to the true hole centre."""
    lo, hi = 0.13, 0.16
    if not run_case(lo)["ok"] or run_case(hi)["ok"]:
        raise AssertionError("unexpected monotonicity around the upper bound")
    for _ in range(80):
        mid = (lo + hi) / 2.0
        if run_case(mid)["ok"]:
            lo = mid
        else:
            hi = mid
    return lo, hi


def _q2m_wxyz(q):
    q = np.asarray(q, dtype=float)
    w, x, y, z = q / np.linalg.norm(q)
    return np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ]
    )


def _rot_axis(axis, angle):
    a = np.asarray(axis, dtype=float)
    a = a / np.linalg.norm(a)
    k = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + np.sin(angle) * k + (1 - np.cos(angle)) * (k @ k)


def _body_path(xml_root, target):
    def rec(elem, path):
        for child in elem:
            if child.tag == "body":
                p = path + [child]
                if child.get("name") == target:
                    return p
                found = rec(child, p)
                if found:
                    return found
        return None

    return rec(xml_root.find("worldbody"), [])


def panda_eef_z_at_init(repo):
    """Static FK of the real Panda chain at the default init_qpos, read from git.

    The gripper eef body (panda_gripper.xml) adds only +z * 0.097 with an
    identity quaternion to right_hand, so right_hand's local frame has the same
    orientation as the eef frame used by the peg's _load_model attachment.
    """
    xml_text = git(repo, "show", f"{COMMIT}:robosuite/models/assets/robots/panda/robot.xml").decode("utf-8")
    py_text = git(repo, "show", f"{COMMIT}:robosuite/models/robots/manipulators/panda_robot.py").decode("utf-8")
    path = _body_path(ET.fromstring(xml_text), "right_hand")
    if not path:
        raise AssertionError("right_hand not found")

    q = None
    tree = ast.parse(py_text)
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "init_qpos":
            ret = next(n for n in ast.walk(node) if isinstance(n, ast.Return))
            expr = ast.get_source_segment(py_text, ret.value)
            q = np.asarray(eval(expr, {"np": np}), dtype=float)
    if q is None or len(q) != 7:
        raise AssertionError("init_qpos not parsed")

    t = np.eye(4)
    for body in path:
        pos = np.fromstring(body.get("pos", "0 0 0"), sep=" ")
        quat = np.fromstring(body.get("quat", "1 0 0 0"), sep=" ")
        m = np.eye(4)
        m[:3, :3] = _q2m_wxyz(quat)
        m[:3, 3] = pos
        t = t @ m
        joint = body.find("joint")
        if joint is not None and joint.get("type", "hinge") == "hinge":
            name = joint.get("name", "joint1")
            idx = int("".join(ch for ch in name if ch.isdigit())) - 1
            axis = np.fromstring(joint.get("axis", "0 0 1"), sep=" ")
            mj = np.eye(4)
            mj[:3, :3] = _rot_axis(axis, float(q[idx]))
            t = t @ mj
    return t[:3, :3][:, 2], q


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--repo",
        default=os.environ.get("ROBOSUITE_REPO", "robosuite"),
        help="path to a robosuite git clone containing the fixed commit",
    )
    args = ap.parse_args()

    text, digest, fake_cls, nodes = load_methods(args.repo)
    make_state.fake_cls = fake_cls

    print("robosuite: fixed commit", COMMIT)
    print("access date recorded by investigation: 2026-12-31")
    print("source path:", REL)
    print("git blob sha256:", digest)
    for name in ("_check_success", "_compute_orientation"):
        n = nodes[name]
        print(f"extracted TwoArmPegInHole.{name}: lines {n.lineno}-{n.end_lineno}")
    print("stub: body 0 = peg (local +z = world -z), body 1 = hole board (Rz 90 deg), hole root at z=0.8")
    print("default peg_length (mujoco cylinder half-length) =", DEFAULT_PEG_LENGTH)
    print("plate half-thickness =", PLATE_HALF_THICKNESS, "; true hole centre = hole root + Rz @ [0.11,0,0]")
    print()

    header = (
        f"{'case':<26}{'h(m)':>9}{'t':>11}{'d':>8}{'cos':>9}"
        f"{'tip-top(m)':>12}{'success':>9}"
    )
    print(header)
    print("-" * len(header))

    cases = [
        ("inserted h=0.050", 0.050),
        ("inserted h=0.100", 0.100),
        ("barely-in h=0.1399", 0.1399),
        ("zero-insert h=0.140", 0.140),
        ("above-plate h=0.145", 0.145),
        ("far-above h=0.200", 0.200),
    ]
    rows = []
    for label, h in cases:
        r = run_case(h)
        rows.append(r)
        print(
            f"{label:<26}{r['h']:>9.4f}{r['t']:>11.6f}{r['d']:>8.4f}{r['cos']:>9.6f}"
            f"{r['tip_rel_top']:>12.5f}{str(r['ok']):>9}"
        )
    print()
    print("tip-top(m): peg tip z minus plate top-face z (+ means tip is above the top face, i.e. no insertion).")
    print()

    lo, hi = max_success_h()
    rmax = run_case(lo)
    print("bisection on the real _check_success (peg aligned with true hole centre):")
    print(f"  largest admitted h = {lo:.15f} m (first rejected h = {hi:.15f} m)")
    print(f"  at that h: t={rmax['t']:.12f}, d={rmax['d']:.6f}, cos={rmax['cos']:.6f}, success={rmax['ok']}")
    print(f"  peg tip z - mid-plane z = {rmax['tip_above_midplane']:.12f} m")
    print(f"  peg tip z - plate top face z = {rmax['tip_rel_top']:.12f} m")
    print(f"  insertion past the top face = {max(0.0, -rmax['tip_rel_top']):.12f} m")
    print()

    short = run_case(0.1399, peg_length=0.05)
    short_tip = 0.1399 - 0.05
    short_rel_top = short_tip - PLATE_HALF_THICKNESS
    print("same real function, stub env only annotated with peg_length=0.05 (a 10 cm peg):")
    print(
        f"  h=0.1399: success={short['ok']}, t={short['t']:.6f}, d={short['d']:.4f}, cos={short['cos']:.6f}"
    )
    print(f"  its tip is {short_rel_top:.4f} m above the plate top face, yet success={short['ok']}")
    print()

    # Static check: the real _check_success never reads peg_length.
    attrs = sorted(
        {n.attr for n in ast.walk(nodes["_check_success"]) if isinstance(n, ast.Attribute)}
    )
    names = sorted(
        {n.id for n in ast.walk(nodes["_check_success"]) if isinstance(n, ast.Name)}
    )
    print("attributes read by the real _check_success:", attrs)
    print("names referenced by the real _check_success:", names)
    print("'peg_length' anywhere in _check_success AST:", "peg_length" in attrs or "peg_length" in names)
    print()

    z_dir, q_init = panda_eef_z_at_init(args.repo)
    print("sign check via static FK of Panda right_hand at default init_qpos (real robot.xml + panda_robot.py):")
    print("  init_qpos =", np.round(q_init, 6).tolist())
    print("  right_hand (same orientation as eef: gripper eef adds +z 0.097, identity quat) local +z in world =", np.round(z_dir, 6).tolist())
    print("  => a vertical peg aligned with the hole has v = peg local +z pointing down (toward its tip); t = h")
    print()

    # Assertions for the claim and its normal controls.
    assert rows[0]["ok"] is True, "inserted control must succeed"
    assert rows[1]["ok"] is True, "inserted control must succeed"
    assert rows[2]["ok"] is True, "0.1 mm insertion counterexample must succeed"
    assert abs(rows[2]["tip_rel_top"] + 0.0001) < 1e-9
    assert rows[3]["ok"] is True, "zero-insertion (tip on the top face) must succeed"
    assert abs(rows[3]["tip_rel_top"]) < 1e-12, "zero-insertion tip should sit on the top face numerically"
    assert rows[4]["ok"] is False, "peg 5 mm above the top face must fail"
    assert rows[5]["ok"] is False, "far-above control must fail"
    assert abs(rmax["tip_rel_top"]) < 1e-6, "max admitted tip should sit on the top face"
    assert short["ok"] is True and short_rel_top > 0.079
    assert "peg_length" not in attrs and "peg_length" not in names
    assert z_dir[2] < -0.95, "Panda eef +z should point downward at the default init_qpos"
    print("ALL ASSERTIONS PASSED")


if __name__ == "__main__":
    main()
