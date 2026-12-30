"""Audit MMAU test-mini using two local files from one pinned GitHub revision.

Run: python audit.py PATH_TO_MMAU
No network, model, non-public test file or third-party package is needed.
"""
import ast
import hashlib
import itertools
import json
import re
import sys
from collections import Counter
from pathlib import Path

SCORER = "85480e1c0dfe8ee1406e9c6e598eff0dca9e0216701f076faf69081c6aab1558"
DATA = {
    "e8cc09223b497191781756212cb616315690aaa6ea7ac359db1b65d97d1e2433": "1f675a9",
    "9f18fda99f8dbc2bc5ecd6323fb5063309f54969810b5c6f1caeb3b8d904cf1c": "110127f",
}


def read_lf(path):
    data = path.read_bytes().replace(b"\r\n", b"\n")
    return data, hashlib.sha256(data).hexdigest()


def load_files(root):
    source, code_hash = read_lf(root / "evaluation.py")
    raw, data_hash = read_lf(root / "mmau-test-mini.json")
    if code_hash != SCORER or data_hash not in DATA:
        raise ValueError("Use the two unmodified files from a documented revision.")
    # Run only the verified function definition, avoiding CLI imports such as tqdm.
    tree = ast.parse(source)
    fn, = [f for f in tree.body if isinstance(f, ast.FunctionDef) and f.name == "string_match"]
    env = {"re": re, "__builtins__": {"set": set}}
    exec(compile(ast.Module(body=[fn], type_ignores=[]), "evaluation.py", "exec"), env)
    return DATA[data_hash], json.loads(raw), env["string_match"]


def words(s):
    return re.findall(r"\b\w+\b", s.lower())


def audit(root):
    revision, rows, score = load_files(root)
    print("revision", revision, "questions", len(rows))
    totals, groups, hits = Counter(), Counter(), set()
    distinct_four = Counter()
    for i, row in enumerate(rows, 1):
        a, opts = row["answer"], row["choices"]
        totals["slots"] += len(opts)
        totals["same_text"] += opts.count(a)
        totals["missing_key_text"] += int(a not in opts)
        totals["accepted_key"] += score(a, a, opts)
        extra = []
        for j, p in enumerate(opts, 1):
            if p == a:
                continue
            totals["other_slots"] += 1
            passed = score(a, p, opts)
            # For listed options only, passing is equivalent to equal nonempty sets.
            expected = bool(words(p)) and set(words(p)) == set(words(a))
            if passed != expected:
                raise AssertionError((i, j))
            if passed:
                extra.append(j)
                totals["extra_slots"] += 1
                totals["ordered_tokens_still_equal"] += int(words(p) == words(a))
                totals["same_word_counts"] += int(Counter(words(p)) == Counter(words(a)))
        if len(opts) == len(set(opts)) == 4 and a in opts:
            distinct_four["rows"] += 1
            distinct_four["other_slots"] += len(opts) - 1
            distinct_four["extra_slots"] += len(extra)
            distinct_four["affected_rows"] += bool(extra)
        if extra:
            hits.add(row["id"])
            groups[row["sub-category"]] += 1
            totals["questions"] += 1
            totals["distinct_extras"] += len({opts[j-1] for j in extra})
            print(i, row["id"], "key", [j for j, p in enumerate(opts, 1) if p == a],
                  "extra", extra)
    print(dict(totals))
    print("four distinct choices", dict(distinct_four))
    print(dict(groups))
    for group in groups:
        print(group, "out of", sum(r["sub-category"] == group for r in rows))

    row, = [r for r in rows if r["id"] == "bbabe360-0573-43d4-b2e6-6892150cbdcd"]
    a, opts = row["answer"], row["choices"]
    events = ast.literal_eval(a)
    print("listed", [score(a, p, opts) for p in opts])
    print("event orders accepted",
          sum(score(a, str(list(seq)), opts) for seq in itertools.permutations(events)))
    print("listed passes across option shuffles",
          sum(score(a, p, perm) for perm in itertools.permutations(opts) for p in perm))
    tagged = [f"({letter}) {p}" for letter, p in zip("ABCD", opts)]
    print("synthetic prefixes", [score(tagged[opts.index(a)], p, tagged) for p in tagged])
    return hits


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("Usage: python audit.py MMAU_DIR [SECOND_MMAU_DIR]")
    results = [audit(Path(arg)) for arg in sys.argv[1:]]
    if len(results) == 2:
        print("shared question IDs with extra passes", len(results[0] & results[1]))
