"""Compare the original Transport test with settled geometry in a later simulator.

Pass a directory of three source files from the pinned offline_study revision.
This script checks hashes before selecting four reviewed functions. It never
edits the simulator, reads demonstrations, or connects to a network.
"""

import ast
import hashlib
import json
import platform
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import mujoco
import robosuite as suite
from robosuite.models.base import MujocoModel

COMMIT = "d9baa17d5328d7b0ec15ecda54c76c61bb983124"
HASHES = {
    "two_arm_transport.py": "8eb3d8b65a5f7c4ba9aab7b3620bed8c283096fb6eb0f38f3304bf36c3a51197",
    "transport.py": "a6869ce28541592a29aec37d3f771d66f986e3219e43cc489c565172c0b76146",
    "sim_utils.py": "f19b7c281ad4550a3206d0281a1841f846fb4972fc2e8ab57d7ec7e67bc7d2e9",
}
PAIRS = (("target_bin", "payload", -0.2), ("trash_bin", "trash", 0.2))
CASES = [
    (False, False, None),
    (True, False, None),
    (False, True, None),
    (True, True, None),
    (True, True, "payload"),
    (True, True, "trash"),
]


def select(path, owner, name, **scope):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != HASHES[path.name]:
        raise ValueError(f"unexpected input {path.name}")
    tree = ast.parse(raw)
    if owner:
        (tree,) = [x for x in tree.body if isinstance(x, ast.ClassDef) and x.name == owner]
    (fun,) = [x for x in tree.body if isinstance(x, ast.FunctionDef) and x.name == name]
    # Only @property is used. Call its getter explicitly below.
    exec(compile(ast.Module(body=[fun], type_ignores=[]), path.name, "exec"), scope)
    return scope[name]


def original(root):
    utility = SimpleNamespace(
        check_contact=select(root / "sim_utils.py", None, "check_contact", MujocoModel=MujocoModel)
    )
    getters = {
        name: select(root / "transport.py", "TransportGroup", name, SU=utility)
        for name in ("payload_in_target_bin", "trash_in_trash_bin")
    }
    old_group = type("OriginalGroup", (), getters)
    test = select(root / "two_arm_transport.py", "TwoArmTransport", "_check_success")

    def evaluate(group):
        old = old_group()
        old.sim = group.sim
        for bin_name, obj, _ in PAIRS:
            for attr in (bin_name, obj):
                setattr(old, attr, getattr(group, attr))
        return (
            old.payload_in_target_bin,
            old.trash_in_trash_bin,
            test(SimpleNamespace(transport=old)),
        )

    return evaluate


def status(env, historical):
    group = env.transport
    indicators = (group.payload_in_target_bin, group.trash_in_trash_bin, env._check_success())
    previous = historical(group)
    assert indicators == previous
    return [int(x) for x in (*indicators, previous[-1])]


def span(sim, receptacle, item):
    """Support intervals along the base normal, positive toward the opening."""
    gid = sim.model.geom_name2id
    xyz = sim.data.geom_xpos
    rot = lambda i: sim.data.geom_xmat[i].reshape(3, 3)
    (base,) = receptacle.base_geoms
    b = gid(base)
    assert sim.model.geom_type[b] == mujoco.mjtGeom.mjGEOM_BOX
    normal = rot(b)[:, 2]
    walls = [gid(k) for k in receptacle.contact_geoms if k != base]
    assert len(walls) == 4 and min((xyz[i] - xyz[b]) @ normal for i in walls) > 0.06
    extents = []
    for name in item.contact_geoms:
        i = gid(name)
        size = sim.model.geom_size[i]
        q = rot(i).T @ normal
        if sim.model.geom_type[i] == mujoco.mjtGeom.mjGEOM_BOX:
            rad = np.dot(size, np.abs(q))
        elif sim.model.geom_type[i] == mujoco.mjtGeom.mjGEOM_CYLINDER:
            rad = size[0] * np.linalg.norm(q[:2]) + size[1] * abs(q[2])
        else:
            raise ValueError("unhandled shape")
        center = (xyz[i] - xyz[b]) @ normal
        extents.append((center - rad, center + rad))
    speed = np.linalg.norm(sim.data.get_joint_qvel(item.joints[0])[:3])
    return min(x[0] for x in extents), max(x[1] for x in extents), normal[2], speed


def trial(env, historical, baseline, flip_h, flip_t, missing):
    env.reset()
    sim = env.sim
    objects = env.transport.objects

    def put(key, point, orientation=None):
        joint = objects[key].joints[0]
        pose = baseline[key].copy()
        pose[:3] = point
        if orientation is not None:
            pose[3:] = orientation
        sim.data.set_joint_qpos(joint, pose)
        sim.data.set_joint_qvel(joint, np.zeros(6))

    # Keep all starting object poses matched within a seed, including the lid.
    for key, pose in baseline.items():
        put(key, pose[:3])
    for (box, item, x), flip in zip(PAIRS, (flip_h, flip_t)):
        put(box, [x, 0.45, 0.876], [0.0, 1.0, 0.0, 0.0] if flip else [1.0, 0.0, 0.0, 0.0])
        if item == missing == "payload":
            continue  # stays in start bin
        put(item, [0 if item == missing else x, 0.45, (0.95 if flip else 0.81) + 0.051])
    sim.forward()
    assert status(env, historical) == [0] * 4
    series = []
    bounds = [[], []]
    for frame in range(80):
        _, reward, done, _ = env.step(np.zeros(env.action_dim))
        assert not done
        row = status(env, historical)
        assert reward == row[2]
        series.append(row + [int(reward)])
        if frame >= 40:
            for i, (box, item, x) in enumerate(PAIRS):
                bounds[i].append(span(sim, objects[box], objects[item]))
    wanted = [int(missing != "payload"), int(missing != "trash")] + [int(missing is None)] * 3
    assert all(r == wanted for r in series[40:])
    summary = {}
    for (box, item, x), flip, samples in zip(PAIRS, (flip_h, flip_t), bounds):
        values = np.array(samples)
        assert np.all(values[:, 2] * (-1 if flip else 1) > 0.999)
        low = min(values[:, 0])
        high = max(values[:, 1])
        if item != missing:
            assert high < 0 if flip else low > 0
        summary[item] = {
            "inverted": flip,
            "all_collision_shapes_union_envelope_mm": [
                round(float(v * 1000), 4) for v in [low, high]
            ],
            "peak_translation_mm_s": round(float(max(values[:, 3]) * 1000), 5),
        }
    return {
        "displaced": missing,
        "first_success_step": next((i for i, r in enumerate(series, 1) if r[2]), None),
        "last_40_totals": np.sum(series[40:], axis=0).tolist(),
        "last_40_geometry": summary,
    }


def run(seed, historical):
    np.random.seed(seed)
    env = suite.make(
        "TwoArmTransport",
        robots=["Panda", "Panda"],
        has_offscreen_renderer=False,
        has_renderer=False,
        use_camera_obs=False,
        use_object_obs=True,
        hard_reset=False,
        initialization_noise=None,
        control_freq=20,
        seed=seed,
    )
    try:
        env.reset()
        assert status(env, historical) == [0] * 4
        sim = env.sim
        objects = env.transport.objects
        baseline = {
            k: np.array(sim.data.get_joint_qpos(obj.joints[0]), copy=True)
            for k, obj in objects.items()
        }
        bins = {}
        for name, item, x in PAIRS:
            b = objects[name]
            i = sim.model.geom_name2id(b.base_geoms[0])
            bins[name] = {
                "mass_kg": float(sim.model.body_mass[sim.model.body_name2id(b.root_body)]),
                "base_half_thickness_mm": float(sim.model.geom_size[i, 2] * 1000),
                "item_shapes": len(objects[item].contact_geoms),
            }
        return {
            "seed": seed,
            "bins": bins,
            "control_dim": env.action_dim,
            "initial_success": False,
            "dt": float(sim.model.opt.timestep),
            "trials": [trial(env, historical, baseline, *case) for case in CASES],
        }
    finally:
        env.close()


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    historical = original(Path(sys.argv[1]))
    result = {
        "runtime": {
            "robosuite": suite.__version__,
            "mujoco": mujoco.__version__,
            "numpy": np.__version__,
            "python": platform.python_version(),
        },
        "historical_predicates_commit": COMMIT,
        "sha256": HASHES,
        "setup": "Staged poses, unchanged contact physics. The old predicates read the same new simulation.",
        "columns": [
            "payload_touches_base",
            "trash_touches_base",
            "v152_success",
            "original_success",
            "v152_reward",
        ],
        "seeds": [run(s, historical) for s in (7, 17, 27)],
    }
    print(json.dumps(result, indent=2, allow_nan=False))
