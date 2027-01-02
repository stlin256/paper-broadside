"""Audit Sun et al. (2026), SonicBench v1, Appendix I, Tables 3, 13 and 14.
Python 3.11+ and Poppler pdftotext. Run without -O. Only metadata and public
results are needed. No online model, original audio or author code is run.
SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""
import argparse
import csv
import hashlib
import json
import re
import subprocess
import sys
import tarfile
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen

GH = "a8abb0a1de148a4b14faa633e70c33bd5f7f30c4"
HF = "bc06e8f3509ebe89bea2fad04943ea35a269dc19"
ATTRS = ("pitch brightness loudness velocity duration tempo direction distance "
         "reverberation texture timbre counting").split()
# Match the 36 rows of Table 3 to result directories. The two task tables
# have different row orders, so they are subsequently joined by printed name.
SYSTEMS = """
BAT MU-LLaMA LLaMA-Omni audio_flamingo_3 GLM-4-Voice VITA-Audio
audio-flamingo_2 Voxtral LLaMA-Omni2 SALMONN Baichuan-Audio Qwen2-Audio
r1-aqa Step-Audio2 MiMo-Audio dasheng-lm Kimi-Audio GPT4o_audio
mellow GAMA audio-flamingo_2_Sound-CoT audio_flamingo_3_think_mode
r1-aqa_think_mode Step-Audio2_think Audio-Reasoner step_audio_r1
MiMo-Audio_think_mode VITA OpenOmni Baichuan-Omni-1.5 HumanOmni Ming
Ola Qwen2.5-Omni Qwen3-Omni Gemini""".split()
PATTERNS = [re.compile(pattern, re.I) for pattern in (
    r"^\s*([ab])\s*[.)]?\s*$",
    r"\boption\s*[:\-]?\s*([ab])\b",
    r"\banswer\s*[:\-]?\s*([ab])\b",
    r"^\s*\(?\s*([ab])\s*\)?\s*$",
    r"\b([ab])\b",
)]
LINE = re.compile(r"(?:\A|\n)[ \t]*([AB])[ \t]*\Z")
CLAUSE = re.compile(r"(?i:\banswer\s+is)\s*:?\s*([AB])[.!]?\s*\Z")
ARTICLE = re.compile(r"a [a-z]{2,}\b")


def download(path, url):
    if path.exists():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(4):
        try:
            with urlopen(url, timeout=90) as f:
                data = f.read()
            path.write_bytes(data)
            return path
        except OSError:
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)


def fingerprint(files):
    digest = hashlib.sha256()
    for name in sorted(files):
        digest.update(name.encode() + b"\0" + hashlib.sha256(files[name]).digest())
    return digest.hexdigest()


def inputs(cache, verify_labels):
    pdf = download(cache / "paper.pdf", "https://arxiv.org/pdf/2601.11039v1")
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == (
        "127d68c2ddd9af7f18745ffe48389ba28493886d6aa8b22c0ead8ecb90e897ef")
    pages = subprocess.check_output(["pdftotext", "-layout", str(pdf), "-"]).decode().split("\f")
    archive = download(cache / "results.tgz",
                       f"https://codeload.github.com/EIT-NLP/SonicBench/tar.gz/{GH}")
    files = {}
    with tarfile.open(archive, "r:gz") as tar:
        for member in tar:
            if member.isfile() and "/Results/" in member.name and member.name.endswith(".jsonl"):
                name = member.name.split("/Results/", 1)[1]
                files[name] = tar.extractfile(member).read()
    assert len(files) == 864 and fingerprint(files) == (
        "12d2d691fab9a1a682225eeda4209ee2d33d1db816599850e9f92678fb4ac579")
    lookup = {}
    if verify_labels:
        names = sorted({Path(f).stem + ".json" for f in files})

        def obtain(name):
            url = f"https://huggingface.co/datasets/YirongSun/SonicBench/resolve/{HF}/json/{name}"
            return download(cache / "labels" / name, url).read_bytes()

        with ThreadPoolExecutor(4) as pool:
            labels = dict(zip(names, pool.map(obtain, names)))
        assert len(labels) == 24 and fingerprint(labels) == (
            "310a96c2c27b7b3427bfcd2693d77ce619bf2394fb8b9646690d8493155104c8")
        for name, raw in labels.items():
            lookup[Path(name).stem] = [(Path(r["voice"][0]).name, r["conversations"][1]["value"])
                                       for r in json.loads(raw)]
    return pages, files, lookup


def table(page):
    result = {}
    for line in page.splitlines():
        parts = line.split()
        if len(parts) <= 13 or not all(re.fullmatch(r"[01]\.\d\d", x) for x in parts[-13:]):
            continue
        name = " ".join(parts[:-13])
        if name in {"Random Guess", "Human"}:
            continue
        if name == "MiMo-Audio-Instruct":
            name = "MiMo-Audio"
        result[name] = [int(x.replace(".", "")) for x in parts[-13:]]
    assert len(result) == 36
    return result


def baseline(text):
    # Apply direct and punctuation-only acceptance checks to stripped text.
    # Fallback patterns search the original text and take the first occurrence.
    clean = text.strip().lower()
    for value in (clean, re.sub(r"[\[\]().,:;\-]", " ", clean).strip()):
        if value in ("a", "b"):
            return value.upper(), None
    for pattern in PATTERNS:
        m = pattern.search(text)
        if m:
            return m[1].upper(), (m if pattern is PATTERNS[-1] else None)
    return "", None


def score(row):
    text = row["prediction"]
    key = row["reference"]
    assert key in ("A", "B")
    pred, match = baseline(text)
    out = Counter(original=int(pred == key), abstain=int(not pred))
    last = LINE.search(text) or CLAUSE.search(text)
    final = last[1] if last else pred
    out["tail_all"] = int(final == key)
    out["tail_disagreements"] = int(final != pred)
    candidate = match and ARTICLE.match(text, match.start())
    if candidate:
        out["a_before_word"] = 1
        if len(PATTERNS[-1].findall(text)) == 1:
            out["only_a"] = 1
            out["only_a_hits"] = int(pred == key)
    if candidate and final != pred:
        assert pred == "A" and final == "B"
        out["line" if last.re is LINE else "clause"] = 1
        out["rescued" if final == key else "lost"] = 1
    out["narrow"] = out["original"] + out["rescued"] - out["lost"]
    out["sole_a_abstain"] = out["original"] - out["only_a_hits"]
    return out


def main(cache, verify_labels):
    pages, files, lookup = inputs(cache, verify_labels)
    overall = table(pages[6])
    tasks = {"comparison": table(pages[38]), "recog": table(pages[39])}
    assert all(set(t) == set(overall) for t in tasks.values())
    metrics = ("original abstain a_before_word line clause rescued lost narrow "
               "tail_disagreements tail_all only_a only_a_hits sole_a_abstain").split()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["directory", "n", *metrics, "matched_cells", "narrow_changed_cells"])
    total = Counter()
    for system, paper_name in zip(SYSTEMS, overall, strict=True):
        counts = Counter()
        for j, attr in enumerate(ATTRS):
            paired = 0
            for task in tasks:
                stem = attr + "_" + task
                file = system + "/" + stem + ".jsonl"
                rows = [json.loads(line) for line in files[file].splitlines() if line.strip()]
                ids = [(Path(r["audio_path"]).name, r["reference"]) for r in rows]
                assert len(rows) == 100 and ids == lookup.setdefault(stem, ids)
                cell = Counter()
                for i, row in enumerate(rows, 1):
                    obs = score(row)
                    cell.update(obs)
                    if system == "Gemini" and stem == "counting_comparison" and i in (77, 84):
                        print(file, i, "key", row["reference"], "old/new",
                              obs["original"], obs["narrow"], file=sys.stderr)
                assert cell["original"] == tasks[task][paper_name][j], file
                paired += cell["original"]
                counts.update(cell)
                counts["matched_cells"] += 1
                counts["narrow_changed_cells"] += int(cell["narrow"] != cell["original"])
            # Table 3 reports two decimals. Either tie direction is allowed.
            assert abs(paired - 2 * overall[paper_name][j]) <= 1
        assert abs(counts["original"] - 24 * overall[paper_name][-1]) <= 12
        total.update(counts)
        writer.writerow([system, 2400, *(counts[k] for k in metrics),
                         counts["matched_cells"], counts["narrow_changed_cells"]])
    writer.writerow(["TOTAL", 86400, *(total[k] for k in metrics),
                     total["matched_cells"], total["narrow_changed_cells"]])


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Do not disable the integrity checks with -O.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=Path("sonic-cache"))
    parser.add_argument("--labels", action="store_true",
                        help="also download and cross-check the 24 public question metadata files")
    args = parser.parse_args()
    main(args.cache.resolve(), args.labels)
