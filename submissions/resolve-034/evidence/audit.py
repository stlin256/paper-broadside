"""ALFRED Table 3 validation columns. Arithmetic witnesses and a local exception probe."""

import ast
from collections import Counter
from contextlib import redirect_stdout, redirect_stderr
from fractions import Fraction
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from queue import Queue
import sys

PINS = {
    "eval_2020.py": "753f83e8882850bd2b30ed1a5ea642aad6b392e3a137d8c261cac298fb0da4c5",
    "original_oct21.json": "c27918c1f64f58d047cb2a26d477dfdb8935bacde3504ec1ce9cb52cd2c72c83",
}
# Validation only, Table 3 in arXiv 1912.01734v2. Task and Goal-Cond, tenths of a percent.
PRINT = {
    "valid_seen": [(0, 59), (0, 57), (1, 65), (23, 94), (24, 94), (21, 87), (21, 96), (37, 100)],
    "valid_unseen": [(0, 65), (0, 68), (0, 68), (0, 70), (1, 68), (0, 69), (0, 66), (0, 69)],
}
BASE = {
    "pick_and_place_simple": 1,
    "pick_two_obj_and_place": 2,
    "look_at_obj_in_light": 2,
    "pick_and_place_with_movable_recep": 3,
    "pick_clean_then_place_in_recep": 3,
    "pick_heat_then_place_in_recep": 3,
    "pick_cool_then_place_in_recep": 3,
}


def read(root, name):
    data = (root / name).read_bytes()
    if sha256(data).hexdigest() != PINS[name]:
        raise ValueError(name)
    return data


def conditions(entry):
    action, obj, *_ = entry["task"].split("/")[0].split("-")
    extra = 2 if action == "pick_two_obj_and_place" else 1
    return BASE[action] + extra * obj.endswith("Sliced")


def record(c, d):
    return dict(
        completed_postconditions=c,
        total_postconditions=d,
        path_len_weight=1,
        path_weighted_success_spl=int(c == d),
        path_weighted_postcondition_spl=c / d,
    )


def evaluator(data):
    # Use only the two hash-pinned methods previously inspected. No simulator or model imports.
    source = next(
        x for x in ast.parse(data).body if isinstance(x, ast.ClassDef) and x.name == "EvalTask"
    )
    methods = [
        x
        for x in source.body
        if isinstance(x, ast.FunctionDef) and x.name in {"run", "get_metrics"}
    ]
    assert len(methods) == 2

    class StubEnv:
        def stop(self):
            pass

    namespace = {"ThorEnv": StubEnv}
    exec(compile(ast.Module(body=methods, type_ignores=[]), "eval_2020.py", "exec"), namespace)

    def mock(cls, env, model, idx, resnet, data, args, lock, successes, failures, results):
        c, d = data["counts"]
        (successes if c == d else failures).append(record(c, d))
        results.update(cls.get_metrics(successes, failures))

    return type(
        "Probe",
        (),
        dict(
            run=namespace["run"], get_metrics=namespace["get_metrics"], evaluate=classmethod(mock)
        ),
    )


def exception_test(cls, omit):
    class Loader:
        def load_task_json(self, task):
            if omit and task["repeat_idx"] == 1:
                raise ValueError("deliberate load error")
            return task

    q, results, yes, no = Queue(), {}, [], []
    for i, counts in enumerate([(2, 2), (0, 1), (1, 3)]):
        q.put(dict(repeat_idx=i, root=str(i), counts=counts))
    with redirect_stdout(StringIO()), redirect_stderr(StringIO()) as err:
        cls.run(Loader(), None, q, None, None, yes, no, results)
    assert ("deliberate load error" in err.getvalue()) == omit and q.empty()
    s = results["success"]
    g = results["postcondition_success"]
    assert (
        s["num_successes"],
        s["num_evals"],
        g["completed_postconditions"],
        g["total_postconditions"],
    ) == (1, 3 - int(omit), 3, 6 - int(omit))
    return {"task": s, "goal_condition": g}


def fits(a, b, value):
    # Strictly inside the printed interval; tie-breaking is immaterial.
    return 2 * abs(1000 * a - b * value) < b


def candidates(cap, sr, gc):
    # s full successes on d=2, x partial on d=2, y partial on d=3; all others zero.
    n, d = sum(cap.values()), sum(j * k for j, k in cap.items())
    for s in range(cap[2] + 1):
        if not all(fits(s, n - k, sr) for k in (0, 1)):
            continue
        for c in range(2 * s, d + 1):
            if not all(fits(c, d - k, gc) for k in (0, 1)):
                continue
            for x in range(cap[2] - s + 1):
                y = c - 2 * s - x
                if 0 <= y <= cap[3] and all(
                    fits(6 * s + 3 * x + 2 * y, 6 * (n - k), gc) for k in (0, 1)
                ):
                    yield s, x, y


def replay(cls, cap, sr, gc, triple, k):
    s, x, y = triple
    # One missing d=1 episode vs the same episode present as a failure.
    pairs = (
        [(2, 2)] * s
        + [(1, 2)] * x
        + [(1, 3)] * y
        + [(0, 1)] * (cap[1] - k)
        + [(0, 2)] * (cap[2] - s - x)
        + [(0, 3)] * (cap[3] - y)
        + [(0, 4)] * cap[4]
    )
    assert Counter(b for a, b in pairs) == cap - Counter({1: k})
    rows = [record(a, b) for a, b in pairs]
    result = cls.get_metrics(rows[:s], rows[s:])
    episode = sum(Fraction(a, b) for a, b in pairs) / len(rows)
    pooled = Fraction(sum(a for a, b in pairs), sum(b for a, b in pairs))
    assert result["postcondition_success"]["postcondition_success_rate"] == float(pooled)
    assert result["success"]["success_rate"] == s / len(rows)
    assert fits(s, len(rows), sr)
    for value in (episode, pooled):
        assert fits(value.numerator, value.denominator, gc)
    return [round(float(v) * 100, 6) for v in (Fraction(s, len(rows)), episode, pooled)]


def main(root):
    cls = evaluator(read(root, "eval_2020.py"))
    splits = json.loads(read(root, "original_oct21.json"))
    out = {
        "load_error": exception_test(cls, True),
        "record_failure": exception_test(cls, False),
        "columns_percent": ["Task", "episode_mean", "pooled_conditions"],
    }
    for part, targets in PRINT.items():
        rows = splits[part]
        assert len({(x["task"], x["repeat_idx"]) for x in rows}) == len(rows)
        cap = Counter(map(conditions, rows))
        assert set(cap) == {1, 2, 3, 4}
        witnesses = []
        for i, (sr, gc) in enumerate(targets, 1):
            options = list(candidates(cap, sr, gc))
            assert options
            a = options[0]
            witnesses.append(
                dict(
                    row=i,
                    s_x_y=a,
                    complete=replay(cls, cap, sr, gc, a, 0),
                    one_omitted=replay(cls, cap, sr, gc, a, 1),
                )
            )
        out[part] = dict(
            episodes=len(rows), counts_by_d=dict(sorted(cap.items())), examples=witnesses
        )
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Do not disable assertions")
    main(Path(sys.argv[1]))
