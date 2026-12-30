"""Audit MMVP CSV versions with Python 3.8+. No images or model calls."""
import csv
import hashlib
import io
from collections import Counter
from urllib.request import urlopen

VERSIONS = {
    "0451296cabccced0c6c70718d7becb3e3264e223":
        "19c1ab2a76da8a44449a1b74b8809f386088372dc7690edfc78d0b5668454c4c",
    "37eafecab8a3940c50c2ade5b36de69dbc99a8cf":
        "f10b751410b678f8c922124c2b6dd0d6370d78d3dffc9e83458d109b0746e12f",
}


def audit(revision, digest):
    url = f"https://huggingface.co/datasets/MMVP/MMVP/resolve/{revision}/Questions.csv"
    with urlopen(url, timeout=60) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Unexpected CSV digest for {revision}")

    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""))
    index = reader.fieldnames[0]  # First release uses "lndex" instead of "Index".
    rows = list(reader)
    if [int(r[index]) for r in rows] != list(range(1, 301)):
        raise ValueError("Unexpected row count or IDs")

    # Predict from one-based position alone, then compare with the answer key.
    predictions = ["(a)" if i % 2 else "(b)" for i in range(1, len(rows) + 1)]
    labels = [r["Correct Answer"] for r in rows]
    prompts = [(r["Question"], r["Options"]) for r in rows]
    starts = range(0, len(rows), 2)
    keep = [j for j in starts if j + 1 not in (99, 279)]

    def pairs(pred, subset):
        return sum(pred[j:j+2] == labels[j:j+2] for j in subset)

    print(revision, "SHA-256 OK")
    print("matching rows:", sum(x == y for x, y in zip(predictions, labels)))
    print("matching pairs:", pairs(predictions, starts), "of", len(starts))
    print("excluding disputed pairs:", pairs(predictions, keep), "of", len(keep))
    print("distinct prompts:", len(Counter(prompts)))
    print("pairs with identical prompts:", sum(prompts[j] == prompts[j+1] for j in starts))
    print("constant A pairs:", pairs(["(a)"] * len(rows), starts))
    # Reverse the presentation within each pair, then restore original IDs.
    restored = []
    for j in starts:
        restored.extend([predictions[j + 1], predictions[j]])
    print("reversed order within every pair:", pairs(restored, starts))


if __name__ == "__main__":
    for version, sha256 in VERSIONS.items():
        audit(version, sha256)
