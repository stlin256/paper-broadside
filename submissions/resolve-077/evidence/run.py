"""One image per fresh model call, raw MMVP data from a bare git + LFS checkout."""
import csv
import hashlib
import io
import json
from pathlib import Path
import random
import subprocess
import sys
import tarfile

from PIL import Image
import torch
from transformers import AutoProcessor, Idefics3ForConditionalGeneration

REV = "37eafecab8a3940c50c2ade5b36de69dbc99a8cf"


def examples(repo):
    data = subprocess.check_output(["git", "--git-dir", str(repo), "archive", REV,
                                    "Questions.csv", "MMVP Images"])
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        raw = archive.extractfile("Questions.csv").read()
        if hashlib.sha256(raw).hexdigest() != "f10b751410b678f8c922124c2b6dd0d6370d78d3dffc9e83458d109b0746e12f":
            raise ValueError("CSV")
        rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
        if [int(r["Index"]) for r in rows] != list(range(1, 301)):
            raise ValueError("Index")
        for i, row in enumerate(rows, 1):
            raw = archive.extractfile(f"MMVP Images/{i}.jpg").read()
            if raw.startswith(b"version https://git-lfs"):
                h = raw.decode().split("oid sha256:")[1].split()[0]
                raw = (repo / "lfs" / "objects" / h[:2] / h[2:4] / h).read_bytes()
                if hashlib.sha256(raw).hexdigest() != h:
                    raise ValueError("Image digest")
            im = Image.open(io.BytesIO(raw)).convert("RGB")
            yield im, row["Question"] + " " + row["Options"], row["Correct Answer"]


def summary(gold, choices):
    ok = [letter == expected for letter, expected in zip(choices, gold)]
    return {"rows": sum(ok), "pairs": sum(x and y for x, y in zip(ok[::2], ok[1::2])),
            "first_option": choices.count("(a)")}


@torch.inference_mode()
def run(repo, weights):
    with (weights / "model.safetensors").open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != "74dea5904032e5ae99a2e0eef5179e6ac0f1dedc3ab0c7c2a5d4d387c843203e":
            raise ValueError("Model checksum")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    model = Idefics3ForConditionalGeneration.from_pretrained(
        weights, local_files_only=True, use_safetensors=True, attn_implementation="sdpa"
    ).eval()
    processor = AutoProcessor.from_pretrained(weights, local_files_only=True)
    processor.image_processor.do_image_splitting = False
    processor.image_processor.size = {"longest_edge": 512}
    tokens = [processor.tokenizer.encode(s, add_special_tokens=False) for s in (" A", " B")]
    if any(len(t) != 1 for t in tokens) or tokens[0] == tokens[1]:
        raise ValueError(tokens)
    token_ids = [t[0] for t in tokens]
    items = list(examples(repo))
    gold = [g for _, _, g in items]
    shuffled = list(range(len(items)))
    random.Random(20261230).shuffle(shuffled)
    original = list(range(len(items)))
    results, decisions = {}, {}
    trace = Path(sys.argv[3]).open("x") if len(sys.argv) > 3 else None
    for condition, order in [("original", original), ("shuffled", shuffled), ("explicit_id", original)]:
        choices = [None] * len(order)
        for j, i in enumerate(order):
            image, text, _ = items[i]
            if condition == "explicit_id":
                text = f"Question ID: {i + 1}\n" + text
            request = [{"role": "user", "content": [
                {"type": "image"},
                {"type": "text", "text": text + "\nAnswer with A or B only."}]}]
            prompt = processor.apply_chat_template(request, add_generation_prompt=True, tokenize=False)
            batch = processor(text=prompt, images=[image], return_tensors="pt")
            logits = model(**batch, use_cache=False, logits_to_keep=1).logits[0, -1, token_ids]
            if not torch.isfinite(logits).all():
                raise ValueError("Nonfinite logits")
            choices[i] = ("(a)", "(b)")[int(logits.argmax())]
            if trace is not None:
                print(condition, j, i, choices[i], *logits.tolist(), file=trace, flush=True)
            if (j + 1) % 100 == 0:
                print(condition, j + 1, file=sys.stderr, flush=True)
        results[condition] = summary(gold, choices)
        decisions[condition] = choices
        results[condition]["changed_rows_vs_original"] = sum(
            x != y for x, y in zip(choices, decisions["original"]))
        results[condition]["digest"] = hashlib.sha256("".join(choices).encode()).hexdigest()
    results["prefix_control"] = {
        "original": summary(gold, ["(a)", "(b)"] * 150),
        "shuffled": summary(gold, ["(a)" if shuffled.index(i) % 2 == 0 else "(b)" for i in original])
    }
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
