import ast
import json
import platform
import random
import re
import string
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from urllib.request import urlopen

import numpy as np
import scipy
import tokenizers
from scipy.special import zeta
from tokenizers import Tokenizer

RULER = "https://raw.githubusercontent.com/NVIDIA/RULER"
REVISIONS = {
    "2024": "4f6507ee054935417007791211b1f33e2fa2ab68",
    "current": "db43f92ff634bbce1c33d1fb15858aec4bba509a",
}
TOKENIZER_URL = (
    "https://huggingface.co/openai-community/gpt2/resolve/"
    "607a30d783dfa663caf39e06633721c8d4cfcd7e/tokenizer.json"
)
SNAPSHOT_URL = (
    "https://huggingface.co/datasets/sxiong/DHSA_RULER/resolve/"
    "ef385df235486f995dace7e937c3219a2424e0e7/4096/fwe.jsonl"
)
GENERATOR_SEED = 42
CONTROL_SEED = 20261230
CALIBRATION = 25
CODE_WORD = re.compile(r"[a-z]{6}")


def fetch(url):
    with urlopen(url, timeout=30) as response:
        return response.read().decode("utf-8")


def upstream_function(source, name, namespace):
    nodes = [
        node for node in ast.parse(source).body
        if isinstance(node, ast.FunctionDef) and node.name == name
    ]
    if len(nodes) != 1:
        raise ValueError(f"Expected one upstream definition of {name}")
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "<pinned RULER>", "exec"), namespace)
    return namespace[name]


def fwe_task(source):
    tasks = next(
        node.value for node in ast.parse(source).body
        if isinstance(node, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "TASKS" for t in node.targets)
    )
    return ast.literal_eval(tasks)["freq_words_extraction"]


def generated_rows(source, task, tokenizer, cap, n):
    args = SimpleNamespace(random_seed=GENERATOR_SEED, template=task["template"] + task["answer_prefix"])
    budget_tokenizer = SimpleNamespace(
        text_to_tokens=lambda text: tokenizer.encode(text, add_special_tokens=False).ids
    )
    generate = upstream_function(source, "generate_input_output", {
        "args": args, "random": random, "string": string, "np": np,
        "zeta": zeta, "TOKENIZER": budget_tokenizer,
    })
    prefix, suffix = args.template.split("{context}")
    random.seed(GENERATOR_SEED)
    options = {"vocab_size": cap // 50, "incremental": cap // 32}
    _, _, initial_size = generate(cap, **options)
    for _ in range(n):
        text, refs, _ = generate(cap, num_words=initial_size, **options)
        if not (text.startswith(prefix) and text.endswith(suffix)):
            raise ValueError("Unexpected upstream prompt format")
        yield text[len(prefix):-len(suffix)].split(), refs


def snapshot_rows(text, task):
    prefix, suffix = task["template"].split("{context}")
    for index, line in enumerate(text.splitlines()):
        row = json.loads(line)
        before, start, rest = row["input"].partition(prefix)
        context, end, _ = rest.partition(suffix)
        if row["index"] != index or not (start and end) or "Question:" in before:
            raise ValueError("Unexpected snapshot row order or prompt format")
        yield context.split(), row["outputs"]


def evaluate(rows, score):
    positions = {}
    calibration_labels, heldout_labels = set(), set()
    original, shuffled, counted, gold = [], [], [], []
    coverage = exact = shuffled_exact = counted_exact = 0
    lengths = Counter()
    rng = random.Random(CONTROL_SEED)

    for index, (words, refs) in enumerate(rows):
        target = frozenset(refs)
        if index < CALIBRATION:
            if len(words) not in positions:
                positions[len(words)] = tuple(words.index(ref) for ref in refs)
            calibration_labels.add(target)
            continue

        frequencies = Counter(words)
        del frequencies["..."]
        ranked = frequencies.most_common(4)
        if (
            len(refs) != 3 or len(target) != 3 or len(ranked) != 4
            or ranked[2][1] <= ranked[3][1]
            or not all(CODE_WORD.fullmatch(w) for w in frequencies)
        ):
            raise ValueError("Expected numeric rank to give three distinct, untied code words")
        oracle = [word for word, _ in ranked[:3]]
        slots = positions.get(len(words), ())
        prediction = [words[i] for i in slots]
        reordered = words.copy()
        rng.shuffle(reordered)
        control = [reordered[i] for i in slots]

        lengths[len(words)] += 1
        heldout_labels.add(target)
        coverage += bool(slots)
        exact += target == set(prediction)
        shuffled_exact += target == set(control)
        counted_exact += target == set(oracle)
        original.append(" ".join(prediction))
        shuffled.append(" ".join(control))
        counted.append(" ".join(oracle))
        gold.append(refs)

    n = len(gold)
    print(f"n={n} covered={coverage} disjoint_label_sets={calibration_labels.isdisjoint(heldout_labels)}")
    print(f"  original: exact={exact}/{n} recall={score(original, gold):.2f}%")
    print(f"  reshuffled: exact={shuffled_exact}/{n} recall={score(shuffled, gold):.2f}%")
    print(f"  count oracle: exact={counted_exact}/{n} recall={score(counted, gold):.2f}%")
    print(f"  held-out word counts: {sorted(lengths.items())}")


def main():
    print(f"Python {platform.python_version()}, numpy {np.__version__}, scipy {scipy.__version__}, "
          f"tokenizers {tokenizers.__version__}", flush=True)
    paths = {
        "generator": "scripts/data/synthetic/freq_words_extraction.py",
        "task": "scripts/data/synthetic/constants.py",
        "scorer": "scripts/eval/synthetic/constants.py",
    }
    urls = {
        (label, name): f"{RULER}/{rev}/{path}"
        for label, rev in REVISIONS.items() for name, path in paths.items()
    }
    with ThreadPoolExecutor() as pool:
        sources = dict(zip(urls, pool.map(fetch, urls.values())))
        tokenizer = Tokenizer.from_str(fetch(TOKENIZER_URL))
        snapshot = pool.submit(fetch, SNAPSHOT_URL)
        for label, length, total in (
            ("2024", 4096, 500), ("current", 4096, 500),
            ("current", 32768, 250), ("current", 131072, 125),
        ):
            task = fwe_task(sources[label, "task"])
            cap = length if label == "2024" else length - task["tokens_to_generate"]
            score = upstream_function(sources[label, "scorer"], "string_match_all", {})
            print(f"\n{label} {length}: calibration={CALIBRATION} total={total}", flush=True)
            evaluate(generated_rows(sources[label, "generator"], task, tokenizer, cap, total), score)
        print(f"\nDHSA public 4096: calibration={CALIBRATION}", flush=True)
        evaluate(snapshot_rows(snapshot.result(), task), score)


if __name__ == "__main__":
    main()
