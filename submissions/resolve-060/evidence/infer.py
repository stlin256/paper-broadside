"""Re-score SugarCrepe ADD with both OpenAI CLIP patch sizes; local files only."""
import csv
import hashlib
import io
import json
from pathlib import Path
import sys
import zipfile

from PIL import Image
import torch
from transformers import CLIPModel, CLIPImageProcessor, CLIPTokenizerFast


def check(path, expected):
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != expected:
            raise ValueError(str(path))


@torch.inference_mode()
def run(root, models, patch):
    torch.set_num_threads(3)
    folder = models / ("clip" + patch)
    digest = {
        "32": "99d28a652e6ec46629ab7047a0ac82c69b1fe11e0ce672c43af65d3a9a3fc05d",
        "16": "846bf12e84b91c2a65b44833a915241443b39356f1000ac1345c61d7bf8a209e",
    }
    check(folder / "model.safetensors", digest[patch])
    check(models / "val2017.zip", "4f7e2ccb2866ec5041993c9cf2a952bbed69647b115d0f74da7ce8f4bef82f05")
    model = CLIPModel.from_pretrained(folder, use_safetensors=True, local_files_only=True,
                                      attn_implementation="sdpa").eval()
    processor = CLIPImageProcessor.from_pretrained(folder, local_files_only=True)
    tokenizer = CLIPTokenizerFast.from_pretrained(folder, local_files_only=True)
    examples = []
    for task in ("add_obj", "add_att"):
        rows = json.loads((root / "data" / (task + ".json")).read_bytes())
        examples.extend((task, key, row) for key, row in rows.items())
    with zipfile.ZipFile(models / "val2017.zip") as z, (root / ("clip" + patch + ".csv")).open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["task", "key", "correct"])
        for i in range(0, len(examples), 16):
            batch = examples[i:i+16]
            images, captions = [], []
            for task, key, row in batch:
                images.append(Image.open(io.BytesIO(z.read("val2017/" + row["filename"]))).convert("RGB"))
                captions.extend([row["caption"], row["negative_caption"]])
            image_input = processor(images=images, return_tensors="pt")
            text = tokenizer(captions, padding=True, return_tensors="pt")
            if text["input_ids"].shape[1] > 77:
                raise ValueError("overlong caption")
            v = torch.nn.functional.normalize(model.get_image_features(**image_input), dim=-1)
            t = torch.nn.functional.normalize(model.get_text_features(**text), dim=-1)
            margins = (v * (t[::2] - t[1::2])).sum(-1).tolist()
            for (task, key, _), m in zip(batch, margins):
                writer.writerow([task, key, int(m > 0)])
            if i % 320 == 0:
                f.flush()
                print("ViT-B/" + patch, i + len(batch), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
