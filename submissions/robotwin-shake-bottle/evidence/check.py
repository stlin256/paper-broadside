"""Replay synthetic bottle poses through pinned RoboTwin scoring code.

python check.py                 # read 4 files per revision from GitHub
python check.py /path/to/root   # offline, use root/<full commit>/<path>
Requires Python 3.10+ and NumPy. Only source files with matching SHA-256 run.
"""
import ast
import hashlib
import sys
from pathlib import Path
from types import SimpleNamespace as NS
from urllib.request import urlopen

import numpy as np

TASKS = {
    "shake_bottle": "2e37395b302eb37ecac39b2a676ea119c4bf7a1dcc9e6df75cd683a5cf37b026",
    "shake_bottle_horizontally": "def5f373a3a289c946bb32c6d01145672432dbe1d2b71a10992e5280d5f8dead",
}
REVISIONS = {
    "c971390b50c863002dccf0f62c28890bacb5336c": "743a7d1edd7b8b5ad61a171c6cd86e593c975838e5a21060f7e6b901f4152660",
    "c3ddfa8b97d5519efa828b075999bd0006778e5e": "448f7152b65cb9102217cf5463aa821d72810ca56f63d5a797ec7bd43e23e101",
    "11702113eb0ef07d57222e2de88770d020b925c5": "ef2784670e207aec2c20a148ec6e9b826dec5701aa6c099af6df50bed95c83a1",
}
LEGACY = ("script/eval_policy.py", "8b16c766a9c401163418b425e413ebe7f4127d6b132b9c7c4d6b6f8752d57681")
REMOTE = ("scripts/eval_policy_xpolicylab.py", "d3d1e23ffb52e29677699377a9b1dd44fa39f277504f3a6aa60452abc4a83287")


def functions(rev, path, digest, scope, *names):
    """Extract complete named functions. Do not import the simulator or run module setup."""
    if len(sys.argv) == 2:
        data = (Path(sys.argv[1]) / rev / path).read_bytes()
    else:
        url = f"https://raw.githubusercontent.com/RoboTwin-Platform/RoboTwin/{rev}/{path}"
        with urlopen(url, timeout=30) as response:
            data = response.read()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Unexpected source bytes: {rev}/{path}")
    tree = ast.parse(data, filename=path)
    nodes = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name in names]
    if sorted(n.name for n in nodes) != sorted(names):
        raise ValueError(f"Expected one definition each: {names}")
    import __future__
    module = ast.Module(body=nodes, type_ignores=[])
    exec(compile(module, path, "exec", flags=__future__.annotations.compiler_flag), scope)


def noop(*args, **kwargs):
    pass


def planner(*args, **kwargs):
    # Each action has 20 substeps. Commands do not drive the synthetic bottle.
    zeros = np.zeros((20, 6))
    return None, zeros, zeros, None, None


class Replay:
    render_freq = 0
    eval_video_path = None
    step_lim = 2
    get_obs = get_instruction = set_instruction = close_env = _update_render = noop

    def __init__(self, bias, heights):
        self.table_z_bias = bias
        self.heights = heights
        self.scene = NS(step=self.advance)
        self.bottle = NS(get_pose=lambda: NS(p=(0.12, -0.1, self.z), q=(0, 0, 1, 0)))
        self.robot = NS(set_arm_joints=noop, set_gripper=noop)
        for side in ("left", "right"):
            setattr(self.robot, f"get_{side}_arm_jointState", lambda: [0.] * 7)
            setattr(self.robot, f"get_{side}_gripper_val", lambda: 0.)
            setattr(self.robot, f"{side}_mplib_planner", NS(TOPP=planner))
        self.resets = 0

    def setup_demo(self, **kwargs):
        self.resets += 1
        if self.resets > 2:
            raise SystemExit("Unexpected seed retry")
        self.z = 0.785 + self.table_z_bias
        self.eval_success = False
        self.take_action_cnt = self.steps = 0

    def play_once(self):
        # Only for seed admission. setup_demo resets this before policy scoring.
        self.plan_success = True
        self.z = 0.85 + self.table_z_bias
        return {"info": {}}

    def advance(self):
        self.z = self.heights[self.steps] / 1000 + self.table_z_bias
        self.steps += 1


def run(rev):
    remote = rev.startswith("1170211")
    action = np.zeros(14)
    # Replace model, transport, instruction generator and simulator interfaces.
    scope = dict(np=np, print=noop, UnStableError=RuntimeError, parse_bool=bool,
                 generate_episode_descriptions=lambda *a: [{"unseen": ["test"]}],
                 eval_function_decorator=lambda p, f: policy if f == "eval" else noop,
                 prepare_policy_case=noop, reset_policy=noop, build_instruction=noop,
                 robotwin_obs_to_xpolicylab=noop, call_policy_update_obs=noop,
                 query_policy_action_chunk=lambda client: [action],
                 convert_policy_action=lambda *a, **kw: (action, "qpos"),
                 notify_trial_end=noop, safe_close_env=noop, PolicyEvaluationError=RuntimeError)

    def policy(env, model, obs):
        env.take_action(action)

    functions(rev, "envs/_base_task.py", REVISIONS[rev], scope, "take_action")
    if remote:
        functions(rev, *REMOTE, scope, "eval_remote_policy", "is_episode_end")
    else:
        functions(rev, *LEGACY, scope, "eval_policy")

    ramp = list(range(786, 806))
    cases = {
        "below": ([min(h, 799) for h in ramp] + [799] * 20, (0, 2, 40)),
        "equal": ([min(h, 800) for h in ramp] + [800] * 20, (0, 2, 40)),
        "lift": (ramp + [805] * 20, (1, 1, 16)),
        "pulse": (ramp[:16] + [799] * 24, (1, 1, 16)),
    }
    for task, digest in TASKS.items():
        functions(rev, f"envs/{task}.py", digest, scope, "check_success")
        env_class = type(task, (Replay,), {k: scope[k] for k in ("check_success", "take_action")})
        for bias in (0., -0.02):
            for label, (heights, expected) in cases.items():
                env = env_class(bias, heights)
                args = dict(task_name=task, policy_name="stub", task_config="stub",
                            ckpt_setting="stub", render_freq=0, clear_cache_freq=1)
                inputs = (task, env, args, None, 0)
                options = dict(test_num=1, instruction_type="unseen")
                if remote:
                    seed, count = scope["eval_remote_policy"](*inputs, usr_args={}, **options)
                else:
                    seed, count = scope["eval_policy"](*inputs, **options)
                got = (count, env.take_action_cnt, env.steps)
                print(rev[:7], task, f"{bias:.2f}", label, *got, f"{env.z:.3f}", sep=",")
                if (seed, env.resets, env.test_num, got) != (1, 2, 1, expected):
                    raise AssertionError((seed, env.resets, env.test_num, got, expected))


if __name__ == "__main__":
    if len(sys.argv) > 2:
        raise SystemExit("Usage: python check.py [source-root]")
    print("revision,task,bias,case,success_count,actions,substeps,last_z")
    for commit in REVISIONS:
        run(commit)
