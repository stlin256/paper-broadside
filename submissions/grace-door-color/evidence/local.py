"""Partial-view control for BabyAI-OpenDoorColor-v0. Run with MiniGrid 3.4.0.
Policy inputs are absolute heading and the category of the tile straight ahead.
The room is empty and has one unlocked door on each side. No GRACE model is used.
"""
import csv
import sys
from importlib.metadata import version

import gymnasium as gym
import minigrid  # registers the environment
import numpy as np
from minigrid.core.constants import OBJECT_TO_IDX

EAST, SOUTH, NORTH = 0, 1, 3
LEFT, RIGHT, FORWARD, TOGGLE = 0, 1, 2, 5
EMPTY, WALL, DOOR = (OBJECT_TO_IDX[name] for name in ("empty", "wall", "door"))


class SideScan:
    """Face east. At the east wall, scan south to the corner, then north."""
    def __init__(self):
        self.desired = EAST
        self.scan = SOUTH

    def act(self, heading, front):
        if heading != self.desired:
            return LEFT if (self.desired - heading) % 4 == 3 else RIGHT
        if heading == EAST:
            if front == DOOR:
                return TOGGLE
            if front == EMPTY:
                return FORWARD
            assert front == WALL
            self.desired = self.scan
            return RIGHT if self.scan == SOUTH else LEFT
        if front == EMPTY:
            self.desired = EAST
            return FORWARD
        # A wall or another door ends the southward sweep. Never open it.
        assert self.scan == SOUTH and front in (WALL, DOOR)
        self.desired = self.scan = NORTH
        return LEFT


def main():
    env = gym.make("BabyAI-OpenDoorColor-v0")  # default partial, agent-relative view
    rows = []
    for seed in range(500):
        obs, _ = env.reset(seed=seed)
        start = int(obs["direction"])
        policy = SideScan()
        steps = 0
        while True:
            assert obs["image"].shape == (7, 7, 3)
            # In the egocentric view the agent is at (3,6), looking toward (3,5).
            action = policy.act(int(obs["direction"]), int(obs["image"][3, 5, 0]))
            obs, reward, done, truncated, _ = env.step(action)
            steps += 1
            if action == TOGGLE or done or truncated:
                success = action == TOGGLE and done and reward > 0 and not truncated
                break
        rows.append((start, int(success), steps))

        # Post-trial checks only. The controller has never seen the world map.
        grid = env.unwrapped.grid.encode()
        x, y = np.where(grid[:, :, 0] == DOOR)
        assert len(x) == 4
        extremes = (x, -x, y, -y)
        assert all((axis == axis.max()).sum() == 1 for axis in extremes)
        assert len({int(axis.argmax()) for axis in extremes}) == 4
        inside = grid[x.min()+1:x.max(), y.min()+1:y.max(), 0]
        assert inside.size > 0 and np.all(inside == EMPTY)
    env.close()

    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["minigrid", "initial_direction", "trials", "first_open_successes",
                     "steps", "minimum_steps", "maximum_steps"])
    for label in (0, 1, 2, 3, "all"):
        part = [(ok, n) for d, ok, n in rows if d == label or label == "all"]
        hits, lengths = zip(*part)
        writer.writerow([version("minigrid"), label, len(part), sum(hits), sum(lengths),
                         min(lengths), max(lengths)])


if __name__ == "__main__":
    main()
