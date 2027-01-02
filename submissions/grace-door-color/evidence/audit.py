"""Audit BabyAI-OpenDoorColor-v0. Output is CSV, diagnostics go to stderr.
The regular east cases are also the east quarter of a balanced diagnostic.
No GRACE model or paper trajectories are used.
"""
import csv
import sys
from collections import Counter, defaultdict
from importlib.metadata import version

import gymnasium as gym
import minigrid  # register environments
import numpy as np
from minigrid.core.constants import IDX_TO_COLOR, OBJECT_TO_IDX, STATE_TO_IDX
from minigrid.envs.babyai.core.verifier import ObjDesc, OpenInstr
from minigrid.utils.baby_ai_bot import BabyAIBot
from minigrid.wrappers import FullyObsWrapper

N = 500
LEVEL = "BabyAI-OpenDoorColor-v0"
# Absolute grid directions E, S, W, N. Grid is indexed [x,y,channel].
STEPS = ((1, 0), (0, 1), (-1, 0), (0, -1))
LEFT, RIGHT, FORWARD, TOGGLE = 0, 1, 2, 5


def doors(objects):
    coords = np.argwhere(objects == OBJECT_TO_IDX["door"]).tolist()
    assert len(coords) == 4
    by_side = [max(coords, key=lambda p: p[0]), max(coords, key=lambda p: p[1]),
               min(coords, key=lambda p: p[0]), min(coords, key=lambda p: p[1])]
    assert len(set(map(tuple, by_side))) == 4
    return by_side


def colors(image):
    return [IDX_TO_COLOR[image[x, y, 1]] for x, y in doors(image[:, :, 0])]


def navigate(objects, facing, side=0):
    """Walk inside the empty room to the tile next to a door, face it and open."""
    ((x, y),) = np.argwhere(objects == OBJECT_TO_IDX["agent"]).tolist()
    door_x, door_y = doors(objects)[side]
    step_x, step_y = STEPS[side]
    dx, dy = door_x - step_x - x, door_y - step_y - y
    want = (0 if dx > 0 else 2) if dx else ((1 if dy > 0 else 3) if dy else side)
    if want != facing:
        return LEFT if (want - facing) % 4 == 3 else RIGHT
    return FORWARD if dx or dy else TOGGLE


def east_only(objects, facing):
    """No mission, colors, door states, seed, reward or environment object."""
    return navigate(objects, facing)


def image_direction(obs):
    image = obs["image"]
    (facing,) = image[:, :, 2][image[:, :, 0] == OBJECT_TO_IDX["agent"]]
    assert int(facing) == int(obs["direction"])
    return int(facing)


def follow_text(obs):
    image = obs["image"]
    target = obs["mission"].split()[2]
    return navigate(image[:, :, 0], image_direction(obs), colors(image).index(target))


def change_goal(env, obs, color):
    """Rebind the goal and its text. Do not edit doors, physics or scoring."""
    level = env.unwrapped
    level.instrs = OpenInstr(ObjDesc("door", color=color))
    level.instrs.reset_verifier(level)
    level.surface = level.mission = level.instrs.surface(level)
    assert level.mission == f"open the {color} door"
    return {**obs, "mission": level.mission}


def run(env, obs, policy, east):
    bot = BabyAIBot(env.unwrapped) if policy == "bot" else None
    actions = []
    while True:
        if policy == "east":
            action = east_only(obs["image"][:, :, 0].copy(), image_direction(obs))
        elif policy == "text":
            action = follow_text(obs)
        else:
            action = bot.replan()
        actions.append(int(action))
        obs, reward, done, truncated, _ = env.step(action)
        success = bool(done and reward > 0)
        image = obs["image"]
        east_open = image[*east, 2] == STATE_TO_IDX["open"]
        if bot is not None:
            # Compare this binary proxy with the simulator's label on every bot step.
            assert image[*east, 0] == OBJECT_TO_IDX["door"]
            assert east_open == success
            if done or truncated:
                assert success and not truncated
                return success, actions
        elif action == TOGGLE:
            assert not truncated
            return success, actions
        else:
            assert not (done or truncated)


def main():
    env = FullyObsWrapper(gym.make(LEVEL))
    stats = defaultdict(Counter)
    targets, facing, east_cells = Counter(), Counter(), Counter()
    for seed in range(N):
        initial, _ = env.reset(seed=seed)
        image = initial["image"].copy()
        sides = doors(image[:, :, 0])
        palette = colors(image)
        assert len(set(palette)) == 4
        assert initial["mission"] == f"open the {palette[0]} door"
        assert all(image[x, y, 2] == STATE_TO_IDX["closed"] for x, y in sides)
        targets[palette[0]] += 1
        facing[int(initial["direction"])] += 1
        east_cells[tuple(sides[0])] += 1
        if seed == 0:
            print("seed 0 E,S,W,N", list(zip(sides, palette)),
                  "direction", initial["direction"], initial["mission"], file=sys.stderr)
        for side, wall in enumerate("ESWN"):
            for policy in (("east", "text", "bot") if not side else ("east", "text")):
                obs, _ = env.reset(seed=seed)
                if side:
                    obs = change_goal(env, obs, palette[side])
                assert np.array_equal(env.observation(obs)["image"], image)
                assert obs["direction"] == initial["direction"]
                assert obs["mission"] == f"open the {palette[side]} door"
                ok, seq = run(env, obs, policy, sides[0])
                if not side and policy == "east":
                    reference = seq
                if policy == "east" or (policy == "text" and not side):
                    assert seq == reference
                assert ok == (policy != "east" or side == 0)
                count = stats[wall, policy]
                count.update(trials=1, successes=int(ok), steps=len(seq))
    env.close()
    print("target colors", targets, "initial direction", facing, "east cells", east_cells,
          file=sys.stderr)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["minigrid", "condition", "goal_wall", "policy", "trials", "successes",
                     "steps", "distinct_initial_directions", "distinct_east_cells",
                     "distinct_original_goal_colors"])
    for (wall, policy), count in stats.items():
        writer.writerow([version("minigrid"), "original" if wall == "E" else "rebound",
                         wall, policy, count["trials"], count["successes"], count["steps"],
                         len(facing), len(east_cells), len(targets)])


if __name__ == "__main__":
    main()
