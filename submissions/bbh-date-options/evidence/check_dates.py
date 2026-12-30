"""Audit Date Understanding. Uses Python 3.10+ and only the standard library.

Run with --local DIR for five pre-downloaded files, or --fetch to read the
fixed public revisions from GitHub into memory. No prompts or answers printed.
"""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
from itertools import combinations, permutations
import json
from pathlib import Path
import re
from statistics import mean
from urllib.request import urlopen

ROOT = "https://raw.githubusercontent.com/"
BBH = ROOT + "suzgunmirac/BIG-Bench-Hard/9ee07bd481feebf959a6b59d61ea57bdcf30964d/"
BIG = ROOT + "google/BIG-bench/092b196c1f8f14a54bbc62f24759d43bde46dd3b/"
LOG = BBH + "code-davinci-002-outputs/code-davinci-002-"
SUFFIX = "/date_understanding_few_shot_template_0-255000.json"
FILES = {
    "date_understanding.json": (
        BBH + "bbh/date_understanding.json",
        "0148d4ac5fca05b2f82373e5fef7208e15363b9c6079493034d77b3dab496bf5"),
    "date_understanding.txt": (
        BBH + "cot-prompts/date_understanding.txt",
        "a0a13c392f689a1828f5f6ffb9dee3d44483794490da5d92f0e2a723787b1cfb"),
    "task.json": (
        BIG + "bigbench/benchmark_tasks/date_understanding/task.json",
        "ff716f0e399109146db3a998281c39954907b78268a9b633a95582d63847822f"),
    "direct.json": (
        LOG + "direct" + SUFFIX,
        "96a3eb4273ebf7d5cf00f22a15e7cc6f8cd5da562e44b143ecc75e54fce77b8c"),
    "cot.json": (
        LOG + "cot" + SUFFIX,
        "bad5aa0985cc7bcb4df98dc8aa7b59456d2466db64ba00a434a6eb075a4bfdeb"),
}
# One-based indices, used only in the exclusion analysis. BBH issue 20.
FLAG = {3, 24, 73, 74, 81, 103, 118, 123, 139, 146, 147, 158, 164, 165,
        181, 185, 186, 203, 212, 245}


def read(name, local):
    url, expected = FILES[name]
    if local is None:
        with urlopen(url, timeout=45) as stream:
            raw = stream.read()
    else:
        raw = (local / name).read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError(f"Unexpected bytes in {name}. Check revision and line endings.")
    return json.loads(raw) if name.endswith(".json") else raw.decode("utf-8")


def leaders(options):
    """Only the unordered candidate strings enter the scoring rule."""
    parts = {x: x.split("/") for x in options}
    freq = [Counter(column) for column in zip(*parts.values())]
    score = {x: sum(freq[j][v] - 1 for j, v in enumerate(fields))
             for x, fields in parts.items()}
    best = max(score.values())
    return frozenset(x for x in options if score[x] == best)


def credit(top, key):
    # First metric counts all ties as misses. Second splits credit across ties.
    return int(top == {key}), Fraction(int(key in top), len(top))


def summarize(name, results):
    strict, split = zip(*results)
    print(f"{name}: n={len(strict)} strict={float(mean(strict)):.4%} "
          f"split={float(mean(split)):.4%}")


def report(name, records):
    tops = [leaders(o) for _, o, _ in records]
    hits = [credit(t, r[2]) for t, r in zip(tops, records)]
    ties = sum(len(t) > 1 for t in tops)
    n = len(records)
    correct = sum(x for x, _ in hits)
    print(f"{name} unique-hit/wrong/tie: {correct}/{n-correct-ties}/{ties}")
    summarize(name, hits)
    return tops


def parse_bbh(row):
    question, block = row["input"].split("\nOptions:\n")
    pairs = [s.split() for s in block.splitlines()]
    options = dict(pairs)
    assert list(options) == [f"({chr(65+i)})" for i in range(len(pairs))]
    assert len(set(options.values())) == len(pairs) in (5, 6)
    assert all(re.fullmatch(r"\d{2}/\d{2}/\d{4}", x) for x in options.values())
    return question, tuple(options.values()), options[row["target"]]


def stem(question):
    prefix, sep, _ = question.partition("What is the date")
    assert sep
    return prefix.strip()


def parse_upstream(row):
    scores = row["target_scores"]
    key, = [x for x in scores if scores[x] == 1]
    return row["input"], tuple(sorted(scores)), key


def alternate(records, upstream):
    # This control deliberately uses upstream labels to build distractors.
    pools = defaultdict(set)
    for question, _, key in upstream:
        pools[stem(question)].add(key)
    assert len(pools) == 41 and set(map(len, pools.values())) == {8}
    total = 0
    by_item = []
    for q, options, key in records:
        others = sorted(pools[stem(q)] - {key})
        assert len(others) == 7
        variants = []
        for distractors in combinations(others, len(options) - 1):
            candidates = list(distractors)
            candidates.insert(options.index(key), key)
            variants.append(credit(leaders(candidates), key))
        total += len(variants)
        by_item.append(tuple(mean(col) for col in zip(*variants)))
    print("Alternative menus:", total)
    summarize("Changed distractors, equal item weights", by_item)


def archive(name, local, data):
    logs = read(name + ".json", local)["outputs"]
    assert len(logs) == len(data)
    predictions = []
    for source, log in zip(data, logs):
        prompt = log["input"].rsplit("Q: ", 1)[1].rsplit("\nA:", 1)[0]
        assert prompt == source["input"] and log["target"] == source["target"]
        matches = re.findall(r"\([A-F]\)", log["prediction"])
        assert len(matches) <= 1
        predictions.append(matches[0] if matches else None)
    print(name, "missing (one-based):",
          [i for i, answer in enumerate(predictions, 1) if answer is None])
    return predictions


def main(local):
    raw = read("date_understanding.json", local)["examples"]
    rows = list(map(parse_bbh, raw))
    assert len(rows) == len({q for q, _, _ in rows}) == 250
    top = report("BBH", rows)
    print("Random by item:", f"{mean(1/len(o) for _, o, _ in rows):.4%}")
    for n in (5, 6):
        report(f"{n} choices", [r for r in rows if len(r[1]) == n])
    report("Without issue 20", [r for i, r in enumerate(rows, 1) if i not in FLAG])
    tested = 0
    for (_, options, _), expected in zip(rows, top):
        for ordering in permutations(options):
            if leaders(ordering) != expected:
                raise ValueError("Order-dependent result")
            tested += 1
    print("Orderings verified:", tested)

    demos = re.findall(r"^Q: (.*)$", read("date_understanding.txt", local), re.M)
    upstream = list(map(parse_upstream, read("task.json", local)["examples"]))
    lookup = {q: (o, k) for q, o, k in upstream}
    assert len(lookup) == len(upstream) == 369
    for q, options, key in rows:
        assert lookup[q] == (tuple(sorted(options)), key)
    used = {q for q, _, _ in rows} | set(demos)
    assert len(used) == 253 and used <= lookup.keys()
    extra = [r for r in upstream if r[0] not in used]
    assert {stem(q) for q, _, _ in extra} <= {stem(q) for q, _, _ in rows}
    report("Upstream remainder", extra)
    alternate(rows, upstream)

    ao, cot = [archive(m, local, raw) for m in ("direct", "cot")]
    groups = defaultdict(list)
    for i, ((_, _, key), winners) in enumerate(zip(rows, top)):
        tag = "tie" if len(winners) > 1 else ("hit" if key in winners else "wrong")
        groups[tag].append(i)
    groups["all"] = list(range(len(rows)))
    for tag, ids in groups.items():
        counts = [sum(p[i] == raw[i]["target"] for i in ids) for p in (ao, cot)]
        print(f"Codex {tag}: n={len(ids)} direct={counts[0]} cot={counts[1]}")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled, without -O.")
    parser = argparse.ArgumentParser(description=__doc__)
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--local", type=Path, help="directory of the five original files")
    src.add_argument("--fetch", action="store_true", help="read files from GitHub")
    main(parser.parse_args().local)
