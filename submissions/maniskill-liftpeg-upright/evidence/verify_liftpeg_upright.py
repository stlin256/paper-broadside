#!/usr/bin/env python3
"""Independent reproduction of ManiSkill LiftPegUpright-v1 success predicate.

The script reads the pinned commit from a local ManiSkill git checkout, loads the
repository's rotation_conversions.py and lift_peg_upright.py sources from that
commit, and calls the real LiftPegUprightEnv.evaluate() method on tensor poses.
No SAPIEN install, GPU, or simulator run is needed for the predicate checks.

Usage:
    python verify_liftpeg_upright.py --repo path/to/ManiSkill
"""

from __future__ import annotations

import argparse
import hashlib
import math
import platform
import subprocess
import sys
import types
from pathlib import Path

COMMIT = "62ff3a5896b4d5b4cf0ac4c8d79afe600c9404a3"
LIFT_PATH = "mani_skill/envs/tasks/tabletop/lift_peg_upright.py"
ROT_PATH = "mani_skill/utils/geometry/rotation_conversions.py"
LIFT_SHA256 = "99b85c87e04acac1f1cc57d4438486588229e09ef50606ec30fc7feb443a7b0d"
ROT_SHA256 = "1a68afa09de99970954433ef651c5e97e44fd46febb0b2d16c561ad954c77eef"
TOL = 0.08  # radians, both the documented tolerance and the code's Euler tolerance
HALF_LEN = 0.12  # peg half length; centre height required by close_to_table
HALF_LEN_TOL = 0.005


def git(repo: Path, *args: str) -> bytes:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True
    )
    return proc.stdout


def git_text(repo: Path, spec: str) -> str:
    return git(repo, "show", spec).decode("utf-8")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def make_module(name: str, **attrs) -> types.ModuleType:
    mod = types.ModuleType(name)
    mod.__dict__.update(attrs)
    sys.modules[name] = mod
    return mod


def load_real_evaluate(repo: Path):
    """Load the pinned sources with import-only stubs for simulator modules."""
    try:
        git(repo, "cat-file", "-e", f"{COMMIT}^{{commit}}")
    except subprocess.CalledProcessError as exc:
        raise SystemExit(
            f"commit {COMMIT} is not present in {repo}; clone/fetch the full repository"
        ) from exc

    rot_src = git_text(repo, f"{COMMIT}:{ROT_PATH}")
    lift_src = git_text(repo, f"{COMMIT}:{LIFT_PATH}")
    rot_sha = sha256_text(rot_src)
    lift_sha = sha256_text(lift_src)
    if rot_sha != ROT_SHA256:
        raise SystemExit(f"{ROT_PATH} hash mismatch at {COMMIT}: {rot_sha}")
    if lift_sha != LIFT_SHA256:
        raise SystemExit(f"{LIFT_PATH} hash mismatch at {COMMIT}: {lift_sha}")

    import torch  # the real dependency used by rotation_conversions and evaluate

    rc = types.ModuleType("mani_skill.utils.geometry.rotation_conversions")
    exec(compile(rot_src, ROT_PATH, "exec"), rc.__dict__)

    class BaseEnv:
        pass

    class CameraConfig:
        pass

    class DummyPose:
        pass

    class Panda:
        pass

    class Fetch:
        pass

    class TableSceneBuilder:
        pass

    def register_env(*args, **kwargs):
        def deco(cls):
            return cls

        return deco

    def look_at(*args, **kwargs):
        return None

    def euler2quat(*args, **kwargs):
        raise RuntimeError("euler2quat is not needed for predicate checks")

    class _Actors:
        @staticmethod
        def build_twocolor_peg(*args, **kwargs):
            raise RuntimeError("actor building is not needed for predicate checks")

    make_module("sapien", Pose=DummyPose)
    make_module("transforms3d")
    make_module("transforms3d.euler", euler2quat=euler2quat)

    make_module("mani_skill")
    make_module("mani_skill.agents")
    make_module("mani_skill.agents.robots", Panda=Panda, Fetch=Fetch)
    make_module("mani_skill.envs")
    make_module("mani_skill.envs.sapien_env", BaseEnv=BaseEnv)
    make_module("mani_skill.sensors")
    make_module("mani_skill.sensors.camera", CameraConfig=CameraConfig)
    make_module("mani_skill.utils")
    make_module("mani_skill.utils.building", actors=_Actors)
    make_module("mani_skill.utils.geometry", rotation_conversions=rc)
    make_module("mani_skill.utils.registration", register_env=register_env)
    make_module("mani_skill.utils.sapien_utils", look_at=look_at)
    make_module("mani_skill.utils.scene_builder")
    make_module(
        "mani_skill.utils.scene_builder.table",
        TableSceneBuilder=TableSceneBuilder,
    )
    make_module("mani_skill.utils.structs")
    make_module("mani_skill.utils.structs.pose", Pose=DummyPose)
    make_module("mani_skill.utils.structs.types", Array=object)

    lift = types.ModuleType("mani_skill.envs.tasks.tabletop.lift_peg_upright")
    exec(compile(lift_src, LIFT_PATH, "exec"), lift.__dict__)
    env_cls = lift.LiftPegUprightEnv
    if "euler[:, 2]" not in lift_src:
        raise SystemExit("pinned source no longer contains the expected euler[:, 2] predicate")
    return rc, env_cls, rot_sha, lift_sha


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, default=Path("ManiSkill"))
    parser.add_argument("--n", type=int, default=500_000)
    parser.add_argument("--seed", type=int, default=20261230)
    args = parser.parse_args()

    rc, env_cls, rot_sha, lift_sha = load_real_evaluate(args.repo)
    import torch

    torch.manual_seed(args.seed)
    dtype = torch.float64
    pi = math.pi

    def R_axis(axis: str, angle):
        R = rc._axis_angle_rotation(axis, torch.as_tensor(angle, dtype=dtype))
        if R.dim() == 2:
            R = R.unsqueeze(0)
        return R

    class _Pose:
        def __init__(self, q, p):
            self.q = q
            self.p = p

    class _Peg:
        def __init__(self, q, p):
            self.pose = _Pose(q, p)

    class _Env(env_cls):
        def __init__(self, q, p):
            self.peg = _Peg(q, p)

    def q_from_R(R):
        if R.dim() == 2:
            R = R.unsqueeze(0)
        q = rc.matrix_to_quaternion(R)
        if q.dim() == 1:
            q = q.unsqueeze(0)
        return q

    def evaluate(q, z):
        p = torch.zeros((q.shape[0], 3), dtype=q.dtype)
        p[:, 2] = z
        return env_cls.evaluate(_Env(q, p))["success"]

    def euler_xyz(R):
        q = rc.matrix_to_quaternion(R)
        return rc.matrix_to_euler_angles(rc.quaternion_to_matrix(q), "XYZ")

    print("ManiSkill LiftPegUpright-v1 predicate reproduction")
    print(f"commit: {COMMIT}")
    print(f"{LIFT_PATH} sha256: {lift_sha}")
    print(f"{ROT_PATH} sha256: {rot_sha}")
    print(f"python: {platform.python_version()} | torch: {torch.__version__} | seed: {args.seed}")
    print(f"tolerance: {TOL} rad | centre height for success: {HALF_LEN} +/- {HALF_LEN_TOL} m")
    print()

    print("== Concrete poses (actual LiftPegUprightEnv.evaluate) ==")
    cases = [
        ("canonical upright R=Ry(pi/2), z=0.12", R_axis("Y", pi / 2), 0.12),
        ("upright with spin R=Ry(pi/2)Rx(0.7), z=0.12", R_axis("Y", pi / 2) @ R_axis("X", 0.7), 0.12),
        ("near upright R=Ry(pi/2-0.04), z=0.12", R_axis("Y", pi / 2 - 0.04), 0.12),
        ("flat yaw 90 R=Rz(pi/2), z=0.12", R_axis("Z", pi / 2), 0.12),
        ("initial flat R=Rx(pi/2), z=0.025", R_axis("X", pi / 2), 0.025),
    ]
    for name, R, z in cases:
        q = q_from_R(R)
        success = bool(evaluate(q, z)[0])
        e = euler_xyz(R)[0].tolist()
        longz = float((R @ torch.tensor([1.0, 0.0, 0.0], dtype=dtype))[0, 2])
        dense = abs(longz)
        true_up = abs(longz) > math.cos(TOL)
        close = abs(z - HALF_LEN) < HALF_LEN_TOL
        print(f"- {name}")
        print(
            "  euler_xyz=({:+.6f},{:+.6f},{:+.6f}) long_axis_z={:+.6f} "
            "dense_rot={:.6f} close_to_table={} true_upright={} evaluate.success={}".format(
                e[0], e[1], e[2], longz, dense, close, true_up, success
            )
        )
    print()

    N = args.n
    print(f"== Uniform random orientations (Haar, n={N}, centre z={HALF_LEN}) ==")
    q = rc.random_quaternions(N, dtype=dtype)
    R = rc.quaternion_to_matrix(q)
    success = evaluate(q, HALF_LEN)
    longz = (R @ torch.tensor([1.0, 0.0, 0.0], dtype=dtype))[:, 2]
    true_up = longz.abs() > math.cos(TOL)
    both = success & true_up
    fp = success & ~true_up
    fn = ~success & true_up
    e = euler_xyz(R)
    doc_y = (e[:, 1].abs() - pi / 2).abs() < TOL
    print(f"evaluate.success=True: {int(success.sum())}/{N} = {100 * float(success.float().mean()):.3f}%")
    print(f"true vertical (tilt <= 0.08 rad): {int(true_up.sum())}/{N} = {100 * float(true_up.float().mean()):.3f}%")
    print(f"both: {int(both.sum())} | success only (false positive): {int(fp.sum())} | vertical only (false negative): {int(fn.sum())}")
    print(f"precision = {int(both.sum())}/{int(success.sum())} = {float(both.sum()) / max(1, int(success.sum())):.4f}")
    print(f"recall    = {int(both.sum())}/{int(true_up.sum())} = {float(both.sum()) / max(1, int(true_up.sum())):.4f}")
    print(f"documented y-Euler test (|euler_y| ~ pi/2) passes: {int(doc_y.sum())}/{N} overall; "
          f"{int((doc_y & true_up).sum())}/{int(true_up.sum())} among true vertical")
    print()

    M = min(N, 200_000)
    phi = torch.rand(M, dtype=dtype) * (2 * pi)
    chi = torch.rand(M, dtype=dtype) * (2 * pi)
    neg_y = R_axis("Y", torch.full((M,), -pi / 2, dtype=dtype))
    pos_y = R_axis("Y", torch.full((M,), pi / 2, dtype=dtype))

    print(f"== Exact flat orientations Rz(phi)Rx(chi), z={HALF_LEN} (n={M}) ==")
    Rflat = R_axis("Z", phi) @ R_axis("X", chi)
    qflat = q_from_R(Rflat)
    sflat = evaluate(qflat, HALF_LEN)
    lzflat = (Rflat @ torch.tensor([1.0, 0.0, 0.0], dtype=dtype))[:, 2]
    print(f"long_axis_z absolute max: {float(lzflat.abs().max()):.3e}")
    print(f"evaluate.success=True: {int(sflat.sum())}/{M} = {100 * float(sflat.float().mean()):.3f}%")
    print()

    print(f"== Exact upright orientations Rz(phi)Ry(+/-pi/2)Rx(chi), z={HALF_LEN} (n={2 * M}) ==")
    Rup = torch.cat(
        [R_axis("Z", phi) @ pos_y @ R_axis("X", chi),
         R_axis("Z", phi) @ neg_y @ R_axis("X", chi)],
        dim=0,
    )
    qup = q_from_R(Rup)
    sup = evaluate(qup, HALF_LEN)
    lzup = (Rup @ torch.tensor([1.0, 0.0, 0.0], dtype=dtype))[:, 2]
    print(f"long_axis_z absolute range: {float(lzup.abs().min()):.6f} .. {float(lzup.abs().max()):.6f}")
    print(f"evaluate.success=True: {int(sup.sum())}/{2 * M} = {100 * float(sup.float().mean()):.3f}%")
    print()

    print("== Tilt sweep R=Ry(pi/2 - tilt), z=0.12 (pure pitch, no spin) ==")
    for tilt in (0.0, 0.01, 0.04, 0.08, 0.10, 0.20):
        R = R_axis("Y", pi / 2 - tilt)
        q = q_from_R(R)
        s = bool(evaluate(q, 0.12)[0])
        lz = float((R @ torch.tensor([1.0, 0.0, 0.0], dtype=dtype))[0, 2])
        print(f"tilt={tilt:.2f} rad  long_axis_z={lz:+.6f}  true_upright={abs(lz) > math.cos(TOL)}  evaluate.success={s}")
    print()

    print("== Robust axis predicate (|long_axis_z| > cos(0.08)) for comparison ==")
    print(f"uniform Haar pass: {int(true_up.sum())}/{N} = {100 * float(true_up.float().mean()):.3f}%")
    print(f"exact flat pass: 0/{M}; exact upright pass: {2 * M}/{2 * M}")
    print("done")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
