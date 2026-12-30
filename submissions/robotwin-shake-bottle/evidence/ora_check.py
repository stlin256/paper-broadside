"""Check two FastRUA ORA gallery records without executing the embedded code.

Run python3 ora_check.py > ora_results.csv to fetch run.json via curl, or
python3 ora_check.py DIR for local DIR/<task>/ora.json copies. Python 3.9+.

See https://fastrua.ai/ora/static/gallery/run3d.js for ORA's display logic
(lines 230 and 736-737) and planned paths (lines 141-148, 752-756).
"official" is ORA's within-step-limit result, not author certification.
Spans use the stored scene coordinates. The sampled plans do not measure
actual bottle position, orientation, velocity or the absence of shaking.
"""
import argparse
import ast
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = "https://fastrua.ai/ora/static/gallery/runs/"
RECORDS = [
    ("shake_bottle", "ora-glue-code-robotwin-13f6a2871f67--20261105T070300Z",
     "4c12499d086b1d4d896cb621125af10caf6daad8cdb63c7a3fc390d905aa93e3"),
    ("shake_bottle_horizontally", "ora-glue-code-robotwin-0f8e7019c513--20261105T071238Z",
     "8d9257c9f31da8fafd60129d964091206d8362fbcc911becd954df1421289dc1"),
]


def inspect_run(task, run, digest, directory):
    if directory is None:
        data = subprocess.check_output([
            "curl", "-fsSL", "--retry", "2", "--max-time", "60",
            f"{ROOT}{run}/run.json",
        ])
    else:
        data = (directory / task / "ora.json").read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"source SHA-256 mismatch for {run}")

    d = json.loads(data)
    if (d["schema"], d["run"], d["task"], d["benchmark"]) != (
        "ora-site.run3d.v2", run, task, "RoboTwin"
    ):
        raise ValueError(f"unexpected metadata for {run}")

    step, = d["timeline"]
    moves = step["motions"]
    # Count direct call sites in the displayed program, not prior attempts.
    calls = sum(
        isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
        and node.func.attr == "grasp_execute"
        and isinstance(node.func.value, ast.Name) and node.func.value.id == "tools"
        for p in step["program"] for node in ast.walk(ast.parse(p["text"]))
    )
    last = moves[-1]
    if any(m["tool"] != "grasp_execute" or m["arms"] != ["left"] for m in moves):
        raise ValueError(f"unexpected tool or arm for {run}")
    if last["phase"] != "lift" or not last["sum"].endswith("environment terminal"):
        raise ValueError(f"unexpected terminal motion for {run}")
    path = last["path"]["left"]
    if any(len(pt) != 3 for pt in path):
        raise ValueError(f"unexpected path shape for {run}")
    axes = list(zip(*path))
    span = [max(axis) - min(axis) for axis in axes]
    return dict(
        run=run, task=task, seed=int(d["variant"].split()[1]),
        ora_official=int(d["official"]), ora_after_limit=int(d["after_limit"]),
        termination=d["termination"], decisions=d["decisions"], model_calls=d["model_calls"],
        program=step["label"], earlier_items_failed=sum(not it["ok"] for it in step["before"]),
        grasp_execute_call_sites=calls, left_grasp_motions=len(moves),
        phases="|".join(m["phase"] for m in moves), terminal_phase=last["phase"],
        scene_frames=len(d["frames"]), planned_lift_points=len(path),
        **{f"plan_span_{i}": f"{x:.4f}" for i, x in enumerate(span)},
        plan_axis_1_decreases=sum(b < a for a, b in zip(axes[1], axes[1][1:])),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, nargs="?")
    args = parser.parse_args()
    rows = [inspect_run(*r, args.directory) for r in RECORDS]
    out = csv.DictWriter(sys.stdout, fieldnames=rows[0].keys(), lineterminator="\n")
    out.writeheader()
    out.writerows(rows)


if __name__ == "__main__":
    main()
