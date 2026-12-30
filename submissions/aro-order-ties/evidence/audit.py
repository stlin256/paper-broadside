"""Offline audit of ARO Order. Print aggregate counts and digests only."""

from collections import Counter
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
import random
import sys

import nltk
import numpy as np
import spacy

# (input bytes, seed-1 candidate matrix from the pinned ARO constructors)
CHECKS = {
    "coco_karpathy_test.json": (
        "5b202a235ee2a4e13f82b984ef9293b8e2d34f9b1f92147bf8340580f20faf15",
        "7b716b9b0889d1aeb7bcfcb147913033466b65569fc00f10036c6fe663b42c60",
    ),
    "flickr30k_test.json": (
        "5d2a8e7365ff2220cf885e3fb656dd33b72b3a8f8c761067deebb0b22718806d",
        "e6f2e48fb764d476f2f5ba10e46fbfb433a6ee8080b27398cc88dce040b18afd",
    ),
}
PUNCTUATION = str.maketrans({char: " " for char in '.!"()*#:;~'})


def clean(text):
    return " ".join(text.lower().translate(PUNCTUATION).split()[:30])


def score(candidate):
    return -len(candidate.split())


def unshuffled_scores(item):
    original, tokens, _, chunks = item
    tagged = clean(" ".join(tokens))
    chunked = clean(" ".join(word for block in chunks for word in block))
    return [score(original), score(tagged), score(tagged), score(chunked), score(chunked)]


def prepare(doc):
    groups = {"noun": [], "adj": [], "other": []}
    for token in doc:
        if token.tag_ in {"NN", "NNS", "NNP", "NNPS"}:
            key = "noun"
        elif token.tag_ in {"JJ", "JJR", "JJS"}:
            key = "adj"
        else:
            key = "other"
        groups[key].append(token.i)
    words = nltk.word_tokenize(doc.text)
    chunks = [words[i:i + 3] for i in range(0, len(words), 3)]
    return clean(doc.text), [t.text for t in doc], groups, chunks


def rebuild(items, seed):
    # Both generators restart for each dataset. Tagging and tokenization do not depend on the seed.
    rng, py = np.random.RandomState(seed), random.Random(seed)
    for original, tokens, groups, chunks in items:
        options = [original]
        for keys in (("noun", "adj"), ("other",)):
            shuffled = tokens.copy()
            for key in keys:
                indices = groups[key]
                for dst, src in zip(indices, rng.permutation(indices)):
                    shuffled[dst] = tokens[src]
            options.append(clean(" ".join(shuffled)))

        within = [chunk.copy() for chunk in chunks]
        for chunk in within:
            py.shuffle(chunk)
        across = chunks.copy()
        py.shuffle(across)
        for variant in (within, across):
            options.append(clean(" ".join(word for block in variant for word in block)))
        yield options


def report(label, scores):
    top = scores == scores.max(axis=1, keepdims=True)
    wins = top[:, 0]
    sizes = top.sum(axis=1)
    counts = Counter(sizes[wins].tolist())
    # Track the positive slot through every permutation, including duplicates.
    hits = 0
    for order in permutations(range(5)):
        predicted = scores[:, order].argmax(axis=1)
        hits += int((predicted == order.index(0)).sum())
    # Of the 120 orders, exactly 120/k put the positive first among k joint winners.
    expected_hits = sum(count * (120 // k) for k, count in counts.items())
    first = int((scores.argmax(axis=1) == 0).sum())
    if first != wins.sum() or hits != expected_hits:
        raise ValueError("Inconsistent tie accounting")
    total = 120 * len(scores)
    print(f"{label} N={len(scores)} first={first} k={dict(sorted(counts.items()))} "
          f"permuted={hits}/{total} ({hits / total:.6%})")


def audit(folder, nlp):
    for filename, (source_hash, option_hash) in CHECKS.items():
        raw = (folder / filename).read_bytes()
        if sha256(raw).hexdigest() != source_hash:
            raise ValueError(f"Unexpected input file: {filename}")
        captions = [s for record in json.loads(raw) for s in record["caption"]]
        items = [prepare(doc) for doc in nlp.pipe(captions, batch_size=64)]
        baseline = np.array([unshuffled_scores(item) for item in items])
        for seed in (1, 0, 2, 3, 4):
            rows = list(rebuild(items, seed))
            packed = json.dumps(rows, ensure_ascii=False, separators=(",", ":")).encode()
            digest = sha256(packed).hexdigest()
            print(f"{filename} seed={seed} sha256={digest}")
            if seed == 1 and digest != option_hash:
                raise ValueError("Seed 1 differs from the original ARO run. Check dependencies.")
            scores = np.array([[score(text) for text in row] for row in rows])
            print(f"score changes from word shuffling: {np.count_nonzero(scores != baseline)}/{scores.size}")
            distinct = np.array([len(set(row)) == 5 for row in rows])
            report("all", scores)
            report("distinct", scores[distinct])


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python audit.py DIRECTORY_WITH_BOTH_JSONS")
    audit(Path(sys.argv[1]), spacy.load("en_core_web_sm"))
