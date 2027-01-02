#!/usr/bin/env python3
"""Original paired WER audit. Uses reviewed, hash-pinned official normalizer modules.
No audio/model inference; hypotheses are explicitly constructed sign mutations.
"""

import argparse, csv, gzip, hashlib, json, re, sys, urllib.request
from types import ModuleType
from importlib.metadata import version as package_version
from io import TextIOWrapper, BytesIO
from collections import Counter
from pathlib import Path

HEAD = "86098128c0b4f24f0e2aa2994de830614b474227"
SOURCES = {
    "basic-paper.py": (
        "https://raw.githubusercontent.com/openai/whisper/b80bcf610d89960bc658b61af9c333fc6d978d78/whisper/normalizers/basic.py",
        "ad567b3a0e1d03ccc0c35fc746fd6830c35290fe4ed7674eb61ce157ba3d380d",
    ),
    "english.py": (
        f"https://raw.githubusercontent.com/openai/whisper/{HEAD}/whisper/normalizers/english.py",
        "d31a52685b5b42628ea4e3343c3a7925ce5b2f317e6c0ec4575677dd5c8b5d2c",
    ),
    "basic.py": (
        f"https://raw.githubusercontent.com/openai/whisper/{HEAD}/whisper/normalizers/basic.py",
        "4742eaa040e0657fa1247a1361e0d856c62317a43326ea59a40c2e9edd8d2c38",
    ),
    "english.json": (
        f"https://raw.githubusercontent.com/openai/whisper/{HEAD}/whisper/normalizers/english.json",
        "6607f948be9824d2e1b2fa2223cd94c06c45afa4e05ea0e3d5e1f2bdffde2465",
    ),
    "english-paper.py": (
        "https://raw.githubusercontent.com/openai/whisper/b80bcf610d89960bc658b61af9c333fc6d978d78/whisper/normalizers/english.py",
        "2898e4672aeefc9f44cb4de38c115cdf286f5b35ae321433467a7674ce8841d0",
    ),
    "english-fixed.py": (
        "https://raw.githubusercontent.com/openai/whisper/905b891ecc7751cef7e1dd9490d03ab945249c31/whisper/normalizers/english.py",
        "dfe484818ad44a717ec296976a7fe75cbcadc1d49262ac2a1f4111a5f197a98a",
    ),
    "asr_en.tsv.gz": (
        "https://dl.fbaipublicfiles.com/voxpopuli/annotations/asr/asr_en.tsv.gz",
        "0f8b33b51066cfc1f869e3d6ecadd95c1530824ca2d106366c8e525ff05a15d9",
    ),
}


def inputs(root, download):
    out = {}
    for name, (url, expected) in SOURCES.items():
        path = root / name
        if not path.exists() and download:
            with urllib.request.urlopen(url, timeout=120) as response:
                path.write_bytes(response.read())
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError(f"hash mismatch: {name}")
        out[name] = raw
    return out


def normalizer(folder, inputs, label, english):
    # Only load the two verified modules, without importing the speech model.
    name = "_audit_whisper_" + label
    pkg = ModuleType(name)
    pkg.__path__ = []
    sys.modules[name] = pkg
    base = "basic-paper.py" if label == "paper_2023" else "basic.py"
    for module, source in (("basic", base), ("english", english)):
        key = name + "." + module
        mod = ModuleType(key)
        mod.__package__ = name
        mod.__file__ = str(folder / source)
        sys.modules[key] = mod
        exec(compile(inputs[source], mod.__file__, "exec"), mod.__dict__)
    return sys.modules[name + ".english"].EnglishTextNormalizer()


def edits(a, b):
    aa, bb = a.split(), b.split()
    last = list(range(len(bb) + 1))
    for i, x in enumerate(aa, 1):
        row = [i]
        for j, y in enumerate(bb, 1):
            row.append(min(row[-1] + 1, last[j] + 1, last[j - 1] + (x != y)))
        last = row
    return last[-1]


def word(n):
    small = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
    tens = "zero ten twenty thirty forty fifty sixty seventy eighty ninety".split()
    if n < 20:
        return small[n]
    if n == 100:
        return "one hundred"
    return tens[n // 10] + (" " + small[n % 10] if n % 10 else "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", type=Path, required=True)
    ap.add_argument("--download", action="store_true")
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    args.inputs.mkdir(parents=True, exist_ok=True)
    data = inputs(args.inputs, args.download)
    norms = {
        k: normalizer(args.inputs, data, k, f)
        for k, f in [
            ("paper_2023", "english-paper.py"),
            ("main_2026", "english.py"),
            ("open_pr_2877", "english-fixed.py"),
        ]
    }
    counters = {k: Counter() for k in norms}
    examples = []
    for amount in range(2, 100):
        for unit in ["dollars", "pounds", "euros"]:
            for sign in ["minus", "negative"]:
                ref = f"the balance is {word(amount)} {unit}"
                hyp = f"the balance is {sign} {word(amount)} {unit}"
                for version, norm in norms.items():
                    c = counters[version]
                    c["constructed_sign_pairs"] += 1
                    c["zero_wer_wrong_sign"] += edits(norm(ref), norm(hyp)) == 0
                    c["raw_sign_insertion_detected"] += edits(ref, hyp) > 0
                    if sign == "minus":
                        c["different_amount_pairs"] += 1
                        c["zero_wer_different_amount"] += (
                            edits(norm(ref), norm(f"the balance is {word(amount + 1)} {unit}"))
                            == 0
                        )
                        c["equivalent_digit_word_pairs"] += 1
                        c["zero_wer_equivalent_digit_word"] += (
                            edits(norm(ref), norm(f"the balance is {amount} {unit}")) == 0
                        )
                    a = f"the balance is {word(amount)} units"
                    b = f"the balance is {sign} {word(amount)} units"
                    if unit == "dollars":
                        c["bare_number_sign_pairs"] += 1
                        c["zero_wer_wrong_sign_without_currency"] += edits(norm(a), norm(b)) == 0
                    if sign == "minus":
                        c["same_negative_meaning_pairs"] += 1
                        c["zero_wer_same_negative_meaning"] += (
                            edits(
                                norm(hyp),
                                norm("the balance is " + "negative" + f" {word(amount)} {unit}"),
                            )
                            == 0
                        )
                if amount == 5 and unit == "dollars" and sign == "minus":
                    examples.append(
                        {
                            "reference": a,
                            "constructed_hypothesis": b,
                            "outputs": {
                                k: {
                                    "reference": n(a),
                                    "hypothesis": n(b),
                                    "edits": edits(n(a), n(b)),
                                    "reference_words": len(n(a).split()),
                                }
                                for k, n in norms.items()
                            },
                        }
                    )
                    examples.append(
                        {
                            "reference": ref,
                            "constructed_hypothesis": hyp,
                            "outputs": {
                                k: {
                                    "reference": n(ref),
                                    "hypothesis": n(hyp),
                                    "edits": edits(n(ref), n(hyp)),
                                    "reference_words": len(n(ref).split()),
                                }
                                for k, n in norms.items()
                            },
                        }
                    )
    pattern = re.compile(
        r"\b[1-9]\d*(?:\.\d+)? (?:thousand |million |billion )?(?:dollars?|euros?|pounds?)\b", re.I
    )
    splits = Counter()
    real = []
    excluded = []
    with TextIOWrapper(
        gzip.GzipFile(fileobj=BytesIO(data["asr_en.tsv.gz"])), encoding="utf-8"
    ) as f:
        for rownum, row in enumerate(csv.DictReader(f, delimiter="|"), 2):
            split = row["split"]
            if split not in ["train", "dev", "test"]:
                continue
            splits[split] += 1
            ref = row["original_text"]
            for m in pattern.finditer(ref):
                if re.match(r"euro area\b", ref[m.end() - 4 :], re.I):
                    excluded.append(
                        {
                            "source_line_1_based": rownum,
                            "split": split,
                            "reason": "euro area counts countries, not money",
                        }
                    )
                    continue
                # Whole reference is unchanged except one explicitly inserted sign word.
                hyp = ref[: m.start()] + "minus " + ref[m.start() :]
                real.append(
                    {
                        "source_line_1_based": rownum,
                        "split": split,
                        "amount_span": m.group(),
                        "reference_sha256": hashlib.sha256(ref.encode()).hexdigest(),
                        "hypothesis_is_constructed": True,
                        "raw_edits": edits(ref, hyp),
                        "outputs": {
                            k: {
                                "normalized_edits": edits(n(ref), n(hyp)),
                                "normalized_reference_words": len(n(ref).split()),
                            }
                            for k, n in norms.items()
                        },
                    }
                )
    report = {
        "runtime": {
            "python": sys.version.split()[0],
            **{k: package_version(k) for k in ("more-itertools", "regex")},
        },
        "sources": {k: {"url": u, "sha256": h} for k, (u, h) in SOURCES.items()},
        "constructed": {k: dict(v) for k, v in counters.items()},
        "minimal_example": examples,
        "voxpopuli": {
            "scope": "original_text in train/dev/test, numeric-literal currency regex, exclude euro area; not model predictions",
            "pattern": pattern.pattern,
            "case_insensitive": True,
            "excluded": excluded,
            "split_reference_counts": dict(splits),
            "eligible_amounts_by_split": dict(Counter(r["split"] for r in real)),
            "mutations": real,
        },
        "boundary": "Every signed hypothesis is constructed. No real model error, audio recognition result, benchmark WER change, or ranking effect has been measured. Open PR is a counterfactual repair, not main.",
    }
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(
        json.dumps(
            {
                "constructed": report["constructed"],
                "real_source_counts": dict(splits),
                "real_context_mutations": len(real),
                "real_context_zero_edits": {
                    k: sum(r["outputs"][k]["normalized_edits"] == 0 for r in real) for k in norms
                },
                "by_split": report["voxpopuli"]["eligible_amounts_by_split"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
