#!/usr/bin/env python3
"""Run a stdlib-only witness against a fixed OpenAI Baselines checkout.

Usage: python3 verify.py --upstream <UPSTREAM_ROOT>
The checkout must be at commit ea25b9e8b234e6ee1bca43083f8f3cf974143998.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

EXPECTED = {
    "baselines/common/wrappers.py": "a5734e65e58d31e331d30b825c308f88c94aab9686bc2649b5d72d1e9fed5682",
    "baselines/ppo2/runner.py": "aba4e1dfefccc714c84eada8edd78ceb02f9d901816c31cb1cd296e7fd3aa5e4",
    "baselines/common/vec_env/dummy_vec_env.py": "aedda56a2eab3e293176bbf5b6a34cc0195b163e5c3b087a1eea4ddce52fdfbf",
    "baselines/common/cmd_util.py": "bb0205cd117b21a8fe4d220dd9e31a164eeba4ea5812fc77109441a17073057c",
    "baselines/common/retro_wrappers.py": "1dbb135079ec79c954f53efb75a1c24fe12d7da19a8f99af83412b65246f5980",
    "setup.py": "4372f5e542d833b5b4259b6fe1b8232f581b5567e85c54abe0667db01ca485b6",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def checked_sources(root: Path) -> dict[str, Path]:
    files = {}
    for relative, expected in EXPECTED.items():
        path = root / relative
        actual = sha256(path)
        if actual != expected:
            raise SystemExit(f"SHA256 mismatch for {relative}: {actual}")
        files[relative] = path
    return files


class BareWrapper:
    def __init__(self, env):
        self.env = env


class FakeGym:
    Wrapper = BareWrapper


class FakeEnv:
    def __init__(self, underlying_done: bool):
        self.underlying_done = underlying_done
        self.calls = 0

    def step(self, action):
        self.calls += 1
        return "ob", 1.0, self.underlying_done and self.calls == 3, {}

    def reset(self, **kwargs):
        self.calls = 0
        return "reset"


def load_timelimit(path: Path):
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    node = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "TimeLimit")
    module = ast.Module(body=[node], type_ignores=[])
    ast.fix_missing_locations(module)
    namespace = {"gym": FakeGym}
    exec(compile(module, filename="<upstream TimeLimit>", mode="exec"), namespace)
    return namespace["TimeLimit"]


def load_gae_tail(path: Path):
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    runner = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Runner")
    run = next(n for n in runner.body if isinstance(n, ast.FunctionDef) and n.name == "run")
    loop = next(n for n in ast.walk(run) if isinstance(n, ast.For) and n.lineno == 56)
    fn = ast.FunctionDef(
        name="gae_tail",
        args=ast.arguments(posonlyargs=[], args=[
            ast.arg(arg="self"), ast.arg(arg="mb_rewards"), ast.arg(arg="mb_values"),
            ast.arg(arg="mb_dones"), ast.arg(arg="last_values"),
            ast.arg(arg="gamma"), ast.arg(arg="lam"),
        ], vararg=None, kwonlyargs=[], kw_defaults=[], kwarg=None, defaults=[]),
        body=[
            ast.Assign(targets=[ast.Name(id="mb_advs", ctx=ast.Store())],
                       value=ast.List(elts=[ast.List(elts=[ast.Constant(value=0.0)], ctx=ast.Load()),
                                           ast.List(elts=[ast.Constant(value=0.0)], ctx=ast.Load())], ctx=ast.Load())),
            ast.Assign(targets=[ast.Name(id="lastgaelam", ctx=ast.Store())], value=ast.Constant(value=0.0)),
            loop,
            ast.Return(value=ast.Name(id="mb_advs", ctx=ast.Load())),
        ], decorator_list=[],
    )
    module = ast.Module(body=[fn], type_ignores=[])
    ast.fix_missing_locations(module)
    namespace = {}
    exec(compile(module, filename="<upstream Runner.run GAE loop>", mode="exec"), namespace)
    return namespace["gae_tail"], run


def inspect_done_reset(path: Path) -> bool:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    step_wait = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "step_wait")
    source = ast.get_source_segment(path.read_text(encoding="utf-8"), step_wait) or ""
    return "if self.buf_dones[e]" in source and "obs = self.envs[e].reset()" in source


def inspect_entry_points(files: dict[str, Path]) -> dict[str, bool]:
    cmd = files["baselines/common/cmd_util.py"].read_text(encoding="utf-8")
    retro = files["baselines/common/retro_wrappers.py"].read_text(encoding="utf-8")
    setup = files["setup.py"].read_text(encoding="utf-8")
    return {
        "cmd_util_calls_gym_make": "env = gym.make(env_id, **env_kwargs)" in cmd,
        "cmd_util_calls_retro_make": "retro_wrappers.make_retro" in cmd,
        "retro_path_applies_timelimit": "env = TimeLimit(env, max_episode_steps=max_episode_steps)" in retro,
        "setup_pins_gym_0154_to_0159": "gym>=0.15.4, <0.16.0" in setup,
    }


def run_timelimit_cases(TimeLimit):
    rows = []
    for label, underlying_done, calls in (
        ("before-limit continuation", False, 1),
        ("at-limit continuation", False, 3),
        ("at-limit underlying terminal", True, 3),
    ):
        env = FakeEnv(underlying_done)
        wrapped = TimeLimit(env, max_episode_steps=3)
        wrapped.reset()
        result = None
        for _ in range(calls):
            result = wrapped.step(None)
        observation, reward, done, info = result
        rows.append({
            "case": label,
            "calls": calls,
            "underlying_done": underlying_done,
            "returned_done": done,
            "truncated_flag": info.get("TimeLimit.truncated", False),
            "observation": observation,
            "reward": reward,
        })
    return rows


def run_gae_cases(gae_tail, boundary):
    class Scalar:
        def __init__(self, value):
            self.value = float(value)

        def __add__(self, other):
            return Scalar(self.value + float(other))

        def __radd__(self, other):
            return Scalar(float(other) + self.value)

        def __sub__(self, other):
            return Scalar(self.value - float(other))

        def __rsub__(self, other):
            return Scalar(float(other) - self.value)

        def __mul__(self, other):
            return Scalar(self.value * float(other))

        def __rmul__(self, other):
            return Scalar(float(other) * self.value)

        def __float__(self):
            return self.value

    class RunnerState:
        pass

    def calculate(final_done, initial_dones, values, last_value):
        state = RunnerState()
        state.nsteps = len(values)
        state.dones = final_done
        state.gamma = 0.99
        state.lam = 0.95
        result = gae_tail(state, [Scalar(1)] * state.nsteps, list(map(Scalar, values)),
                          initial_dones, Scalar(last_value), state.gamma, state.lam)
        return [float(result[i]) + v for i, v in enumerate(values)]

    assert boundary["returned_done"] and boundary["truncated_flag"] and not boundary["underlying_done"]
    done = boundary["returned_done"]
    final_obs_value, reset_value = 100, 7
    reference = 1 + 0.99 * final_obs_value
    rows = []
    for position in ("internal", "last"):
        internal = position == "internal"
        index = 0 if internal else 1
        # The continuation after an internal reset belongs to a separate episode.
        def replay(reset):
            if internal:
                return calculate(False, [False, done], [0, reset], 20)[index]
            return calculate(done, [False, False], [0, 0], reset)[index]
        observed = replay(reset_value)
        assert observed == replay(70) == 1.0
        rows.append(dict(position=position, t=index, done_source="mb_dones[t+1]" if internal else "self.dones",
                         code_return=observed, final_observation_value=final_obs_value,
                         reset_observation_value=reset_value, bootstrap_reference=reference,
                         wrong_reset_bootstrap_only=1 + 0.99 * reset_value))
    normal = calculate(False, [False], [0], final_obs_value)[0]
    terminal = calculate(True, [False], [0], reset_value)[0]
    assert normal == reference == 100 and terminal == 1
    return {"time_limit": rows, "normal": normal, "true_terminal": terminal}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream", required=True, help="fixed OpenAI Baselines checkout root")
    args = parser.parse_args()
    root = Path(args.upstream)
    files = checked_sources(root)
    TimeLimit = load_timelimit(files["baselines/common/wrappers.py"])
    gae_tail, run_node = load_gae_tail(files["baselines/ppo2/runner.py"])
    done_reset = inspect_done_reset(files["baselines/common/vec_env/dummy_vec_env.py"])
    entry_points = inspect_entry_points(files)
    timelimit = run_timelimit_cases(TimeLimit)
    gae = run_gae_cases(gae_tail, timelimit[1])
    run_source = ast.get_source_segment(files["baselines/ppo2/runner.py"].read_text(encoding="utf-8"), run_node) or ""
    uses_truncation = "TimeLimit.truncated" in run_source or "terminal_observation" in run_source
    assert done_reset and not uses_truncation and all(entry_points.values())
    result = {
        "fixed_commit": "ea25b9e8b234e6ee1bca43083f8f3cf974143998",
        "sha256_verified": {key: EXPECTED[key] for key in EXPECTED},
        "timelimit_cases": timelimit,
        "gae_cases": gae,
        "runner_reads_truncation_metadata": uses_truncation,
        "dummy_vec_env_resets_observation_on_done": done_reset,
        "entry_points": entry_points,
        "finding": "At a time-limit boundary the wrapper returns done=True with TimeLimit.truncated=True, while Runner.run uses only done for nextnonterminal and its extracted GAE loop returns 1.0 instead of the 100.0 bootstrap reference.",
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
