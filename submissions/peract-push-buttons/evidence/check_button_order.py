# SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""Enumerate abstract button colors and isolated press events, not robot actions.

Python 3.9+ standard library. No network, simulator, datasets or RLBench imports.
Source locations and assumptions are in ../peract-push-buttons.md.
"""
from collections import Counter
from fractions import Fraction
from itertools import permutations
from math import factorial

# Color ranks in the published task's base palette, independent of object IDs.
# 0 = maroon, 1 = green, 2 = blue. The other 15 are distinct colors.
PALETTE = range(18)
N = 50


def plan(visible):
    """Use only the unordered visible base colors. Each button is tried once."""
    return tuple(sorted(visible))


def accepted(goal, presses):
    """Each press is observed in isolation. Progress survives intervening presses."""
    matched = 0
    for color in presses:
        if color == goal[matched]:
            matched += 1
            if matched == len(goal):
                return True
    return False


def audit():
    triples = list(permutations(PALETTE, 3))
    goals = [triples[i // 3][:1 + i % 3] for i in range(N)]
    print("variation IDs:", len(goals), "distinct goals:", len(set(goals)))
    for j in range(3):
        print("position", j + 1, "color counts:",
              dict(Counter(g[j] for g in goals if len(g) > j)))

    cases, wins, perfect, reversed_goals = Counter(), Counter(), [], 0
    exceptions = []
    random_baseline = Fraction(0)
    for i, goal in enumerate(goals):
        k = len(goal)
        rest = [color for color in PALETTE if color not in goal]
        # Preserve the labeling of the two spare buttons for one-press goals.
        # Pass only a set of colors to the planner, never the goal or that labeling.
        all_pass = True
        for extras in permutations(rest, 3 - k):
            visible = frozenset(goal + extras)
            order = plan(visible)
            ok = accepted(goal, order)
            cases[k] += 1
            wins[k] += int(ok)
            all_pass &= ok
            if order[:k] != goal:
                exceptions.append((i, goal, extras, order))
            if k == 3:
                reversed_goals += int(accepted(goal[::-1], order))

            # Cross-check every possible order against the subsequence definition.
            # For distinct colors, removing non-goals must recover the goal.
            count = 0
            for trial in permutations(visible):
                passed = accepted(goal, trial)
                projected = tuple(c for c in trial if c in goal)
                if passed != (projected == goal):
                    raise ValueError("Progress and projection disagree")
                count += passed
            if count * factorial(k) != 6:
                raise ValueError("Unexpected random-order count")
        if all_pass:
            perfect.append(i)
        # Equal weight per ID, not per distractor assignment.
        random_baseline += Fraction(1, N * factorial(k))

    for k in (1, 2, 3):
        print(f"{k} target(s): IDs={sum(len(g) == k for g in goals)}, "
              f"distinct={len({g for g in goals if len(g) == k})}, "
              f"accepted={wins[k]}/{cases[k]}")
    total = sum(cases.values())
    print(f"All assignments passed for {len(perfect)}/{N} IDs")
    print(f"Accepted: {sum(wins.values())}/{total}")
    print(f"Exact prefix: {total - len(exceptions)}/{total}")
    print("Prefix exceptions (ID, goal, spare, order):", exceptions)
    print(f"Reversed three-button goals: {reversed_goals}/{cases[3]}")
    print(f"Uniform ID and random order: {random_baseline} = {float(random_baseline):.2%}")


if __name__ == "__main__":
    audit()
