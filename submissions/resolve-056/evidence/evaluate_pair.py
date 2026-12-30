"""Anonymous MovieLens paired evaluation. No raw ratings, titles, or outputs printed."""
import argparse
from collections import Counter, defaultdict
import json
from math import sqrt
from pathlib import Path
import random

import movie_pairing as mp


def summary(pairs, predictions):
    tally = Counter()
    for p, (a, b) in zip(pairs, predictions, strict=True):
        x, y = p["target_a"], p["target_b"]
        if x == y:
            raise ValueError("same label within pair")
        hits = int(a == x) + int(b == y)
        tally["correct"] += hits
        tally["both"] += hits == 2
        tally["changed"] += a != b
        tally["both_reversed"] += a == y and b == x
        tally["neither"] += hits == 0
        tally["pairs"] += 1
    return dict(tally)


def neural(model_dir):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    from hashlib import file_digest
    with (model_dir / "model.safetensors").open("rb") as f:
        if file_digest(f, "sha256").hexdigest() != "fdf756fa7fcbe7404d5c60e26bff1a0c8b8aa1f72ced49e7dd0210fe288fb7fe":
            raise ValueError("Qwen checkpoint")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    tok = AutoTokenizer.from_pretrained(model_dir, local_files_only=True)
    model = AutoModelForCausalLM.from_pretrained(model_dir, local_files_only=True, use_safetensors=True,
                                               dtype=torch.float16, attn_implementation="sdpa").eval()
    ids = [tok.encode(c, add_special_tokens=False) for c in "ABCD"]
    if any(len(t) != 1 for t in ids):
        raise ValueError("not one-token alternatives")

    @torch.inference_mode()
    def predict(prompt):
        tokens = tok.apply_chat_template([{"role": "user", "content": prompt}],
                                         tokenize=True, add_generation_prompt=True, return_tensors="pt")
        logits = model(input_ids=tokens, use_cache=False, logits_to_keep=1).logits[0, -1, [t[0] for t in ids]]
        if not torch.isfinite(logits).all():
            raise ValueError("nonfinite score")
        return "ABCD"[int(logits.argmax())]
    return predict


def recommend(pairs, selected, movies, positive):
    # Exclude every selected profile in this selection from cosine fitting.
    excluded = {u for pair in selected for u in pair}
    liked_by = defaultdict(set)
    for u, likes in positive.items():
        if u not in excluded:
            for m in likes:
                liked_by[movies[m]].add(u)
    def score(c, history):
        v = liked_by[c["title"]]
        if history is None:
            return len(v)
        return sum(len(v & liked_by[h]) / sqrt(len(v) * len(liked_by[h]))
                   for h in history if v and liked_by[h])

    def choose(p, history):
        return max(p["choices"], key=lambda c: score(c, history))["label"]
    return {name: summary(pairs, [(choose(p, p["liked_a"] if use else None),
                                    choose(p, p["liked_b"] if use else None)) for p in pairs])
            for name, use in [("popularity", False), ("cosine", True)]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source_zip", type=Path)
    ap.add_argument("--model", type=Path)
    args = ap.parse_args()
    if not __debug__:
        raise RuntimeError("Keep assertions enabled")
    movies, popularity, positive, negative, _ = mp.load(args.source_zip)
    eligible = mp.eligible_pairs(positive, negative)
    shuffled = list(eligible)
    random.Random(mp.SEED).shuffle(shuffled)
    groups = {"seeded_disjoint": mp.choose_disjoint(shuffled, 20),
              "deterministic_disjoint": mp.choose_disjoint(eligible, 20)}
    print("eligible, repeated pairs:", len(eligible), len(set.intersection(*map(set, groups.values()))))
    predict = neural(args.model) if args.model else None
    for name, selected in groups.items():
        pairs, _ = mp.build(selected, name, movies, popularity, positive, negative)
        titles = {c["title"] for p in pairs for c in p["choices"]}
        titles.update(t for p in pairs for t in p["liked_a"] + p["liked_b"])
        occurrences = Counter(movies.values())
        if len(pairs) != 20 or not all(occurrences[t] == 1 for t in titles):
            raise ValueError("ambiguous title or incomplete group")
        for p in pairs:
            if p["prompt_a"].split("Options:")[-1] != p["prompt_b"].split("Options:")[-1]:
                raise ValueError("unmatched choices")
        scores = recommend(pairs, selected, movies, positive)
        if predict:
            guesses = [(predict(p["prompt_a"]), predict(p["prompt_b"])) for p in pairs]
            scores["qwen"] = summary(pairs, guesses)
        print(name, json.dumps(scores, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
