"""Offline STI-Bench choice-only audit. Python 3.12 + pyarrow.
Usage: python check.py qa.parquet [--official opensource_test.py] [--resti resti.jsonl]
The optional official mode needs pandas and runs only inspected scoring fragments
of a hash-locked file. No video, model, network or real prediction logs are used.
"""
import argparse
import hashlib
import itertools
import json
import math
import platform
import re
import statistics
import textwrap
from collections import Counter, defaultdict
from pathlib import Path

import pyarrow
import pyarrow.parquet as pq

KEYS = "ABCDE"
HASHES = {
    "qa": "bb2746998c2e49eddf9e7c4b2d8cc902333522f2e64606e2bb0b8b2aa7685382",
    "official": "382aec0750a5cd04a9ab056b93c8f69fdc6fc00724dad738167b315e0ea59a0e",
    "resti": "2e31f88b67a9d08b03197f10caaf4b741e27661ec0dc721b8947c9b48b261887",
}


def read(path, key):
    b = path.read_bytes()
    if hashlib.sha256(b).hexdigest() != HASHES[key]:
        raise ValueError(f"Check {key} version and original line endings")
    return b


def pick(options):
    """Only five strings enter the decision, in A-E order. No fitting."""
    vectors = [tuple(map(float, re.findall(r"[+-]?\d+(?:\.\d+)?", s or ""))) for s in options]
    if not vectors[0] or len(set(map(len, vectors))) != 1:
        return tuple(range(5)), "fallback"
    distances = [math.fsum(math.hypot(*(a-b for a, b in zip(x, y))) for y in vectors)
                 for x in vectors]
    wins = tuple(i for i, d in enumerate(distances)
                 if math.isclose(d, min(distances), rel_tol=1e-9, abs_tol=1e-9))
    return wins, "unique" if len(wins) == 1 else "tie"


def records(rows):
    choices = [tuple(r["Candidates"][letter] for letter in KEYS) for r in rows]
    decisions = [pick(opts) for opts in choices]
    return [(wins, flag, KEYS.index(row["Answer"])) for row, (wins, flag) in zip(rows, decisions)]


def tally(recs):
    n = len(recs)
    k = sum(win[0] == key for win, flag, key in recs)
    return [k, n, round(100*k/n, 5)] if n else [0, 0, None]


def analyze(rows, recs):
    flags = {f: tally([r for r in recs if r[1] == f]) for f in ("unique", "tie", "fallback")}
    tasks = {name: tally([r for row, r in zip(rows, recs) if row["Task"] == name])
             for name in sorted({row["Task"] for row in rows})}
    kept = set()
    by_video_id = []
    same_sets = {}
    for row, r in zip(rows, recs):
        k = row["Video"], row["ID"]
        if k not in kept:
            by_video_id.append(r)
            kept.add(k)
        same_sets.setdefault(tuple(sorted(x or "" for x in row["Candidates"].values())), r)
    # Apply the same new display order to every question. In each permutation
    # the answer follows its content. A unique minimum is order-invariant.
    freq = Counter((w, ans) for w, _, ans in recs)
    perm_scores = [sum(n for (w, ans), n in freq.items() if next(i for i in order if i in w) == ans)
                   for order in itertools.permutations(range(5))]
    assert perm_scores[0] == tally(recs)[0]
    groups = defaultdict(list)
    for row, r in zip(rows, recs):
        groups[row["Source"], row["Task"]].append(r)
    expected = 0.0
    for g in groups.values():
        pred = Counter(r[0][0] for r in g)
        gold = Counter(r[-1] for r in g)
        expected += sum(pred[i]*gold[i] for i in range(5)) / len(g)
    return dict(overall=tally(recs), decision=flags, by_task=tasks,
                task_macro_pct=round(100*statistics.mean(k/n for k, n, _ in tasks.values()), 5),
                count_nonunique_as_wrong=[flags["unique"][0], len(rows),
                    round(100*flags["unique"][0]/len(rows), 5)],
                fixed_letters_correct=dict(Counter(row["Answer"] for row in rows)),
                first_per_video_and_id=tally(by_video_id), first_per_unordered_set=tally(list(same_sets.values())),
                distinct_nonempty_choices=tally([x for row,x in zip(rows,recs)
                     if all(row["Candidates"].values()) and len(set(row["Candidates"].values()))==5]),
                order_120_correct_min_mean_max=[min(perm_scores),statistics.mean(perm_scores),max(perm_scores)],
                order_120_pct_min_mean_max=[round(100*f(perm_scores)/len(rows),5)
                                             for f in (min,statistics.mean,max)],
                expected_pct_shuffle_keys_within_source_and_task=round(100*expected/len(rows),5))


def upstream(path, rows, recs):
    # Pinned GitHub commit 43ddebea5e386072cc9f95f4b3cdbe81fbc390a3.
    # Select only the reviewed lines. Do not import the model or run top-level inference.
    import pandas as pd
    lines = read(path, "official").decode("utf8").splitlines()
    def fragment(i, j):
        return compile(textwrap.dedent("\n".join(lines[i-1:j])), f"upstream-{i}-{j}", "exec")
    env = {"re": re}
    exec(fragment(66, 79), env)
    render, parse = fragment(149, 149), fragment(194, 194)
    def decode(s):
        env["decoded"] = s
        exec(parse, env)
        return env["answer"]
    assert all(decode(s) == "B" for s in ("B", "(B)", "Answer: B"))
    score_lines = fragment(240, 243)
    control = pd.DataFrame([{"model_out": decode("B"), "ans": "B"},
                            {"model_out": decode("A"), "ans": "B"}])
    exec(score_lines, {"df": control})
    assert control.correct.tolist() == [True, False]
    logs = []
    for row, (wins, _, key) in zip(rows, recs):
        # Supply choices only to the upstream formatter; strip its letter prefixes.
        env["entry"] = {"Candidates": row["Candidates"]}
        exec(render, env)
        opts = env["cand_str"].splitlines()
        assert len(opts)==5 and all(s.startswith(f"({k}) ") for k,s in zip(KEYS,opts))
        assert pick([s[4:] for s in opts])[0] == wins
        logs.append(dict(model_out=decode(KEYS[wins[0]]), ans=KEYS[key], Task=row["Task"],
                         video=row["Video"], local_id=row["ID"]))
    def score(df):
        env2 = {"df": df}
        exec(score_lines, env2)
        exec(fragment(246,248),env2)
        exec(fragment(305,305),env2)
        return [int(df.correct.sum()),len(df),round(100*float(env2["overall_acc"]),5)]
    df = pd.DataFrame(logs)
    full = score(df)
    assert full==tally(recs)
    assert df.correct.tolist()==[win[0]==key for win,_,key in recs]
    return dict(pandas=pd.__version__, check_right_wrong=control.correct.tolist(),
                all_rows=full, first_per_video_and_id=score(df.drop_duplicates(["video","local_id"]).copy()),
                first_10_only=score(df.head(10).copy()), disagreements=0)


def group_key(row):
    return row["Source"], row["Task"], row["Video"], row["ID"]


def main():
    if not __debug__:
        raise ValueError("Run without -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("qa", type=Path)
    parser.add_argument("--official", type=Path)
    parser.add_argument("--resti", type=Path)
    args = parser.parse_args()
    old = pq.read_table(pyarrow.BufferReader(read(args.qa,"qa"))).to_pylist()
    assert len(old)==2064 and all(list(r["Candidates"])==list(KEYS) for r in old)
    results = records(old)
    example = []
    for i in (67, 1):
        r = results[i-1]
        example.append(dict(row_1based=i, prediction=KEYS[r[0][0]], label=KEYS[r[-1]]))
    assert [(e["prediction"],e["label"]) for e in example]==[("C","C"),("E","D")]
    out = dict(python=platform.python_version(), pyarrow=pyarrow.__version__,
               hashes=HASHES, unit="correct, total, percent", examples=example, original=analyze(old,results))
    if args.official:
        out["official_fragments"] = upstream(args.official,old,results)
        assert out["official_fragments"]["first_per_video_and_id"]==out["original"]["first_per_video_and_id"]
    if args.resti:
        repaired = [json.loads(line) for line in read(args.resti, "resti").splitlines() if line.strip()]
        assert len(repaired)==1782
        predictions = records(repaired)
        out["ReSTI_v5"] = analyze(repaired, predictions)
        # Match groups, not individual predictions: one four-field key occurs twice.
        counts = Counter(map(group_key,repaired))
        subset = [(row,res) for row,res in zip(old,results) if group_key(row) in counts]
        assert Counter(group_key(row) for row,_ in subset)==counts
        out["original_retained_same_group_counts"] = tally([res for _,res in subset])
        out["matched_unique_keys_only"] = [tally([p for row,p in zip(q,y) if counts[group_key(row)]==1])
            for q,y in [(old,results),(repaired,predictions)]]
    print(json.dumps(out,ensure_ascii=False,indent=2,sort_keys=True))


if __name__ == "__main__":
    main()
