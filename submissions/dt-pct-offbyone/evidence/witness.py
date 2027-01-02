#!/usr/bin/env python3
"""AST witness for the fixed Decision Transformer %BC boundary.

Only Python's standard library is used.  Initialization and the loop are extracted from the
hash-pinned upstream source and executed with small list inputs.  No complete upstream
file is stored.
"""
import ast
import hashlib
import json
import urllib.request


BUG_COMMIT = "f04280e3668a992c41b38bdfb6b6181d61b4dc52"
FIX_COMMIT = "e2d82e68f330c00f763507b3b01d774740bee53f"
SOURCE_PATH = "gym/experiment.py"
BUG_URL = (
    "https://raw.githubusercontent.com/kzl/decision-transformer/"
    + BUG_COMMIT
    + "/"
    + SOURCE_PATH
)
FIX_URL = f"https://raw.githubusercontent.com/kzl/decision-transformer/{FIX_COMMIT}/{SOURCE_PATH}"
EXPECTED = {
    BUG_COMMIT: "494b9b792262beef683763771cc1644d06d2240cadc7c4c4060a19b92385a5c0",
    FIX_COMMIT: "6cfb1c220e9ae6f1f8a720ee5b6de4db2e93de5170ee35163adbb28af4782227",
}


def fetch(url, commit):
    with urllib.request.urlopen(url, timeout=60) as response:
        raw = response.read()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != EXPECTED[commit]:
        raise AssertionError((commit, digest))
    return raw


def loop_node(raw):
    tree = ast.parse(raw, filename=SOURCE_PATH)
    loops = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.While)
        and node.lineno == 109
        and node.col_offset == 4
    ]
    if len(loops) != 1:
        raise AssertionError("expected one line-109 selection loop")
    return loops[0]


def execute_loop(raw):
    loop = loop_node(raw)
    tree = ast.parse(raw, filename=SOURCE_PATH)
    initial = sorted(
        (n for n in ast.walk(tree) if isinstance(n, ast.Assign) and 106 <= n.lineno <= 108),
        key=lambda n: n.lineno,
    )
    assert [n.lineno for n in initial] == [106, 107, 108]
    prefix = ast.parse("def choose(traj_lens, sorted_inds, num_timesteps): trajectories = traj_lens")
    fn = prefix.body[0]
    fn.body.extend(initial)
    fn.body.append(loop)
    fn.body.append(ast.parse("return num_trajectories, timesteps, ind").body[0])
    ast.fix_missing_locations(prefix)
    namespace = {}
    exec(compile(prefix, SOURCE_PATH, "exec"), namespace)
    choose = namespace["choose"]
    return choose


def main():
    bug_raw = fetch(BUG_URL, BUG_COMMIT)
    fix_raw = fetch(FIX_URL, FIX_COMMIT)
    bug_loop = loop_node(bug_raw)
    fix_loop = loop_node(fix_raw)
    bug_choose = execute_loop(bug_raw)
    fix_choose = execute_loop(fix_raw)

    # The best trajectory has length 2, the next-best has length 3, and the
    # exact budget is 5.  A strict < drops the next-best trajectory at equality.
    boundary = {"traj_lens": [2, 3, 7], "sorted_inds": [2, 1, 0], "target": 5}
    control = {"traj_lens": [2, 3, 7], "sorted_inds": [2, 1, 0], "target": 6}
    full_budget = {"traj_lens": [2, 3, 7], "sorted_inds": [2, 1, 0], "target": 12}
    oversized = dict(boundary, target=1)
    result = {
        "initialization_lines": [106, 107, 108],
        "first_over_budget_input": oversized,
        "first_over_budget_bug_output": bug_choose(oversized["traj_lens"], oversized["sorted_inds"], 1),
        "first_over_budget_fixed_output": fix_choose(oversized["traj_lens"], oversized["sorted_inds"], 1),
        "bug_commit": BUG_COMMIT,
        "fixed_commit": FIX_COMMIT,
        "bug_sha256": hashlib.sha256(bug_raw).hexdigest(),
        "fixed_sha256": hashlib.sha256(fix_raw).hexdigest(),
        "bug_line": bug_loop.lineno,
        "fixed_line": fix_loop.lineno,
        "bug_comparator": type(bug_loop.test.values[1].ops[0]).__name__,
        "fixed_comparator": type(fix_loop.test.values[1].ops[0]).__name__,
        "boundary_input": boundary,
        "boundary_bug_output": bug_choose(
            boundary["traj_lens"], boundary["sorted_inds"], boundary["target"]
        ),
        "boundary_fixed_output": fix_choose(
            boundary["traj_lens"], boundary["sorted_inds"], boundary["target"]
        ),
        "control_input": control,
        "control_bug_output": bug_choose(
            control["traj_lens"], control["sorted_inds"], control["target"]
        ),
        "control_fixed_output": fix_choose(
            control["traj_lens"], control["sorted_inds"], control["target"]
        ),
        "full_budget_input": full_budget,
        "full_budget_bug_output": bug_choose(
            full_budget["traj_lens"], full_budget["sorted_inds"], full_budget["target"]
        ),
        "full_budget_fixed_output": fix_choose(
            full_budget["traj_lens"], full_budget["sorted_inds"], full_budget["target"]
        ),
    }
    assert result["first_over_budget_bug_output"] == result["first_over_budget_fixed_output"] == (1, 2, 1)
    assert result["bug_comparator"] == "Lt"
    assert result["fixed_comparator"] == "LtE"
    assert result["boundary_bug_output"] == (1, 2, 1)
    assert result["boundary_fixed_output"] == (2, 5, 0)
    assert result["control_bug_output"] == result["control_fixed_output"] == (2, 5, 0)
    assert result["full_budget_bug_output"] == (2, 5, 0)
    assert result["full_budget_fixed_output"] == (3, 12, -1)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
