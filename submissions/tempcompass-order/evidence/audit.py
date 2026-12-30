"""Offline reproduction for llyx97/TempCompass e1b463166400633e6061962d890a9ae85db29f70.
Run with Python 3.12, requests and tqdm. See README.md for optional cross-checks.
"""
import argparse
import csv
import hashlib
import io
import json
import random
import subprocess
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory

FILES = {
    "questions/yes_no.json": "f10910c595a30aff3104c48b9cddcd88e71d512ba14dd7eff77d30e39807768d",
    "eval_yes_no.py": "94212750329dc9180886d23ba6627ff1a9d702e3fa28d628b070ba0cf640e300",
    "utils/eval_utils.py": "514f728e6a4e273db7db2c3feab316c129ebcc08901e62352d5af71efb4e964c",
    "prompt_templates.py": "ba08b16acff1702f13a4604e06e5290ac216a026d1d7c39a29f25f119e463df5",
    "meta_info.json": "72144a7cb5aba97d12c3148ec734f7c8f27a04f6b3a7396ef41003a0a7178419",
}
MIRROR = "1ce444b13fdd222c5c2b578f92f8fcd6e7387c7b0d06549d80d1ba92644ae281"
EXAMPLES = ["gemini", "reka-core-20240501", "reka-flash", "video-llava"]


def checked(path, digest):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Wrong bytes: {path.name}. Use the pinned archive without line-ending conversion.")
    return data


def flatten(source):
    return [dict(video_id=v, dim=a, question=r["question"], answer=r["answer"])
            for v, dims in source.items() for a, group in dims.items() for r in group]


def predict(lengths):
    # This child receives the counts in list order, never the text, keys or labels.
    script = Path(__file__).with_name("position.py").resolve()
    feed = "".join(f"{n}\n" for n in lengths)
    with TemporaryDirectory() as tmp:
        out = subprocess.run([sys.executable, "-IS", script], input=feed, cwd=tmp,
                             text=True, capture_output=True, check=True).stdout
    guesses = [line.split() for line in out.splitlines()]
    if list(map(len, guesses)) != lengths:
        raise ValueError("Prediction lengths changed")
    return guesses


def original_score(files, groups, guesses):
    # Use a fresh directory, no prior scores, and upstream's rule-only CLI.
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        for name, data in files.items():
            if name.startswith("questions/"):
                continue
            dest = root / name
            dest.parent.mkdir(exist_ok=True)
            dest.write_bytes(data)
        inputs = {}
        for (vid, dim, rows), pred in zip(groups, guesses, strict=True):
            inputs.setdefault(vid, {})[dim] = [
                dict(question=r["question"], answer=r["answer"], prediction=p)
                for r, p in zip(rows, pred, strict=True)]
        path = root / "predictions/position/yes_no.json"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(inputs), encoding="utf-8")
        subprocess.run([sys.executable, "-E", "eval_yes_no.py", "--video_llm",
                        "position", "--disable_llm"], cwd=tmp, check=True, stdout=sys.stderr)
        path = root / "auto_eval_results_disable_llm/position/yes_no.json"
        result = json.loads(path.read_bytes())
        if set(result) != set(inputs) or any(set(result[v]) != set(inputs[v]) for v in inputs):
            raise ValueError("Group coverage mismatch")
        for v, a, rows in groups:
            for item, got in zip(inputs[v][a], result[v][a], strict=True):
                expected = {"question": item["question"], "gt-answer": item["answer"],
                            "video-llm-prediction": item["prediction"], "match_success": True,
                            "rating": int(item["answer"] == item["prediction"])}
                if got != expected:
                    raise ValueError("Unexpected result from upstream scorer")
        return sum(r["rating"] for dims in result.values() for g in dims.values() for r in g)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path, help="Unpacked pinned TempCompass source")
    parser.add_argument("--mirror", type=Path, help="Optional lmms-lab yes_no parquet")
    args = parser.parse_args()
    files = {path: checked(args.source / path, digest) for path, digest in FILES.items()}
    data = json.loads(files["questions/yes_no.json"])
    groups = [(v, a, rows) for v, dims in data.items() for a, rows in dims.items()]
    counts = [len(rows) for v, a, rows in groups]
    guesses = predict(counts)
    total = sum(counts)
    gold = [[r["answer"] for r in rows] for _, _, rows in groups]
    if {s for g in gold for s in g} != {"yes", "no"}:
        raise ValueError("Unexpected answer alphabet")
    official = original_score(files, groups, guesses)
    truth = flatten(data)
    for model in EXAMPLES:
        sample = json.loads((args.source / "predictions" / model / "yes_no.json").read_bytes())
        # Object key order may vary. List order inside a (video, aspect) must agree.
        sample_groups = {(v, a): [(r["question"], r["answer"]) for r in group]
                         for v, dims in sample.items() for a, group in dims.items()}
        reference = {(v, a): [(r["question"], r["answer"]) for r in group]
                     for v, a, group in groups}
        if sample_groups != reference:
            raise ValueError("Saved input fields differ: " + model)
    if args.mirror:
        import pyarrow.parquet as pq
        mirror = pq.ParquetFile(io.BytesIO(checked(args.mirror, MIRROR))).read(use_threads=False).to_pylist()
        if mirror != truth:
            raise ValueError("Mirror mismatch")
        print("All four mirror fields agree in row order:", total, file=sys.stderr)

    rows = []
    def emit(test, hits, size):
        rows.append([test, str(hits), size, f"{float(hits) * 100 / size:.4f}"])

    dims = defaultdict(Counter)
    rng = random.Random(2024)
    perfect = balanced = yes = rev = perm = first_two = 0
    expectation = Fraction()
    for (_, dim, _), pred, answers in zip(groups, guesses, gold, strict=True):
        n, y = len(answers), answers.count("yes")
        k = n // 2
        def score(seq):
            return sum(p == a for p, a in zip(pred, seq, strict=True))
        hits = score(answers)
        yes += y
        perfect += hits == n
        balanced += 2 * y == n
        dims[dim].update(n=n, hits=hits)
        rev += score(answers[::-1])
        perm += score(rng.sample(answers, n))
        first_two += sum((i < 2) == (a == "yes") for i, a in enumerate(answers))
        expectation += Fraction(k * y + (n - k) * (n - y), n)
    if official != sum(d["hits"] for d in dims.values()):
        raise ValueError("Total score mismatch")
    emit("position_official", official, total)
    meta = json.loads(files["meta_info.json"])
    valid = {(v, a) for v, d in meta.items() for a, val in d["eval_dim"].items() if val}
    keys = {(v, a) for v, a, _ in groups}
    if len(valid) != 500 or keys != valid | {("1077146132", "order")}:
        raise ValueError("Unexpected metadata coverage")
    covered = [(p, a) for (v, d, _), p, a in zip(groups, guesses, gold, strict=True)
               if (v, d) in valid]
    emit("position_with_metadata", sum(x == y for p, a in covered for x, y in zip(p, a, strict=True)),
         sum(len(a) for p, a in covered))
    emit("always_yes", yes, total)
    emit("always_no", total - yes, total)
    emit("first_two_yes", first_two, total)
    emit("reverse_within_group", rev, total)
    emit("shuffle_within_group_seed2024", perm, total)
    emit("uniform_shuffle_expectation", expectation, total)
    emit("perfect_groups", perfect, len(groups))
    emit("equal_count_groups", balanced, len(groups))
    for dim, values in sorted(dims.items()):
        emit("position_" + dim, values["hits"], values["n"])
    # Coarser access: concatenate aspects of a video in file order, then halve.
    by_video = [[r["answer"] for g in dims.values() for r in g] for dims in data.values()]
    same_video = predict(list(map(len, by_video)))
    hits = sum(x == y for a, b in zip(same_video, by_video, strict=True)
               for x, y in zip(a, b, strict=True))
    emit("video_only", hits, total)
    hits = sum(x == r["answer"] for x, r in zip(predict([total])[0], truth, strict=True))
    emit("single_list", hits, total)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["test", "numerator", "denominator", "percent"])
    writer.writerows(rows)


if __name__ == "__main__":
    main()
