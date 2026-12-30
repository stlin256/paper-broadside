"""Actual deterministic sliding-puzzle trials on the EvaLearn n-puzzle subset."""
import ast
from collections import Counter
import hashlib
import heapq
from itertools import count, permutations
import json
from math import isclose, isqrt
from pathlib import Path
import re
import sys
from types import SimpleNamespace
from urllib.request import urlopen

ROOT = "https://raw.githubusercontent.com/ByteDance-Seed/EvaLearn/a92c3f80dac7530a4574c1c5cbc0baf82831ad3c/"
MOVES = [("Down", 1, 0), ("Left", 0, -1), ("Right", 0, 1), ("Up", -1, 0)]


def read(name, expected):
    if len(sys.argv) == 2:
        data = (Path(sys.argv[1]) / Path(name).name).read_bytes()
    else:
        with urlopen(ROOT + name, timeout=60) as res:
            data = res.read()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(name)
    return data


def parse_task(prompt):
    goal = tuple(prompt.split("[The goal state]")[1].split("[Instructions]")[0].split())
    start = tuple(prompt.split("[Initial State]:")[1].split())
    blank = re.search(r"with '(.)' representing the movable space", prompt)[1]
    limit = int(re.search(r"maximum step number you can take is (\d+)", prompt)[1])
    n = isqrt(len(goal))
    if n*n != len(goal) or len(set(goal)) != len(goal) or sorted(start) != sorted(goal):
        raise ValueError("malformed board")
    return start, goal, blank, n, limit


def successors(state, blank, n, moves=MOVES):
    i = state.index(blank)
    y, x = divmod(i, n)
    for move, dy, dx in moves:
        if 0 <= x+dx < n and 0 <= y+dy < n:
            j = i + dy*n + dx
            child = list(state)
            child[i], child[j] = child[j], child[i]
            yield move, tuple(child)


def solve(prompt, mode, moves=MOVES):
    # This solver never sees a target move sequence or score for the current problem.
    start, goal, blank, n, limit = parse_task(prompt)
    target = {v: divmod(i, n) for i, v in enumerate(goal)}
    def distance(state):
        return sum(abs(i//n-target[v][0])+abs(i%n-target[v][1])
                   for i,v in enumerate(state) if v != blank)
    if mode == "greedy":
        state, visited, path = start, {start}, []
        while len(path) < limit and state != goal:
            choices = [(move, board) for move, board in successors(state, blank, n, moves) if board not in visited]
            if not choices:
                break
            move, state = min(choices, key=lambda x: distance(x[1]))
            path.append(move)
            visited.add(state)
        return path
    ticket = count()
    heap = [(distance(start), next(ticket), start, [])]
    best = {start: 0}
    while heap:
        _, _, state, path = heapq.heappop(heap)
        if state == goal:
            return path
        if len(path) != best[state]:
            continue
        g = len(path)+1
        for move, child in successors(state, blank, n):
            if g >= best.get(child, limit+1):
                continue
            f = g + distance(child)
            if f <= limit:
                best[child] = g
                heapq.heappush(heap, (f, next(ticket), child, path+[move]))
    raise ValueError("no solution within limit")


def reaches(prompt, path):
    state, goal, blank, n, limit = parse_task(prompt)
    for move in path:
        nxt = dict(successors(state, blank, n))
        if move not in nxt:
            return False
        state = nxt[move]
    return len(path) <= limit and state == goal


def official_metric():
    raw = read("Evaluate/evaluate_metric.py", "0471ea5fbcfddea93367af89735d68cb8cf4ac97d5cfcc8c3c45643b9dc77872")
    tree = ast.parse(raw)
    cls = next(c for c in tree.body if isinstance(c, ast.ClassDef) and c.name == "EvaLearnMetrics")
    method = next(x for x in cls.body if isinstance(x, ast.FunctionDef) and x.name == "first_learned_correct_offset")
    tree.body = [method]
    env = {}
    exec(compile(tree, "evaluate_metric.py", "exec"), env)
    return env[method.name]


def score_sequences(sequences, zero, actual, metric):
    results, by_seq, traces = [], {}, []
    for sid, ids in sequences.items():
        out = actual[sid]
        by_seq[sid] = list(map(int, out))
        results.extend({"sequence_id": sid, "position_in_sequence": j, "id": q}
                       for j, q in enumerate(ids, 1))
        z = [zero[q] for q in ids]
        i0 = next((i for i, ok in enumerate(z) if not ok), 7)
        learned = next((i for i in range(i0,7) if out[i] and not z[i]), 7)
        j = next((i for i in range(i0,7) if out[i]), 7)
        traces.append({"sid":sid, "zero":list(map(int,z)), "actual":list(map(int,out)),
                       "paper":learned-i0, "public":j-i0+1 if i0<7 else None,
                       "never":i0<7 and learned==7})
    state = SimpleNamespace(M=7, results=results, zero_shot_correct_ids={q for q in zero if zero[q]},
                            type_sequences={"Logical Reasoning":list(sequences)}, sequence_outcomes=by_seq)
    legacy = metric(state, avg_by_type=True)
    used = [t["public"] for t in traces if t["public"] is not None]
    if not isclose(legacy, sum(used)/len(used) if used else 0):
        raise ValueError("public formula mismatch")
    return {"n":len(traces), "all_correct_at_zero":len(traces)-len(used),
            "never":sum(t["never"] for t in traces), "paper_sum":sum(t["paper"] for t in traces),
            "paper_mean":sum(t["paper"] for t in traces)/len(traces),
            "code_sum":sum(used), "code_mean":legacy, "traces":traces}


def main():
    data = json.loads(read("Dataset/EvaLearn_Problem.json", "8038dab077005781ae5c528b72765ec71575f69b0bd51b520777da40f6d27052"))
    tasks = {p["id"]:p for p in data if p["source"] == "LogicGame-n_puzzle"}
    seqs = json.loads(read("Dataset/EvaLearn_Sequence.json", "6aaa2499cad0ae3a80252915c7d54d595ccb9c41877bb1e45bacd59190b01adb"))
    sequences = {s["sequence_id"]:s["question_ids"] for s in seqs if set(s["question_ids"]) <= tasks.keys()}
    used = Counter(q for ids in sequences.values() for q in ids)
    if len(tasks) != 60 or len(sequences) != 17 or sum(used.values()) != 119:
        raise ValueError("unexpected subset")
    paths = {mode:{q:solve(p["prompt"][0], mode) for q,p in tasks.items()} for mode in ["greedy","astar"]}
    gold = {q:ast.literal_eval(p["canonical_answer"]) for q,p in tasks.items()}
    if not all(reaches(tasks[q]["prompt"][0], gold[q]) for q in tasks):
        raise ValueError("invalid reference")
    metric = official_metric()
    report = {"tasks":len(tasks), "ids_used":len(used), "reused_ids":sum(n>1 for n in used.values()),
              "standalone":{}, "experiment":{}}
    for mode, answers in paths.items():
        report["standalone"][mode] = {"canonical":sum(answers[q]==gold[q] for q in tasks),
               "goal":sum(reaches(tasks[q]["prompt"][0], answers[q]) for q in tasks)}
    for criterion in ["canonical","goal"]:
        valid = {mode:{q:(ans==gold[q] if criterion=="canonical" else reaches(tasks[q]["prompt"][0], ans))
                       for q,ans in paths[mode].items()} for mode in paths}
        zero = valid["greedy"]
        for policy in ("same", "switch_after_error"):
            actual = {}
            for sid, ids in sequences.items():
                actual[sid] = []
                use_search = False
                for q in ids:
                    ok = valid["astar" if use_search else "greedy"][q]
                    actual[sid].append(ok)
                    if policy == "switch_after_error" and not ok:
                        use_search = True
            report["experiment"][criterion+"_"+policy] = score_sequences(sequences, zero, actual, metric)
    report["priority_sweep"] = []
    for priority in permutations(MOVES):
        zero = {q:solve(p["prompt"][0], "greedy", priority)==gold[q] for q, p in tasks.items()}
        outcomes = {sid:[zero[q] for q in ids] for sid, ids in sequences.items()}
        row = score_sequences(sequences, zero, outcomes, metric)
        row.pop("traces")
        report["priority_sweep"].append({"tie_order":"".join(x[0][0] for x in priority),
                                         "solved":sum(zero.values()), **row})
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
