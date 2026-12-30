"""Recompute the tables from local CSVs. Requires only the Python standard library."""

import csv
import sys
from collections import Counter
from pathlib import Path

base = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent


def read(name):
    with (base / (name + ".csv")).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def key(r):
    return (r["task"], int(r["ep"]), r["mode"])


def stats(rows, field):
    vals = [float(r[field]) for r in rows]
    return f"{min(vals):.4f} ... {max(vals):.4f}"


def fingers(r, when):
    hand = "fl" if r["arm"] == "left" else "fr"
    found = set(r[when + "_contacts"].split("+"))
    return {hand + "_link7", hand + "_link8"} <= found


def verify():
    paired = read("paired")
    timing = {key(t): t for t in read("timing")}
    experts = read("expert")
    assert len(experts) == len(set(map(key, experts))) == 100
    assert len(paired) == len(set(map(key, paired))) == len(timing) == 20
    by_key = {key(r): r for r in experts + paired}
    for task in ("rgb", "size"):
        expert = [by_key[task, e, "expert"] for e in range(50)]
        print(
            task,
            "expert",
            len(expert),
            "frames",
            sum(int(r["frames"]) for r in expert),
            "exact XYZ",
            sum(int(r["exact"]) for r in expert),
            "first",
            dict(Counter(r["first_phase"] for r in expert)),
            "clearance mm",
            stats(expert, "first_low_mm"),
            "first table",
            sum(int(r["first_table"]) for r in expert),
            "final table",
            sum(int(r["end_table"]) for r in expert),
            "final score",
            sum(int(r["end_score"]) for r in expert),
        )
        for e in range(5):
            a, b = by_key[task, e, "round"], by_key[task, e, "open"]
            for k in a:
                if k.startswith("pre_"):
                    assert a[k] == b[k]
                    if k in expert[e]:
                        assert expert[e][k] == a[k]
            for r in a, b:
                t = timing[key(r)]
                assert r["frames"] == r["exact"]
                assert r["pre_score"] == "0" and r["first_phase"] == "command"
                assert r["eval_success"] == r["action_score"] == r["end_score"] == "1"
                assert r["action_step"] == r["first_step"]
                assert int(r["end_step"]) - int(r["action_step"]) == 250
                dt = int(r["action_step"]) - int(r["pre_step"])
                assert dt == int(t["observed_ticks"])
                assert r["action_table"] == "0" and float(r["action_low_mm"]) > 60
                if r["mode"] == "round":
                    assert t["left_result"] == t["right_result"] == "ok"
                    assert 0 < float(t["max_delta_rad"]) <= 5e-5
                    assert float(r["action_grip_target"]) == 1.0
                    assert dt in (2, 3) and float(r["action_drive"]) == dt / 10
                    assert fingers(r, "action") and fingers(r, "end")
                    assert float(r["end_low_mm"]) > 80 and r["end_table"] == "0"
                else:
                    assert t["left_result"] == t["right_result"] == "empty"
                    assert t["left_steps"] == t["right_steps"] == "50"
                    assert dt == 41 and float(r["action_drive"]) == 0.82
                    assert r["end_table"] == "1" and not fingers(r, "end")
    trajectories = read("trajectory")
    assert len(trajectories) == len(set(map(key, trajectories))) == 4
    branch = {key(r): r for r in trajectories}
    renewed = read("renew")
    assert len(renewed) == 2
    assert set(map(key, renewed)) == {("rgb", 0, "round"), ("size", 0, "round")}
    for r in renewed:
        reference = branch[key(r)]
        assert all(r[k] == reference[k] for k in reference if not k.startswith("end_"))
        assert int(r["end_step"]) - int(r["action_step"]) == 250
        assert r["end_phase"] == "renew" and float(r["end_drive"]) == 1.0
        assert r["end_contacts"] == "T" and r["end_table"] == r["end_score"] == "1"
        assert abs(float(r["end_low_mm"])) < 0.01
        print("renew", r["task"], "drive", r["end_drive"], "end contacts", r["end_contacts"])
    for task in ("rgb", "size"):
        a, b = branch[task, 0, "round"], branch[task, 0, "open"]
        for k in a:
            if k.startswith("pre_"):
                assert a[k] == b[k]
        for r in a, b:
            assert r["prefix"] == by_key[task, 0, "round"]["frames"]
            assert (
                r["pre_score"] == "0"
                and r["eval_success"] == r["action_score"] == r["end_score"] == "1"
            )
            assert int(r["end_step"]) - int(r["action_step"]) == 250
            dt = int(r["action_step"]) - int(r["pre_step"])
            if r["mode"] == "round":
                assert dt == 3 and float(r["action_drive"]) == 0.3
                assert float(r["action_grip_target"]) == 1
                assert fingers(r, "action") and fingers(r, "end")
                assert r["end_table"] == "0" and float(r["end_low_mm"]) > 80
            else:
                assert dt == 41 and float(r["action_drive"]) == 0.82
                assert r["end_table"] == "1" and not fingers(r, "end")
            print(
                task,
                r["mode"],
                "actions",
                int(r["prefix"]) + 1,
                "ticks",
                dt,
                "drive",
                r["action_drive"],
                "entry mm",
                r["action_low_mm"],
                "1 s later mm",
                r["end_low_mm"],
                "contacts",
                r["end_contacts"],
            )
    for mode in ("round", "open"):
        rows = [r for r in paired if r["mode"] == mode]
        print(
            mode,
            "prefix frames",
            sum(int(r["frames"]) for r in rows),
            "drive",
            dict(Counter(r["action_drive"] for r in rows)),
            "entry mm",
            stats(rows, "action_low_mm"),
            "1 s later mm",
            stats(rows, "end_low_mm"),
            "table",
            sum(int(r["end_table"]) for r in rows),
            "both fingertips",
            sum(fingers(r, "end") for r in rows),
        )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O to verify assertions")
    verify()
