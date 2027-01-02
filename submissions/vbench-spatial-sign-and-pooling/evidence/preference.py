"""Match the separate public preference archive and export aggregates only."""
import argparse
from collections import Counter, defaultdict
import csv
from itertools import combinations
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from replay import save
from run_video import DIM, MODELS, inputs, sha

MANUAL = "e294f5cc076db9cde8de37d1b8c96b0e898a9bf0bb7d6b96068ab7632c2ceb8f"
NAMES = {1: "lavie", 2: "modelscope", 3: "videocraft", 4: "cogvideo"}
COMBOS = list(combinations(NAMES, 2))


def read_archive(src, path, videos, out):
    assert sha(path) == MANUAL and path.stat().st_size == 595690
    data = json.loads(path.read_bytes())
    keys = {r["prompt_en"]: (i, r["auxiliary_info"][DIM][DIM])
            for i, r in enumerate(inputs(src), 1)}
    assert len(data) == 540 and len(keys) == 84
    matched, unique, sums = {}, set(), Counter()
    coverage = Counter()
    for entry in data:
        text = entry["prompt_en"]
        subset = 1 if text in keys else 2
        if subset == 1:
            p, meta = keys[text]
            for name in ("object_a", "object_b", "relationship"):
                assert meta[name] == entry[name+"_en"]
        else:
            assert entry["relationship_en"] == "inside of"
        coverage[subset] += 1
        files, human = entry["videos"], entry["human_anno"]
        assert set(files) == set(human) == set(NAMES.values())
        video_ids = set()
        for model, tag in NAMES.items():
            name = Path(files[tag])
            component = "videocrafter" if model == 3 else MODELS[model-1]
            assert name.parent.as_posix() == f"{component}/{DIM}"
            assert name.suffix == (".gif" if model == 4 else ".mp4")
            prompt, v = name.stem.rsplit("-", 1)
            assert prompt == text and v in "01234" and len(v) == 1
            if videos is not None:
                assert (videos / MODELS[model-1] / name.name).is_file()
            video_ids.add(int(v))
            assert set(human[tag]) == set(human) - {tag}
        v, = video_ids
        assert (text, v) not in unique
        unique.add((text, v))
        for i, j in COMBOS:
            a, b = NAMES[i], NAMES[j]
            x, y = human[a][b], human[b][a]
            assert x in (0, .5, 1) and x+y == 1
            for sub in (0, subset):
                sums[sub, i] += 2*x
                sums[sub, j] += 2*y
            if subset == 1:
                matched[p, v, i, j] = int(2*x)
    assert len({k for k, _ in unique}) == 108
    assert (coverage[1], coverage[2], len(matched)) == (420, 120, 2520)
    rows = []
    for sub, n in enumerate((540, 420, 120)):
        for m in NAMES:
            doubled = sums[sub, m]
            rows.append([sub, m, n//5, n, n*3, int(doubled), doubled/(n*6)])
        print("subset", sub, "groups", n, "percent",
              [round(100*row[-1], 5) for row in rows[-4:]])
    save(out, "human", "subset model prompts groups pairs twice_points rate", rows)
    return matched


def stats(a, b, tol):
    return 1 if abs(a-b) <= tol else int(a > b)*2


def compare(matched, scores, out):
    with scores.open(encoding="ascii", newline="") as f:
        data = list(csv.DictReader(f))
    values = {(int(r["group"]), int(r["prompt"]), int(r["video"])):
              tuple(float(r[k]) for k in ("original", "paired", "signed")) for r in data}
    assert len(values) == len(data) == 5 * 420
    counts = Counter()
    by_prompt = defaultdict(lambda: [0]*6)
    for mode in (0, 1):
        def lookup(m, p, v):
            return values[(m + int(m == 4 and mode == 1), p, v)]

        for (p, v, i, j), h in matched.items():
            a, b = lookup(i, p, v), lookup(j, p, v)
            for policy, tol in enumerate((1e-8, 0.0)):
                forecasts = tuple(stats(x, y, tol) for x, y in zip(a, b, strict=True))
                counts[(mode, policy, i, j, h, *forecasts)] += 1
                if policy == 0:
                    z = by_prompt[mode, p]
                    for k, label in enumerate(forecasts):
                        z[k] += int(label == h)
                        z[k+3] += abs(label-h)
    save(out, "pair-counts",
         "sampling tie_rule first second human original paired signed count",
         [[*k, n] for k, n in sorted(counts.items())])
    save(out, "agreement",
         "sampling prompt pairs match0 match1 match2 twice_error0 twice_error1 twice_error2",
         [[*k, 30, *r] for k, r in sorted(by_prompt.items())])


def main():
    assert __debug__
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("archive", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--videos", type=Path)
    p.add_argument("--scores", type=Path)
    a = p.parse_args()
    a.out.mkdir(exist_ok=True, parents=True)
    h = read_archive(a.source, a.archive, a.videos, a.out)
    if a.scores:
        compare(h, a.scores, a.out)


if __name__ == "__main__":
    main()
