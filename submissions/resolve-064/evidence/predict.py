"""Create SQuAD 2.0 predictions without consulting annotations. See README for pinned inputs."""
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np
import torch
from transformers import BertForQuestionAnswering, BertTokenizerFast


def verify(path, digest):
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(str(path))


def predict(root, model_dir):
    verify(root / "dev.json", "80a5225e94905956a6446d296ca1093975c4d3b3260f1d6c8f68bc2ab77182d8")
    verify(model_dir / "config.json", "936a20e33faf38d314c83f100f709daafd556790ca62223e3c3702ddd2b8bf4a")
    verify(model_dir / "vocab.txt", "07eced375cec144d27c900241f3e339478dec958f92fddbc551f295c992038a3")
    verify(model_dir / "model.safetensors", "85de102568316fe22c76f686893a1cca0df6fee00f432fd0f5600b649bce8649")
    data = json.loads((root / "dev.json").read_bytes())["data"]
    items = [(q["id"], q["question"], p["context"]) for a in data
             for p in a["paragraphs"] for q in p["qas"]]
    torch.set_num_threads(3)
    tokenizer = BertTokenizerFast(vocab_file=str(model_dir / "vocab.txt"), do_lower_case=True)
    model = BertForQuestionAnswering.from_pretrained(
        model_dir, use_safetensors=True, local_files_only=True, attn_implementation="eager"
    ).eval()
    preds, probs = {}, {}
    for base in range(0, len(items), 32):
        batch = items[base:base + 32]
        inputs = tokenizer([x[1] for x in batch], [x[2] for x in batch],
                           truncation="only_second", max_length=384, stride=128, padding=True,
                           return_offsets_mapping=True, return_overflowing_tokens=True, return_tensors="pt")
        index = inputs.pop("overflow_to_sample_mapping").tolist()
        offsets = inputs.pop("offset_mapping").numpy()
        with torch.inference_mode():
            outputs = model(**inputs)
        best, null = {}, {}
        for w, i in enumerate(index):
            s = outputs.start_logits[w].numpy().astype(float)
            e = outputs.end_logits[w].numpy().astype(float)
            null[i] = min(null.get(i, math.inf), s[0] + e[0])
            ids = np.flatnonzero([t == 1 for t in inputs.sequence_ids(w)])
            ends = ids[:, None] + np.arange(30)
            valid = ends <= ids[-1]
            scores = s[ids, None] + e[np.minimum(ends, ids[-1])]
            scores[~valid] = -np.inf
            r, c = np.unravel_index(scores.argmax(), scores.shape)
            if i not in best or scores[r, c] > best[i][0]:
                left, right = offsets[w, ids[r], 0], offsets[w, ends[r, c], 1]
                best[i] = scores[r, c], batch[i][2][left:right]
        for i, (key, _, _) in enumerate(batch):
            score, text = best[i]
            preds[key] = text
            probs[key] = 1 / (1 + math.exp(score - null[i]))
    if len(probs) != 11873:
        raise ValueError("incomplete dev set")
    for name, obj in [("answers", preds), ("prob", probs)]:
        (root / (name + ".json")).write_text(json.dumps(obj), encoding="utf8")
    print(len(probs), "questions,", len(set(probs.values())), "unique rejection scores")


if __name__ == "__main__":
    predict(Path(sys.argv[1]), Path(sys.argv[2]))
