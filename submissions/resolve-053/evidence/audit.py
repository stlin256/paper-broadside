"""Frozen-rule transfer test. Only the prompt string is passed to the rule."""
import argparse
import ast
import collections
import hashlib
import json
import logging
import random
import re
import string
from pathlib import Path
from typing import Dict, Optional, Sequence, Union
from urllib.request import urlopen

import langdetect
import generate

RULE = "87cffd70bccf7617331b71516332159c2abe958a7ac82ec6758de6a185811866"
SOURCE = "https://raw.githubusercontent.com/stlin256/paper-broadside/4c116d561650fc79f769f4be5be90601bad80d05/submissions/ifeval-rule-audit/evidence/rules.py"
UPSTREAM = f"https://raw.githubusercontent.com/google-research/google-research/{generate.COMMIT}/instruction_following_eval/"
CLASSMAP = {
 "change_case:english_capital":"CapitalLettersEnglishChecker",
 "change_case:english_lowercase":"LowercaseLettersEnglishChecker",
 "detectable_format:number_bullet_lists":"BulletListChecker",
 "keywords:existence":"KeywordChecker",
 "detectable_format:json_format":"JsonFormat",
 "length_constraints:number_paragraphs":"ParagraphChecker",
 "punctuation:no_comma":"CommaChecker",
 "startend:quotation":"QuotationChecker",
 "detectable_format:number_highlighted_sections":"HighlightSectionChecker",
 "startend:end_checker":"EndChecker",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verify(data, expected):
    if sha(data) != expected:
        raise ValueError("Source does not match frozen digest")
    return data


def serialized(rows):
    return "".join(json.dumps(r, ensure_ascii=False, sort_keys=True)+"\n" for r in rows).encode()


def grams(text):
    items = re.findall("[a-z0-9]+", text.casefold())
    return {tuple(items[j:j+12]) for j in range(len(items)-11)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--local", type=Path, help="directory with frozen_rules.py and upstream.json")
    args = ap.parse_args()
    prompts, keys, _ = generate.generate()
    v = verify(serialized(prompts), "9dd2e6cf59d4240d15e0aa0445e18a352bfff87a68603aff4b678cfd7c3a0768")
    k = verify(serialized(keys), "9e097fb9435bcb1b07f6f1406bb880d5032f2bf003223419c7bcb02c1f069923")
    if args.local:
        bundle = json.loads((args.local / "upstream.json").read_text())
        rules = (args.local / "frozen_rules.py").read_bytes()
    else:
        rules = urlopen(SOURCE, timeout=60).read()

    def google(name, digest):
        data = bundle[name].encode() if args.local else urlopen(UPSTREAM + name, timeout=60).read()
        return verify(data, digest)

    source = google("instructions.py", "81a1896440b672465bb9c912ea8acdad8390d3b488e48de4e4fa38a1ee43177c")
    raw = google("data/input_data.jsonl", "86ea91641ee9e6b891330f3f019e82c481abddbdea5945106df1dfe59757fbc2")
    old = [json.loads(row)["prompt"] for row in raw.splitlines()]
    old_grams = set().union(*(grams(text) for text in old))
    if len(old) != 541 or any(p["prompt"] in old or grams(p["prompt"]) & old_grams for p in prompts):
        raise ValueError("Original prompt overlap")
    names = set(CLASSMAP.values()) | {"Instruction"}
    tree = ast.parse(source)
    tree.body = [c for c in tree.body if isinstance(c, ast.ClassDef) and c.name in names]
    registry = globals().copy()
    exec(compile(tree, "pinned_instructions.py", "exec"), registry)
    # The verified rule is a pure string generator with no score or answer inputs.
    isolated = {}
    exec(compile(verify(rules, RULE), "frozen_rules.py", "exec"), isolated)
    outputs = [isolated["generate"](p["prompt"]) for p in prompts]
    report = {"prompt_sha256": sha(v), "gold_sha256": sha(k), "rule_sha256": RULE,
              "distinct_outputs": len(set(outputs)), "seeds": {}, "rows": []}
    for seed in range(5):
        random.seed(seed)
        langdetect.DetectorFactory.seed = seed
        totals = collections.Counter()
        for p, key, response in zip(prompts, keys, outputs):
            iid = key["instruction_id_list"][0]
            checker = registry[CLASSMAP[iid]](iid)
            checker.build_description(**key["kwargs"][0])
            strict = bool(response.strip()) and bool(checker.check_following(response))
            content = generate.check_content(key, response)["passed"]
            ref = key["reference_response"]
            if (not checker.check_following(ref) or not generate.check_content(key, ref)["passed"]
                    or generate.independent_truth(key["task_spec"]) != key["gold"] or key["id"] != p["id"]):
                raise ValueError("Reference or task mismatch: " + p["id"])
            totals.update({"strict": int(strict), "content": int(content), "both": int(strict and content)})
            if seed == 0:
                report["rows"].append({"id": p["id"], "family": key["family"], "format": key["format"],
                                       "strict": strict, "content": content, "raw_value_present":
                                       str(key["gold"]).casefold() in response.casefold(),
                                       "response_sha256": sha(response.encode())})
        report["seeds"][seed] = dict(totals)
    report["format_counts"] = {fmt: sum(r["strict"] for r in report["rows"] if r["format"] == fmt)
                               for fmt in sorted({r["format"] for r in report["rows"]})}
    # Replay the separate review after the primary checker has scored all rows.
    import blind
    rng = random.Random(250312)
    cross = collections.Counter()
    for p, key, response in zip(prompts, keys, outputs):
        truth, _, kind = blind.solve(p["prompt"])
        if truth != key["gold"]:
            raise ValueError(p["id"])
        batch = [(response, "rule"), (key["reference_response"], "reference")]
        rng.shuffle(batch)
        votes = [blind.substantive(text, truth, kind)[0] for text, _ in batch]
        for (_, label), vote in zip(batch, votes):
            cross[label + "_" + str(vote)] += 1
    report["second_check"] = dict(cross)
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
