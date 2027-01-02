"""TempCompass Caption Matching. Python 3.10+, standard library, no model calls.

Hash-check before parsing. Only selected prompt-building statements from
the public Video-LLaVA scripts are run. Output contains aggregate data only.
"""
import argparse
import ast
from collections import Counter, defaultdict
import dataclasses
from enum import Enum, auto
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
import os
from pathlib import Path
from types import SimpleNamespace
from typing import List, Tuple
from urllib.request import urlopen

PIN = "e1b463166400633e6061962d890a9ae85db29f70"
OLD = "87d5cf377a235eb99b48624674ea74bee6414fc4"
BASE = "https://raw.githubusercontent.com/llyx97/TempCompass/"
CONV = "6e72c49606d2ea79fe24fb16663960cf123b92018fd367a7e49427d5eb831ae9"
CONST = "80ce8b43c7c5de59ad1f68dd5926e9ec122cd599b8d03996bd63344c772148e5"
FILES = {
    "caption_matching.json": (PIN, "questions/caption_matching.json",
                              "ef8038edfbcd713e14a361cb617bc4fe815e3cafffe003cc024bcac86c9d764d"),
    "llava.py": (PIN, "run_video_llava/inference_dataset.py",
                 "6c926aff266239a11fa6b0faa82028fd257409d0a51cac0d98d73c25d5c981ac"),
    "llava_old.py": (OLD, "run_video_llava/inference_dataset.py",
                     "8a2b37d909a6406c669c4202470dc0b647702a475dc3728900e23318b13599b0"),
    "conv.py": (PIN, "run_video_llava/llava/conversation.py", CONV),
    "conv_old.py": (OLD, "run_video_llava/llava/conversation.py", CONV),
    "constants.py": (PIN, "run_video_llava/llava/constants.py", CONST),
    "constants_old.py": (OLD, "run_video_llava/llava/constants.py", CONST),
}


def check(test, message):
    if not test:
        raise ValueError(message)


def read_sources(directory, offline):
    directory.mkdir(parents=True, exist_ok=True)
    sources = {}
    for name, (ref, path, expected) in FILES.items():
        local = directory / name
        if local.exists():
            data = local.read_bytes()
        else:
            check(not offline, f"Missing {name}")
            with urlopen(BASE + ref + "/" + path, timeout=60) as response:
                data = response.read()
        check(sha256(data).hexdigest() == expected, f"Digest mismatch: {name}")
        if not local.exists():
            local.write_bytes(data)
        sources[name] = data.decode("utf-8")
    return sources


def parse(items):
    # Local identifiers encode equality only. Preserve punctuation and case.
    labels, pairs, gold = {}, [], []
    for item in items:
        _, a, b = item["question"].split("\n")
        options = a, b
        texts = [opt.split(": ", 1)[1] for opt in options]
        check(texts[0] != texts[1] and all(texts), "Degenerate pair")
        pairs.append(tuple(labels.setdefault(text, len(labels)) for text in texts))
        gold.append(options.index(item["answer"]))
    check(len(pairs) == 3, "Group size")
    good = {pair[y] for pair, y in zip(pairs, gold)}
    bad = {pair[1-y] for pair, y in zip(pairs, gold)}
    check(good.isdisjoint(bad), "One description occurs on both sides")
    return pairs, gold


def choose(pairs):
    # No answer positions, no text, no history from another group.
    counts = Counter(t for pair in pairs for t in pair)
    return [(int(counts[b] > counts[a]), counts[a] == counts[b]) for a, b in pairs]


def score(pairs, gold):
    out = choose(pairs)
    flipped = choose([(b, a) for a, b in pairs])
    hits = sum(p == y for (p, _), y in zip(out, gold))
    swapped = sum(p != y for (p, _), y in zip(flipped, gold))
    win = sum(p == y and not tie for (p, tie), y in zip(out, gold))
    loss = sum(p != y and not tie for (p, tie), y in zip(out, gold))
    tie = len(pairs) - win - loss
    check(2 * win + tie == hits + swapped, "Swap identity")
    return Counter(n=len(pairs), strict_right=win, strict_wrong=loss, ties=tie,
                   original=hits, swapped=swapped, paired=hits+swapped)


def retention(pairs, gold):
    # Keep exactly one unchanged question for each distinct correct text.
    choices = defaultdict(list)
    for i, (pair, y) in enumerate(zip(pairs, gold)):
        choices[pair[y]].append(i)
    outcomes = []
    for keep in product(*choices.values()):
        rows = sorted(keep)
        selected = [pairs[i] for i in rows]
        answers = [gold[i] for i in rows]
        result = score(selected, answers)
        bad = Counter(pair[1-y] for pair, y in zip(selected, answers))
        check(result["strict_right"] == 0 and
              result["strict_wrong"] == sum(v for v in bad.values() if v > 1),
              "Incorrect strict outcomes")
        outcomes.append(result)
    return outcomes


def analyze(data):
    total = defaultdict(Counter)
    sizes, two, natural_dims = Counter(), Counter(), Counter()
    local_counts, natural_ids = set(), set()
    reverse_groups = 0
    # Each group contributes independently to (hits on original, hits in both
    # orientations). Compress identical sufficient statistics, with multiplicity.
    ways = Counter({(0, 0): 1})
    local_options = 0
    for video, dims in data.items():
        for dim, items in dims.items():
            pairs, gold = parse(items)
            baseline = score(pairs, gold)
            total["original"].update(baseline)
            # Auxiliary equality-only counterfactual. It uses labels to create
            # the intervention, not to make a prediction.
            for name, sides in (("unique_correct", {True}), ("unique_wrong", {False}),
                                ("all_unique", {False, True})):
                changed = [tuple((i, j) if (j == y) in sides else t
                                 for j, t in enumerate(pair))
                           for i, (pair, y) in enumerate(zip(pairs, gold))]
                total[name].update(score(changed, gold))
            options = retention(pairs, gold)
            count = options[0]["n"]
            sizes[count] += 1
            local_options += len(options)
            total["keep_first"].update(options[0])
            total["keep_last"].update(options[-1])
            if count == 1:
                check(all(row["paired"] == 1 for row in options), "Singleton")
            if count == 2:
                losses = tuple(sorted({row["strict_wrong"] for row in options}))
                two[{(0,): "never", (2,): "always", (0, 2): "depends"}[losses]] += 1
            if count == 3:
                check(options == [baseline], "Natural subset changed")
                natural_ids.add(video)
                natural_dims[dim] += 1
                reverse_groups += int(video.endswith("_reverse"))
                total["naturally_unique_correct"].update(baseline)
            local_counts.add((count, len(options)))
            merged = Counter()
            for (hit, pair_hit), mult in ways.items():
                for opt in options:
                    merged[hit + opt["original"], pair_hit + opt["paired"]] += mult
            ways = merged

    n = total["keep_first"]["n"]
    check(local_counts == {(1, 3), (2, 2), (3, 1)}, "Retention counts")
    all_ways = sum(ways.values())
    check(all_ways == 3 ** sizes[1] * 2 ** sizes[2], "Missing combinations")
    hist = Counter()
    for (_, paired), mult in ways.items():
        hist[paired] += mult
    fixed = 2 * two["always"] + total["naturally_unique_correct"]["strict_wrong"]
    expected = {n - fixed - 2*k for k in range(two["depends"]+1)}
    check(set(hist) == expected, "Group bounds")
    out = dict(videos=len(data), groups=sum(sizes.values()), groups_by_correct_count=dict(sizes),
               two_correct_share_wrong=dict(two), natural_video_ids=len(natural_ids),
               natural_reverse_groups=reverse_groups, natural_dimensions=dict(natural_dims),
               scenarios=dict(total), local_retention_choices=local_options,
               total_retention_choices=str(all_ways))
    for i, key in enumerate(("original", "paired")):
        mean = Fraction(sum(pair[i]*mult for pair, mult in ways.items()), all_ways)
        vals = sorted({pair[i] for pair in ways})
        out[key + "_hits"] = dict(denominator=n*(i+1), minimum=vals[0], maximum=vals[-1],
                                  mean_uniform=float(mean))
    out["paired_distribution"] = [
        dict(hits=h, strict_wrong=n-h, probability_uniform=str(Fraction(hist[h], all_ways)))
        for h in sorted(hist)]
    out["multi_question_only"] = dict(questions=n-sizes[1],
                                      min_paired=min(hist)-sizes[1], max_paired=max(hist)-sizes[1])
    return out


def assignment(tree, name):
    return next(n for n in tree.body if isinstance(n, ast.Assign)
                and isinstance(n.targets[0], ast.Name) and n.targets[0].id == name)


def run_nodes(nodes, scope, label):
    exec(compile(ast.Module(body=nodes, type_ignores=[]), label, "exec"), scope)


def inspect_prompts(src, data, old):
    """Trace the text part of the loop only, ending immediately before tokenization."""
    tag = "_old" if old else ""
    entry = ast.parse(src["llava" + tag + ".py"])
    conv = ast.parse(src["conv" + tag + ".py"])
    constants = ast.parse(src["constants" + tag + ".py"])
    scope = dict(__name__=__name__, dataclasses=dataclasses, List=List, Tuple=Tuple,
                 Enum=Enum, auto=auto)
    # Load only the two classes and the selected empty template.
    defs = [n for n in conv.body if isinstance(n, ast.ClassDef)
            and n.name in ("SeparatorStyle", "Conversation")]
    run_nodes(defs + [assignment(conv, "conv_llava_v1")], scope, "conversation.py")
    template = scope["conv_llava_v1"]
    registry = assignment(conv, "conv_templates").value
    mapping = {k.value: v.id for k, v in zip(registry.keys, registry.values)
               if isinstance(k, ast.Constant) and isinstance(v, ast.Name)}
    check(mapping["llava_v1"] == "conv_llava_v1" and not template.messages, "Template")
    tokens = ast.literal_eval(assignment(constants, "DEFAULT_X_TOKEN").value)
    suffix = ast.literal_eval(assignment(entry, "answer_prompt").value)["caption_matching"]
    scope.update(DEFAULT_X_TOKEN=tokens, conv_templates={"llava_v1": template})

    single = next(n for n in entry.body if isinstance(n, ast.FunctionDef)
                  and n.name == "inference_single_video")
    # Exclude model initialization, printing and video processing. Retain
    # template selection, copy, video marker, message appends and get_prompt.
    keep = {14, 15, 26, 27, 28, 29}
    nodes = [n for n in single.body if n.lineno - int(old) in keep]
    check(len(nodes) == 6, "Unexpected text path")
    fragment = compile(ast.Module(body=nodes, type_ignores=[]), "inference_dataset.py", "exec")
    raw = [q["question"] for dims in data.values() for group in dims.values() for q in group]
    matched = 0

    def capture(video_path, inp, model, processor):
        nonlocal matched
        local = {"inp": inp}
        exec(fragment, scope, local)
        messages = local["conv"].messages
        text = tokens["VIDEO"] + "\n" + raw[matched] + suffix
        user, assistant = template.roles
        expected = template.system + template.sep + user + ": " + text + template.sep + assistant + ":"
        check(len(messages) == 2 and messages[0][1] == text and messages[1][1] is None
              and local["prompt"] == expected and not template.messages, "Cross-item text")
        matched += 1
        return None

    # The original outer loop is kept through prediction collection. Drop only
    # the trailing with-open block that writes predictions to disk.
    main = next(n for n in entry.body if isinstance(n, ast.If))
    loop = next(n for n in main.body if isinstance(n, ast.For))
    per_video = loop.body[0]
    check(isinstance(per_video, ast.If) and isinstance(per_video.body[-1], ast.With),
          "Unexpected save block")
    per_video.body.pop()
    scope.update(args=SimpleNamespace(task_type="caption_matching", video_path="."),
                 tqdm=iter, os=os, input_datas=data, predictions={}, model=None, processor=None,
                 answer_prompt={"caption_matching": suffix}, inference_single_video=capture)
    run_nodes([loop], scope, "inference_dataset.py")
    check(matched == len(raw), "Missing prompts")
    return dict(entry=OLD if old else PIN, prompts=matched, exact_single_question=matched,
                input_collection="empty predictions", stopped_before="tokenization")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    src = read_sources(args.cache, args.offline)
    data = json.loads(src["caption_matching.json"])
    result = analyze(data)
    result["text_only"] = [inspect_prompts(src, data, old) for old in (True, False)]
    result["sources"] = {k: dict(url=BASE+rev+"/"+path, sha256=digest)
                         for k, (rev, path, digest) in FILES.items()}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    output = (json.dumps(result, sort_keys=True, indent=2) + "\n").encode()
    args.out.write_bytes(output)
    print(result["original_hits"], result["paired_hits"])
    print("SHA256", sha256(output).hexdigest())


if __name__ == "__main__":
    main()
