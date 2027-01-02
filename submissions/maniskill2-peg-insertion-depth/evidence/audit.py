"""Measure insertion depth on the official PegInsertionSide-v0 demonstration log.

Read only the pinned numerical state channels and success flags. The independent
geometry is vectorized. The public success methods are also run on every end
pose, with rigid transforms supplied by a small NumPy adapter in place of SAPIEN.
No policies, assets, demonstrations or third-party source are packaged here.
"""

import argparse
import ast
from collections import Counter
import hashlib
import json
from pathlib import Path
import platform
from types import SimpleNamespace as NS

import h5py
import numpy as np
import scipy
from scipy.spatial.transform import Rotation

FILES = {
    "trajectory.json": "052dde4791d78c6277fb83ada28797576b92175c583ada1b64bedc10bd9fada9",
    "trajectory.h5": "596a5ab7032364c26af54cd8f71ed5add9bbdee512ecd8a2e81330a7afe74a9d",
    "peg-demo.py": "5d13c9441488ddfa572dd331531c63cca5fc4de171c441e29edecdf501ac8ac3",
    "peg-paper.py": "0b370a2254ef5a69b2130dd01850887cb700f340c3df09d5deef67ec1a55cfd7",
    "peg-v053.py": "a0818c66a6061f7b549bfcfd8c0df9c170d68910401b1704ca9fa7b6467c5d16",
}
SOURCE = {
    "dataset": "a1988e0918a9a1f2a9cb46ad7984efc3d422ac63",
    "demo_code": "475c3725c7f3fc4f2266b5de583313bba0a37fdf",
    "conference_code": "38d9fdcb71d6803beafb64c8f656ecc2fb8c8c11",
    "v0.5.3": "493be36121a9dd06071a57172274babe617b789f",
}


class Pose:
    def __init__(self, p, r=None):
        self.p = np.asarray(p, dtype=float)
        self.r = np.eye(3) if r is None else r

    def __mul__(self, other):
        return Pose(self.p + self.r @ other.p, self.r @ other.r)

    transform = __mul__

    def inv(self):
        return Pose(-self.r.T @ self.p, self.r.T)


def evaluator(raw):
    (cls,) = [
        n
        for n in ast.parse(raw).body
        if isinstance(n, ast.ClassDef) and n.name == "PegInsertionSideEnv"
    ]
    methods = [
        n
        for n in cls.body
        if isinstance(n, ast.FunctionDef)
        and n.name in ("box_hole_pose", "has_peg_inserted", "evaluate")
    ]
    assert len(methods) == 3
    mod = ast.Module(body=methods, type_ignores=[])
    scope = {}
    exec(compile(mod, "<selected pose and success methods>", "exec"), scope)
    return type("PoseCheck", (), {n.name: scope[n.name] for n in methods}), ast.dump(mod)


def run_native(cls, peg, box, L, r, offset):
    t = cls()
    t.peg = NS(pose=peg)
    t.box = NS(pose=box)
    t.peg_head_offset = Pose([L, 0, 0])
    t.box_hole_offset = Pose([0, *offset])
    t.box_hole_radius = r + 0.003
    return t.evaluate()


def controls(cls):
    rows = []
    # Half length 100 mm, static straight insertion from x=-100 mm.
    for h in (-0.016, -0.014, 0.0, 0.005):
        z = run_native(cls, Pose([h - 0.100, 0, 0]), Pose([0, 0, 0]), 0.100, 0.020, [0.0, 0.0])
        rows.append(
            dict(
                head_mm=round(h * 1000, 3),
                inserted_mm=round((h + 0.1) * 1000, 3),
                half_or_more=h >= 0,
                software=bool(z["success"]),
            )
        )
    assert [x["software"] for x in rows] == [False, True, True, True]
    return rows


def rotation(q):
    return Rotation.from_quat(q, scalar_first=True).as_matrix()


def count(path):
    for f, sha in FILES.items():
        if hashlib.sha256((path / f).read_bytes()).hexdigest() != sha:
            raise ValueError("unexpected source or data " + f)
    versions = [evaluator((path / file).read_bytes()) for file in FILES if file.endswith(".py")]
    assert len({tree for _, tree in versions}) == 1
    cls = versions[0][0]
    meta = json.loads((path / "trajectory.json").read_bytes())
    assert meta["env_info"]["env_id"] == "PegInsertionSide-v0"
    assert meta["commit_info"]["commit_id"] == SOURCE["demo_code"]
    episodes = meta["episodes"]
    assert len(episodes) == len({e["episode_id"] for e in episodes}) == 1000
    tally = Counter()
    maximum = Counter()
    examples = []
    margins = []
    sweeps = {mm: {"last": 0, "ever": 0} for mm in (-15, -10, -5, -1, 0)}
    corner_roundoff = 0.0
    with h5py.File(path / "trajectory.h5", "r") as log:
        assert set(log) == {f"traj_{e['episode_id']}" for e in episodes}
        for e in episodes:
            i = e["episode_id"]
            group = log[f"traj_{i}"]
            state = group["env_states"][:].astype(np.float64)
            flag = group["success"][:].astype(bool)
            assert (
                len(state) == 1 + len(flag)
                and len(flag) == e["elapsed_steps"]
                and np.isfinite(state).all()
            )
            seed = e["reset_kwargs"]["seed"]
            assert seed == e["episode_seed"]
            # _load_actors gets these four numbers. Initialization restarts the seed.
            rng = np.random.RandomState(seed)
            L = rng.uniform(0.075, 0.125)
            r = rng.uniform(0.015, 0.025)
            offset = 0.5 * (L - r) * rng.uniform(-1, 1, 2)
            rng.seed(seed)
            peg_start = np.r_[rng.uniform([-0.1, -0.3], [0.1, 0]), r]
            rng.uniform(-np.pi / 3, np.pi / 3)
            box_start = np.r_[rng.uniform([-0.05, 0.2], [0.05, 0.4]), L]
            # 13 columns per actor, ground first. Verify each channel assignment.
            start_error = max(
                np.max(np.abs(peg_start - state[0, 13:16])),
                np.max(np.abs(box_start - state[0, 26:29])),
            )
            assert start_error < 1e-6
            assert np.allclose(state[:, 26:33], state[0, 26:33], rtol=0, atol=1e-7)
            B = rotation(state[0, 29:33])
            P = rotation(state[:, 16:20])
            rel = B.T @ P
            center = (state[:, 13:16] - state[0, 26:29]) @ B - np.r_[0.0, offset]
            head = center + L * rel[:, :, 0]
            native = run_native(
                cls, Pose(state[-1, 13:16], P[-1]), Pose(state[-1, 26:29], B), L, r, offset
            )
            reported = e["info"]
            assert bool(native["success"]) == bool(flag[-1]) == bool(reported["success"])
            assert np.max(abs(head[-1] - native["peg_head_pos_at_hole"])) < 1e-10
            error = np.max(abs(head[-1] - reported["peg_head_pos_at_hole"]))
            assert error < 1e-6
            maximum["reset_error_m"] = max(maximum["reset_error_m"], float(start_error))
            maximum["logged_head_error_m"] = max(maximum["logged_head_error_m"], float(error))
            approx = (head[1:, 0] >= -0.015) & (np.max(np.abs(head[1:, 1:]), axis=1) <= r + 0.003)
            # No use of the published success flag to derive the geometry.
            # In the positive direction the entire rear half has local x <= 0.
            # The mid-plane's maximum x is an upper bound for all of that half.
            middle_max = center[:, 0] + r * (abs(rel[:, 0, 1]) + abs(rel[:, 0, 2]))
            gap = -L - middle_max
            # For arbitrary orientations the rear half may instead extend backwards
            # in local x and forwards in box x. Include that term for all-frame tests.
            rear_gap = gap - L * np.maximum(0, -rel[:, 0, 0])
            # Independent geometric check. Move the eight vertices of the rear
            # half to world coordinates, then project on the box axis.
            vertices = np.array([[x, y, z] for x in (-L, 0) for y in (-r, r) for z in (-r, r)])
            world = vertices @ np.transpose(P, (0, 2, 1)) + state[:, None, 13:16]
            via_vertices = -L - ((world - state[0, 26:29]) @ B[:, 0]).max(axis=1)
            corner_roundoff = max(corner_roundoff, float(np.max(np.abs(rear_gap - via_vertices))))
            assert np.max(abs(rear_gap - via_vertices)) < 1e-10
            for mm, c in sweeps.items():
                legal = (head[1:, 0] >= mm / 1000) & (
                    np.max(abs(head[1:, 1:]), axis=1) <= r + 0.003
                )
                c["last"] += int(legal[-1])
                c["ever"] += int(np.any(legal))
            tally["every_recorded_positive_gap"] += int(np.min(rear_gap) > 0)
            tally["every_recorded_rear_gap_above_5mm"] += int(np.min(rear_gap) > 0.005)
            tally["episodes"] += 1
            tally["post_action_states"] += len(flag)
            tally["software_flag_mismatches"] += int(np.sum(flag != approx))
            tally["terminal_success"] += int(flag[-1])
            tally["terminal_logged_head_x_below_zero"] += int(
                reported["peg_head_pos_at_hole"][0] < 0
            )
            tally["terminal_head_x_below_minus_5mm"] += int(head[-1, 0] < -0.005)
            tally["terminal_forward"] += int(rel[-1, 0, 0] > 0)
            tally["terminal_center_before_entrance"] += int(center[-1, 0] < -L)
            tally["terminal_full_rear_half_before_entrance"] += int(rear_gap[-1] > 0)
            tally["terminal_rear_gap_above_1mm"] += int(rear_gap[-1] > 0.001)
            tally["terminal_rear_gap_above_5mm"] += int(rear_gap[-1] > 0.005)
            tally["every_recorded_rear_gap_above_1mm"] += int(np.min(rear_gap) > 0.001)
            tally["every_recorded_center_before_entrance"] += int(np.max(center[:, 0]) < -L)
            tally["ever_reached_center"] += int(np.max(head[:, 0]) >= 0)
            tally["ever_success"] += int(np.any(flag))
            tally["any_success_with_rear_gap_above_1mm"] += int(
                np.any(flag & (rear_gap[1:] > 0.001))
            )
            margins.append(rear_gap[-1] * 1000)
            if i == 0 or len(examples) < 4 and rear_gap[-1] <= 0:
                examples.append(
                    dict(
                        episode=i,
                        half_length_mm=L * 1000,
                        half_width_mm=r * 1000,
                        final_head_x_mm=float(head[-1, 0] * 1000),
                        final_peg_center_x_mm=float(center[-1, 0] * 1000),
                        midplane_positive_extent_mm=float((middle_max[-1] - center[-1, 0]) * 1000),
                        final_rear_gap_mm=float(rear_gap[-1] * 1000),
                        min_recorded_rear_gap_mm=float(np.min(rear_gap) * 1000),
                        axial_direction_cosine=float(rel[-1, 0, 0]),
                        recorded_success=bool(flag[-1]),
                    )
                )
    assert tally["software_flag_mismatches"] == 0
    assert tally["terminal_success"] == len(episodes) == sweeps[-15]["last"]
    return {
        "scope": "Recorded demonstrations only, sampled poses, no policy rollout. Positive gap is sufficient to show less than half inserted; a nonpositive gap is inconclusive.",
        "versions": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "h5py": h5py.__version__,
            "scipy": scipy.__version__,
        },
        "revisions": SOURCE,
        "sha256": FILES,
        "equal_selected_method_AST": True,
        "axis_aligned_controls": controls(cls),
        "counts": dict(tally),
        "threshold_sensitivity_mm": sweeps,
        "max_gap_difference_from_8_vertex_check_m": corner_roundoff,
        "max_abs_differences": dict(maximum),
        "terminal_rear_gap_mm_min_median_max": np.quantile(margins, [0.0, 0.5, 1.0]).tolist(),
        "examples": examples,
    }


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    p = argparse.ArgumentParser()
    p.add_argument("inputs", type=Path)
    print(json.dumps(count(p.parse_args().inputs), indent=2, allow_nan=False))
