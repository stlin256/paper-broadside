"""Local audit of TempCompass e1b463166400633e6061962d890a9ae85db29f70.
Python 3.12. Run with the unpacked pinned upstream archive as the argument.
The original --disable_llm scorer needs requests and tqdm, but no API or videos.
"""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import io
from itertools import chain, permutations
import json
from pathlib import Path
from random import Random
import subprocess
import sys
from tempfile import TemporaryDirectory

TASK = "caption_matching.json"
QUESTION = "questions/" + TASK
SCORER = "eval_caption_matching.py"
HASHES = {
    QUESTION: "ef8038edfbcd713e14a361cb617bc4fe815e3cafffe003cc024bcac86c9d764d",
    SCORER: "3493bbc49defe58647c44f589a65a4b7eaa540ee65bd355328612da0fdf26367",
    "utils/eval_utils.py": "514f728e6a4e273db7db2c3feab316c129ebcc08901e62352d5af71efb4e964c",
    "prompt_templates.py": "ba08b16acff1702f13a4604e06e5290ac216a026d1d7c39a29f25f119e463df5",
    "meta_info.json": "72144a7cb5aba97d12c3148ec734f7c8f27a04f6b3a7396ef41003a0a7178419",
}
MIRROR_SHA = "0eabc2be87e704b8e2b730f9f19977f4bf7e2bdf442781ad9e52570e875775f9"


def check(path, sha):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != sha:
        raise ValueError("Unexpected input bytes: " + str(path))
    return raw


def run_blind(batches, past=False):
    script = Path(__file__).resolve().with_name("choose.py")
    inputs = chain.from_iterable([*group, None] for group in batches) if past else batches
    data = "".join(json.dumps(x) + "\n" for x in inputs)
    cmd = [sys.executable, "-IS", str(script)] + (["--past"] if past else [])
    with TemporaryDirectory() as temp:
        run = subprocess.run(cmd, cwd=temp, input=data, text=True, capture_output=True, check=True)
    output = [json.loads(line) for line in run.stdout.splitlines()]
    return output if past else list(chain.from_iterable(output))


def official(files, rows, choices, gold):
    """Give the upstream scorer the actual selected option lines, not integer IDs."""
    with TemporaryDirectory() as directory:
        root = Path(directory)
        for name, raw in files.items():
            if name != QUESTION:
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(raw)
        pred = {}
        for (v, dim, row), i in zip(rows, choices, strict=True):
            pred.setdefault(v, {}).setdefault(dim, []).append(dict(
                question=row["question"], answer=row["answer"],
                prediction=row["question"].split("\n")[i+1]))
        path = root / "predictions" / "counts" / TASK
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(pred), encoding="utf-8")
        subprocess.run([sys.executable, "-E", SCORER, "--video_llm", "counts",
                        "--disable_llm"], cwd=root, check=True, stdout=sys.stderr)
        output = json.loads((root / "auto_eval_results_disable_llm" / "counts" / TASK).read_bytes())
        if [(v, a) for v, ds in output.items() for a in ds] != [(v, a) for v, ds in pred.items() for a in ds]:
            raise ValueError("Scoring coverage changed")
        hits = 0
        for v, ds in pred.items():
            for dim, group in ds.items():
                for x, y in zip(group, output[v][dim], strict=True):
                    if y != {"question": x["question"], "gt-answer": x["answer"],
                             "video-llm-prediction": x["prediction"], "match_success": True,
                             "rating": int(x["answer"] == x["prediction"])}:
                        raise ValueError("Unexpected rule score")
                    hits += y["rating"]
        if hits != sum(x == y for x, y in zip(choices, gold, strict=True)):
            raise ValueError("Index and rule scores differ")
        return hits


def votes(pool, pair):
    # Independent direct formula, including a tie indicator.
    left, right = pair
    return int(pool[left] < pool[right]), pool[left] == pool[right]


def count(group):
    return Counter(chain.from_iterable(group))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("--mirror", type=Path)
    args = parser.parse_args()
    files = {path: check(args.source / path, sha) for path, sha in HASHES.items()}
    data = json.loads(files[QUESTION])
    groups = [(v, dim, g) for v, ds in data.items() for dim, g in ds.items()]
    if not all(len(g) == 3 for _, _, g in groups):
        raise ValueError("Expected triples")
    rows = [(v, d, r) for v, d, g in groups for r in g]
    options = [r["question"].split("\n")[1:] for _, _, r in rows]
    ids, pairs = {}, []
    for opts in options:
        if len(opts) != 2 or not all(": " in s for s in opts):
            raise ValueError("Expected two prefixed options")
        texts = [s.split(": ", 1)[1] for s in opts]
        if texts[0] == texts[1]:
            raise ValueError("Identical alternatives")
        pairs.append(tuple(ids.setdefault(s, len(ids)) for s in texts))
    triples = [pairs[i:i+3] for i in range(0, len(pairs), 3)]
    main_choice = run_blind(triples)
    prior = run_blind(triples, past=True)
    global_choice = run_blind([pairs])
    # Only now use labels. Each must match exactly one original option line.
    gold = [opts.index(r["answer"]) for (_, _, r), opts in zip(rows, options, strict=True)]
    n = len(gold)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["measure", "numerator", "denominator", "percent"])

    def emit(name, hits, total=n):
        writer.writerow([name, hits, total, f"{100 * hits / total:.4f}" if total else "NA"])

    for name, choices in (("group", main_choice), ("past", prior), ("global", global_choice)):
        emit(name+"_official", official(files, rows, choices, gold))
    # Post-hoc labels describe the mechanism. They never enter choose.py.
    shapes = Counter()
    for t, group in enumerate(triples):
        y = gold[3*t:3*t+3]
        true_n = len({pair[i] for pair, i in zip(group, y, strict=True)})
        false_n = len({pair[1-i] for pair, i in zip(group, y, strict=True)})
        shapes[true_n, false_n] += 1
    for (true_n, false_n), freq in sorted(shapes.items()):
        emit(f"groups_distinct_true_{true_n}_false_{false_n}", freq, len(groups))
    emit("first_only", gold.count(0))
    emit("second_only", gold.count(1))
    for idx in range(3):
        emit("past_position_"+str(idx+1), sum(prior[i] == gold[i] for i in range(idx,n,3)), len(groups))
    full = [votes(count(g), x) for g in triples for x in g]
    if [choice for choice, _ in full] != main_choice:
        raise ValueError("Full-count mismatch")
    online = [votes(count(g[:i]), x)[0] for g in triples for i, x in enumerate(g)]
    if online != prior:
        raise ValueError("Past-count mismatch")

    def subset(label, indices):
        ii = list(indices)
        emit(label, sum(main_choice[i] == gold[i] for i in ii), len(ii))

    for tied, name in ((False, "strict"), (True, "tie")):
        subset(name, (i for i, (_, tie) in enumerate(full) if tie == tied))
    emit("tie_choose_second", sum((choice+int(tie)) == y
                                   for (choice, tie), y in zip(full, gold, strict=True)))
    # Swapping candidates cannot change their counts. Among the two orientations
    # of each item a tie wins exactly once. Test all swaps simultaneously, too.
    swap = run_blind([[(b, a) for a, b in g] for g in triples])
    emit("swap_options", sum(1 - p == y for p, y in zip(swap, gold, strict=True)))
    emit("either_orientation_pooled", sum(x == y for x, y in zip(main_choice,gold)) +
         sum(1 - p == y for p, y in zip(swap,gold)), 2*n)

    # Each order occurs once per triple. Changes in order carry both options and label.
    ordered, online_ordered = 0, 0
    for order in permutations(range(3)):
        for t, g in enumerate(triples):
            order_g = [g[j] for j in order]
            for pos, j in enumerate(order):
                k = 3*t+j
                choice = votes(count(order_g), g[j])[0]
                if choice != main_choice[k]:
                    raise ValueError("Unexpected order effect")
                ordered += choice == gold[k]
                online_ordered += votes(count(order_g[:pos]), g[j])[0] == gold[k]
    emit("all_six_orders", ordered, 6*n)
    emit("past_all_six_orders", online_ordered, 6*n)
    by_dim, by_video, by_prompt = defaultdict(list), defaultdict(list), defaultdict(list)
    for t, (v, dim, group) in enumerate(groups):
        by_dim[dim].append(t)
        by_video[v].append(t)
        by_prompt[tuple(r["question"] for r in group)].append(t)
    for dim, tt in sorted(by_dim.items()):
        subset("aspect_"+dim, (3*t+j for t in tt for j in range(3)))
    v_counts = {v: count([pair for t in tt for pair in triples[t]]) for v, tt in by_video.items()}
    video_choice = [votes(v_counts[v], pairs[i])[0] for i, (v, _, _) in enumerate(rows)]
    emit("video_pool", sum(x == y for x, y in zip(video_choice, gold, strict=True)))
    emit("video_vs_group_differences", sum(x != y for x, y in zip(video_choice, main_choice, strict=True)))
    for (label, prefix) in [("caption", "Caption"), ("option", "Option"), ("sentence", "Sentence")]:
        positions = [gold[i] for i, opts in enumerate(options) if opts[0].startswith(prefix+" ")]
        emit("first_in_"+label, positions.count(0), len(positions))
    # The same exact ordered strings across three questions can require opposite answers.
    opposing = set()
    for tt in by_prompt.values():
        if len(tt) == 1:
            continue
        if len(tt) != 2 or any(gold[3*tt[0]+j] == gold[3*tt[1]+j] for j in range(3)):
            raise ValueError("Unexpected duplicate pattern")
        opposing.update(tt)
    subset("identical_prompts_opposite_labels", (i for i in range(n) if i//3 in opposing))
    subset("other_prompts", (i for i in range(n) if i//3 not in opposing))
    # Same temporal aspect, same positions and original texts, but each artificial
    # triple has three different videos. Each item occurs once per seed.
    batches = sorted(by_dim.items())
    for dim, tt in batches:
        if len(tt) < 3 or len(set(groups[t][0] for t in tt)) != len(tt):
            raise ValueError("Expected distinct videos in each aspect")
    summary = Counter()
    for seed in range(2024, 3024):
        rng = Random(seed)
        for dim, tt in batches:
            order = rng.sample(tt, len(tt))
            for pos in range(len(tt)):
                ii = [3*order[(pos+j) % len(tt)] + j for j in range(3)]
                pool = count([pairs[i] for i in ii])
                for i in ii:
                    choice, tie = votes(pool, pairs[i])
                    summary["hits"] += choice == gold[i]
                    summary["strict"] += not tie
                    summary["strict_hits"] += not tie and choice == gold[i]
    emit("regroup_1000", summary["hits"], 1000*n)
    emit("regroup_strict_coverage", summary["strict"], 1000*n)
    emit("regroup_strict_accuracy", summary["strict_hits"], summary["strict"])

    if args.mirror:
        import pyarrow.parquet as pq
        got = pq.ParquetFile(io.BytesIO(check(args.mirror, MIRROR_SHA))).read(use_threads=False).to_pylist()
        wanted = [dict(video_id=v, dim=d, question=r["question"], answer=r["answer"])
                  for v,d,r in rows]
        if got != wanted:
            raise ValueError("Mirror mismatch")
        print("Mirror: matching four fields on", n, "rows in file order", file=sys.stderr)


if __name__ == "__main__":
    main()
