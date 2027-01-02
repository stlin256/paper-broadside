"""Replay only recorded answers with fixed MINT sources; never run recorded tool code.
Python 3.12, NumPy and SymPy. Optional --notebook uses pandas and statsmodels. Run from a clean checkout with python3 -IB.
No network. Outputs contain only indices and derived numerical measurements.
"""

import argparse
import contextlib
import csv
import hashlib
import json
import logging
import os
import re
import sys
import zipfile
from pathlib import Path
from types import ModuleType

HERE = Path(__file__).resolve().parent
SUPPLEMENT = "38b1e76e430a0c93a93bb0a0cec5786858e260853f055d1563401f335bc63896"
HASHES = {
    "inputs.sha256": "9c424cef04b40ed6daf38c3f663abfe947b9bc7f4304f566ac213b150ff741c0",
    "iclr.sha256": "effeea4fb227beb85ece7680e71cce1487b98e7e62345a8f90612ccf07ad311c",
}
AUTHOR = "cc5febafb9a76efa16461ddd851edd19fd21eeb4dbf7533c7e10e19110ab6084"
MMLU = "/reasoning/mmlu/results.jsonl"
TASKS = [
    "reasoning/theoremqa",
    "reasoning/gsm8k",
    "reasoning/hotpotqa",
    "reasoning/math",
    "decision_making/alfworld",
    "code_generation/humaneval",
    "code_generation/mbpp",
]
SIZES = [49, 48, 43, 100, 134, 45, 91]
FIELDS = "run,item,turns,tries,log,old,new,open,kind,also_ref,marks,leading,exact,empty,error,tools,parsed_tools,closed_tags,letter_hit,segments".split(
    ","
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def files(name):
    raw = (HERE / name).read_bytes()
    if sha(raw) != HASHES[name]:
        raise ValueError("Check the evidence manifests and original line endings.")
    return {p: h for h, p in (line.split("  ", 1) for line in raw.decode().splitlines())}


def verify(root, sup):
    """Verify all executable inputs before loading the pinned upstream modules."""
    sources = files("inputs.sha256")
    conference = files("iclr.sha256")
    if sha(sup.read_bytes()) != SUPPLEMENT:
        raise ValueError("Unexpected conference ZIP.")
    with zipfile.ZipFile(sup) as z:
        for path, h in conference.items():
            if sha(z.read(path)) != h:
                raise ValueError("Unexpected member: " + path)
    code = {}
    for path, h in sources.items():
        p = root / path
        if p.is_symlink() or not p.resolve().is_relative_to(root):
            raise ValueError("Use an ordinary checkout.")
        data = p.read_bytes()
        if sha(data) != h:
            raise ValueError("Unexpected input: " + path)
        if path.endswith(".py"):
            code[path] = data
    key = "data/processed/mmlu/test_prompts.json"
    assert sources[key] == conference[key]
    return code, sources, conference


class NoExecution:
    """Keep the step counter. Never call a tool or interpret a recorded command."""

    def __init__(self, **kwargs):
        pass

    def __call__(self, ignored):
        return ""


def load(root, code, author):
    # Do not initialize unrelated model clients, the agent registry or simulators.
    def module(key, filename=None, *, package=False, change=False):
        m = ModuleType(key)
        if package:
            m.__path__ = []
        m.__package__ = key if package else key.rpartition(".")[0]
        sys.modules[key] = m
        if "." in key:
            parent, attr = key.rsplit(".", 1)
            setattr(sys.modules[parent], attr, m)
        if filename:
            m.__file__ = str(root / filename)
            src = code[filename]
            if change == "author":
                src = author
            elif change:
                # Apply the upstream 8eda598 hunk alone to the main version.
                # Remove else, then move the fallback after the loop.
                lines = src.splitlines(keepends=True)
                assert lines[74].strip() == b"else:" and lines[76].strip() == b"return solution"
                lines[74] = b""
                for i in (75, 76):
                    assert lines[i].startswith(b"                ")
                    lines[i] = lines[i][8:]
                src = b"".join(lines)
                print("single-edit SHA256", sha(src))
                if author is not None:
                    cut = b"class MultipleChoiceTask("
                    assert src.split(cut)[1] == author.split(cut)[1]
            # Only code from the fixed, verified source files above.
            exec(compile(src, filename, "exec"), m.__dict__)
        return m

    module("mint", package=True)
    for p in ("tasks", "agents", "envs"):
        module("mint." + p, package=True)
    module("mint.utils", "mint/utils/__init__.py", package=True)
    module("mint.utils.exception", "mint/utils/exception.py")
    module("mint.prompt", "mint/prompt/__init__.py", package=True)
    module("mint.tools", package=True)
    module("mint.tools.base", "mint/tools/base.py")
    module("mint.tools", "mint/tools/__init__.py", package=True)
    module("mint.tools.python_tool").PythonREPL = NoExecution
    dat = module("mint.datatypes", "mint/datatypes.py")
    task = module("mint.tasks.base", "mint/tasks/base.py")
    sys.modules["mint.tasks"].Task = task.Task
    module("mint.envs.base", "mint/envs/base.py")
    agent = module("mint.agents.base", "mint/agents/base.py").LMAgent({})
    env = module("mint.envs.general_env", "mint/envs/general_env.py").GeneralEnv
    before = module("mint.tasks.reasoning", "mint/tasks/reasoning.py").MultipleChoiceTask
    after = module(
        "mint.tasks.test_variant", "mint/tasks/reasoning.py", change=True
    ).MultipleChoiceTask
    other = None
    if author is not None:
        other = module(
            "mint.tasks.upstream_eval", "mint/tasks/reasoning.py", change="author"
        ).MultipleChoiceTask
    return before, after, env, agent, dat.Action, other


def environment(cls, t, k, cap):
    # Tool use is inert; the loaded feedback field prevents any live feedback calls.
    feedback = dict(pseudo_human_feedback="None", feedback_agent_config={})
    cfg = dict(max_steps=k, max_propose_solution=cap, count_down=True, use_tools=True)
    obj = cls(t, [], feedback, cfg)
    obj.reset()
    return obj


def controls(mods):
    before, after, env, agent, _, other = mods
    prompt = "Options: A ) Pear , B ) Dog , C ) Cat , D ) Fox"
    results = []
    for k, proposals, s, expected in [
        (1, 1, "A) Pear", (1, 1)),
        (1, 1, "B) Dog", (0, 0)),
        (1, 1, "C) Cat", (1, 0)),
        (1, 1, "C) Cot", (0, 0)),
        (1, 1, "Cat", (1, 1)),
        (1, 1, "C) Cat A) Pear", (1, 1)),
        (1, 1, "Pear (x)", (1, 0)),
        (5, 2, "C) Cat", (1, 0)),
    ]:
        flags = []
        for klass in (before, after, other) if other else (before, after):
            options = prompt.replace("Pear", "Pear (x)") if s == "Pear (x)" else prompt
            t = klass(0, options, "A")
            o = environment(env, t, k, proposals)
            action = agent.lm_output_to_action("<solution>" + s + "</solution>")
            state = o.step(action, loaded={"feedback": ""})
            flags.append(int(state.success))
            if k == 5:
                assert state.finished == state.success
                if not state.finished:
                    second = agent.lm_output_to_action("<solution>A) Pear</solution>")
                    assert o.step(second, loaded={"feedback": ""}).success
        assert tuple(flags[:2]) == expected and flags[-1] == flags[1]
        results.append(tuple(flags))
    return results


def actions(history, agent, action_cls, error):
    # A user turn with no assistant content before the next observation
    # represents an empty action. An error action consumes no counter.
    assert history[0]["role"] == "user"
    pending = None
    for msg in history[1:]:
        if msg["role"] == "assistant":
            assert pending is None
            pending = msg["content"]
        else:
            assert msg["role"] == "user"
            yield agent.lm_output_to_action(pending or "")
            pending = None
    if error:
        assert pending is None
        yield action_cls("", True, "archived error")
    else:
        yield agent.lm_output_to_action(pending or "")


def replay(t, env, moves, k, cap):
    o = environment(env, t, k, cap)
    final = None
    for move in moves:
        assert not o.state.finished
        state = o.step(move, loaded={"feedback": ""})
        if state.success:
            final = o.parse_action(move)["answer"]
    return state, final


def classify(t, changed, text, move):
    # Separate clear option matches from incidental symbols in free text.
    ref = t.reference
    choice = changed.extract_answer(text)
    s = text.lower().strip()
    hits = re.findall(r"([a-z]) ?\)", s)
    also = int(ref in hits)
    leading = int(bool(re.match(r"^[a-d] ?\)", s)))
    parts = t.prompt.split("Options: ")[-1].split(" , ")
    assert len(parts) == 4
    full = {}
    for part in parts:
        a, b = part.split(")", 1)
        full[a.strip().lower()] = b.strip().lower()
    assert set(full) == set("abcd")
    exact = 0
    if (
        choice in ("b", "c", "d")
        and leading
        and len(hits) == 1
        and move.value.count("<solution>") == 1
    ):
        tail = s.split(")", 1)[1].strip()
        exact = int(tail == full[choice] and list(full.values()).count(tail) == 1)
        kind = 1 if exact else 2
        assert choice != ref
    elif choice in ("b", "c", "d"):
        kind = 3
    else:
        kind = 4
    return kind, also, len(hits), leading, exact


def load_tasks(klass, file):
    tasks, size = klass.load_tasks(str(file))
    items = {x.task_id: x for x in tasks}
    assert size == 76 and sorted(items) == list(range(76))
    return items


def run_one(mods, tasks, raw, index, k, cap):
    _, _, env, agent, action_cls, other = mods
    seen = set()
    for line in raw.splitlines():
        obj = json.loads(line)
        t, s = obj["task"], obj["state"]
        i = t["task_id"]
        assert i not in seen
        seen.add(i)
        original, variant = [bank[i] for bank in tasks[:2]]
        assert t == original.to_dict() == variant.to_dict()
        error = s["terminate_reason"] == "error"
        moves = list(actions(s["history"], agent, action_cls, error))
        a, answer = replay(original, env, moves, k, cap)
        b, _ = replay(variant, env, moves, k, cap)
        if other:
            assert t == tasks[2][i].to_dict()
            c, _ = replay(tasks[2][i], env, moves, k, cap)
            assert c.agent_action_count == b.agent_action_count
            assert (c.success, c.finished, c.terminate_reason) == (
                b.success,
                b.finished,
                b.terminate_reason,
            )
        counts = s["agent_action_count"]
        # Tool recognition and invalid-action counters can disagree even when
        # both the number of turns and number of solutions match the archive.
        assert a.agent_action_count == b.agent_action_count
        assert a.agent_action_count["propose_solution"] == counts["propose_solution"]
        assert sum(a.agent_action_count.values()) == sum(counts.values())
        assert a.success == s["success"] and a.finished == s["finished"]
        assert a.terminate_reason == s["terminate_reason"]
        attempts = counts["propose_solution"]
        steps = sum(counts.values())
        assert steps <= k and attempts <= cap
        again = int(not b.finished)
        assert again == int(a.success and not b.success and attempts < cap and steps < k)
        flags = (0, 0, 0, 0, 0)
        if a.success and not b.success:
            flags = classify(original, variant, answer, moves[-1])
        if not a.success and b.success:
            flags = (5, 0, 0, 0, 0)
        empty = sum(not act.value and not act.error for act in moves)
        # Reconstruct the earlier submission's proxy for an attempt (a pair of
        # closed tags). An opening tag already consumes a try in GeneralEnv.
        pairs = [
            len(re.findall(r"<solution>(.*?)</solution>", move.value, re.DOTALL)) for move in moves
        ]
        closed = sum(v > 0 for v in pairs)
        substring = int(
            a.success and not b.success and original.reference in original.extract_answer(answer)
        )
        yield [
            index,
            i,
            steps,
            attempts,
            int(s["success"]),
            int(a.success),
            int(b.success),
            again,
            *flags,
            empty,
            int(error),
            counts["use_tool"],
            a.agent_action_count["use_tool"],
            closed,
            substring,
            pairs[-1],
        ]
    assert seen == set(range(76))


def run_dataset(mods, tasks, manifest, read, notebook=None):
    runs = sorted(p[: -len(MMLU)] for p in manifest if p.endswith(MMLU))
    episodes, remaining = [], []
    for index, run in enumerate(runs, 1):
        k, cap = map(int, re.fullmatch(r"max(\d+)_p(\d+)\+tool\+cd", run.split("/")[-1]).groups())
        raw = read(run + MMLU)
        group = sorted(run_one(mods, tasks, raw, index, k, cap))
        episodes.extend(group)
        if notebook:
            notebook.add(index, run + MMLU, raw, group)
        others = []
        for name, size in zip(TASKS, SIZES):
            p = run + "/" + name + "/results.jsonl"
            if p not in manifest:
                others.append([])
                continue
            ids, outcomes = set(), []
            raw = read(p)
            if notebook:
                notebook.add(index, p, raw, None)
            for line in raw.splitlines():
                record = json.loads(line)
                ids.add(record["task"]["task_id"])
                ok = record["state"]["success"]
                assert isinstance(ok, bool)
                outcomes.append(int(ok))
            assert len(ids) == len(outcomes) == size
            others.append(outcomes)
        remaining.append(others)
    return episodes, remaining


class Notebook:
    """Call six upstream functions on verified records without running the notebook UI."""

    def __init__(self, root, manifest):
        import ast
        from collections import Counter

        import pandas as pd
        import statsmodels.formula.api as sm

        path = "scripts/notebook/analyze_outputs.ipynb"
        raw = (root / path).read_bytes()
        if sha(raw) != manifest[path]:
            raise ValueError("Unexpected notebook.")
        cells = json.loads(raw)["cells"]
        ns = {
            "all_results": None,
            "pd": pd,
            "re": re,
            "Counter": Counter,
            "sm": sm,
            "DATA_DIR": "data/outputs",
        }
        for cell, requested in (
            (1, {"parse_filepath", "get_stats", "rename_model"}),
            (5, {"generate_table", "get_interaction_turns", "run_regression_on_row"}),
        ):
            src = "".join(cells[cell]["source"])
            functions = {n.name: n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef)}
            for name in sorted(requested):
                block = ast.get_source_segment(src, functions[name])
                exec(compile(block, path + "#" + str(cell), "exec"), ns)
        self.ns = ns
        self.rows = []
        self.keys = {}
        self.pd = pd
        self.web = {}
        for feedback in ("without", "with"):
            fname = f"website/data/sr_{feedback}_feedback.json"
            raw = (root / fname).read_bytes()
            if sha(raw) != manifest[fname]:
                raise ValueError("Unexpected website data.")
            for col, items in json.loads(raw).items():
                for name, val in items:
                    self.web[feedback, name.split(" (")[0], col] = val

    def add(self, index, path, raw, group):
        meta = self.ns["parse_filepath"](path)
        for key in ("agent_model_name", "feedback_model_name"):
            meta[key] = self.ns["rename_model"](meta[key])
        self.keys[index] = tuple(
            meta[k]
            for k in ("agent_model_name", "exp_setting", "feedback_setting", "feedback_model_name")
        )
        for line in raw.splitlines():
            stats = self.ns["get_stats"](json.loads(line))
            old = int(stats["success"])
            after = old
            if group is not None:
                row = group[stats["task_id"]]
                assert row[1] == stats["task_id"] and row[4] == old
                after = row[6]
            self.rows.append(
                dict(
                    run=index,
                    **meta,
                    old=old,
                    new=after,
                    n_turns=stats["n_turns"],
                    agent_action_count=stats["agent_action_count"],
                )
            )

    def write(self, path):
        df = self.pd.DataFrame(self.rows)
        counts = df.groupby(["run", "task_type"]).size().unstack().fillna(0)
        assert list(counts.columns) == ["code_generation", "decision_making", "reasoning"]
        ok = counts.index[(counts == [136, 134, 316]).all(axis=1)]
        df = df[df.run.isin(ok)]
        assert len(df) == 586 * len(ok)
        records = []
        groups = {}
        for i in ok:
            who, k, c, f = self.keys[i]
            selected = groups.setdefault((k, c, f), {})
            assert who not in selected
            selected[who] = i
        cols = ["reasoning", "decision_making", "code_generation", "avg_micro"]
        for version, field in enumerate(("old", "new")):
            frame = df.assign(success=df[field])
            regression = {}
            turns = self.ns["get_interaction_turns"](all_results=frame)
            prof = turns[turns.task_type == "avg_micro"].pivot(
                index="agent_model_name", columns="n_turns", values="success_rate"
            )
            for model, row in prof.dropna().iterrows():
                fit = self.ns["run_regression_on_row"](row)
                regression[model] = (fit["x"], fit["rsquared"])
            for (k, c, f), index in groups.items():
                # Avoid interpolating file names into query expressions.
                subset = frame[frame.run.isin(list(index.values()))]
                rates = self.ns["generate_table"]("run > 0", all_results=subset)
                assert set(index) == set(rates.index)
                for model, i in index.items():
                    rates4 = [float(rates.at[model, col]) for col in cols]
                    site = [-1.0] * 4
                    slope, rsq = -99.0, -99.0
                    if (k, c, f) == ("max5_p2+tool+cd", "None", "None"):
                        site = [self.web.get(("without", model, col), -1.0) for col in cols]
                        slope, rsq = regression.get(model, (-99.0, -99.0))
                    if (k, c, f) == ("max5_p2+tool+cd", "PHF=no_GT-textual", "gpt-4-0613"):
                        site = [self.web.get(("with", model, col), -1.0) for col in cols]
                    records.append([i, version, *rates4, *site, f"{slope:.10f}", f"{rsq:.10f}"])
        with path.open("w", encoding="utf-8", newline="") as dest:
            w = csv.writer(dest, lineterminator="\n")
            w.writerow(
                "run,version,reason,decision,code,micro,web_reason,web_decision,web_code,web_micro,slope,r2".split(
                    ","
                )
            )
            w.writerows(sorted(records))
        print("notebook complete configurations", len(ok))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("checkout", type=Path)
    parser.add_argument("supplement", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--author", type=Path, help="also run original 8eda598 reasoning.py")
    parser.add_argument(
        "--notebook", action="store_true", help="also test upstream aggregation functions"
    )
    args = parser.parse_args()
    if not __debug__:
        sys.exit("Assertions are required.")
    if args.out.exists() and any(args.out.iterdir()):
        sys.exit("Use an empty output directory.")
    root = args.checkout.resolve()
    code, repo, iclr = verify(root, args.supplement)
    logging.disable(logging.CRITICAL)
    author = args.author.read_bytes() if args.author else None
    if author is not None and sha(author) != AUTHOR:
        raise ValueError("Use exactly the upstream 8eda598 file.")
    mods = load(root, code, author)
    tasks = [
        load_tasks(k, root / "data/processed/mmlu/test_prompts.json")
        for k in (*mods[:2], mods[-1])
        if k
    ]
    args.out.mkdir(parents=True, exist_ok=True)
    with open(os.devnull, "w") as quiet, zipfile.ZipFile(args.supplement) as z:
        with contextlib.redirect_stdout(quiet):
            toy = controls(mods)
        print("controls", toy)
        for name, manifest, read in [
            ("repo", repo, lambda f: (root / f).read_bytes()),
            ("iclr", iclr, z.read),
        ]:
            nb = Notebook(root, repo) if args.notebook else None
            with contextlib.redirect_stdout(quiet):
                measured, rest = run_dataset(mods, tasks, manifest, read, nb)
            if nb:
                nb.write(args.out / (name + "_nb.csv"))
            with (args.out / (name + ".csv")).open("w", encoding="utf-8", newline="") as f:
                w = csv.writer(f, lineterminator="\n")
                w.writerow(FIELDS)
                w.writerows(measured)
            (args.out / (name + "_other.json")).write_text(
                json.dumps(rest, separators=(",", ":")) + "\n"
            )
            if author is not None:
                print("upstream eval branch matches main plus one hunk", len(measured))
            print(
                "counter differences",
                sum(r[15] != r[16] for r in measured),
                "changed in those",
                sum(r[15] != r[16] and r[5] != r[6] for r in measured),
            )
            print(
                name,
                len(rest),
                len(measured),
                "old new retry",
                *(sum(r[k] for r in measured) for k in [5, 6, 7]),
            )


if __name__ == "__main__":
    main()
