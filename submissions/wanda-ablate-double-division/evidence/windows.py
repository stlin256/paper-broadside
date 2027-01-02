"""Index the actual WikiText calibration windows without saving text or token IDs."""
import argparse
import csv
from hashlib import sha256
import os
from pathlib import Path
import random
import sys
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_wanda import verify_inputs, check


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("models", type=Path)
    ap.add_argument("data", type=Path)
    ap.add_argument("out", type=Path)
    arg = ap.parse_args()
    os.environ.update(HF_HUB_OFFLINE="1", TOKENIZERS_PARALLELISM="false",
                      HF_HUB_DISABLE_TELEMETRY="1")
    import pyarrow.parquet as pq
    from transformers import AutoTokenizer
    arg.out.mkdir(parents=True, exist_ok=False)
    with (arg.out / "windows.csv").open("x", newline="") as fout, \
            (arg.out / "windows.sha256").open("x") as fingerprints, \
            (arg.out / "tokens.csv").open("x", newline="") as lengths:
        row = csv.writer(fout, lineterminator="\n").writerow
        count = csv.writer(lengths, lineterminator="\n").writerow
        row(["model", "seed", "window", "first", "stop", "new_positions"])
        count(["model", "split", "rows", "tokens", "full_blocks", "tail"])
        for m, name in enumerate(["TinyLlama-1.1B-intermediate-step-1431k-3T", "open_llama_7b"]):
            root = arg.models / name
            verify_inputs(SimpleNamespace(data=arg.data, model=root))
            tok = AutoTokenizer.from_pretrained(str(root), use_fast=False, local_files_only=True)
            for split, label in enumerate(("test", "validation", "train")):
                p = arg.data / "wikitext-2-raw-v1" / (label + "-00000-of-00001.parquet")
                texts = pq.read_table(p, columns=["text"])["text"].to_pylist()
                ids = tok((" " if split == 2 else "\n\n").join(texts),
                          return_tensors="pt").input_ids.contiguous().numpy()
                n = ids.shape[1]
                check(ids.shape == (1, n) and ids.dtype.name == "int64", "token layout")
                count([m, split, len(texts), n, n // 2048, n % 2048])
                print(sha256(ids.tobytes()).hexdigest(), "", f"{m}/{label}", file=fingerprints)
                if split != 2:
                    continue
                for seed in range(1 + m):
                    tag = "cal" if seed == 0 else "cal1"
                    rng, seen = random.Random(seed), set()
                    for i in range(128):
                        start = rng.randint(0, n-2048-1)
                        stop = start + 2048
                        prior = len(seen)
                        seen.update(range(start, stop))
                        row([m, seed, i, start, stop, len(seen)-prior])
                        h = sha256(ids[:, start:stop].tobytes()).hexdigest()
                        print(h, "", f"{m}/{tag}-{i}", file=fingerprints)
                    print(m, "seed", seed, "128 windows of 2048, distinct training positions", len(seen))


if __name__ == "__main__":
    main()
