"""Re-score the observed numerical detections. Import upstream, never bundle its source."""
import argparse
import csv
from itertools import product
import json
import math
import os
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_video import sha, inputs, MODELS, DIRECTIONS, DIM, selected


def save(folder, name, header, records, limit=0):
    fields = header.split()
    count = len(records)
    assert count > 0
    for j in range(0, count, limit or count):
        suffix = f"-{1 + j//limit:02}" if limit else ""
        block = records[j:j+(limit or count)]
        assert (len(block)+1) * len(fields) <= 50000 and len(block) < 5000
        path = folder / (name + suffix + ".csv")
        with path.open("x", encoding="ascii", newline="") as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow(fields)
            for row in block:
                assert len(row) == len(fields) and all(math.isfinite(x) for x in row)
                writer.writerow(row)
        assert path.stat().st_size < 1024**2


def points(lib, direction, total, boxes, *, meta=None):
    # Re-create just the label tests. Neutral entries cannot enter any candidate pair.
    n1, n2 = ("A", "B") if meta is None else (meta["object_a"], meta["object_b"])
    other = "_"
    assert other not in (n1, n2)
    req = dict(object_a=n1, object_b=n2, relationship=DIRECTIONS[direction-1])
    assert meta is None or all(meta[k] == v for k, v in req.items())
    predictions = [(other, [0, 0, 1, 1])] * total
    typed = ([], [])
    for position, label, *rect in boxes:
        assert 0 <= position < total and predictions[position][0] == other
        predictions[position] = ((n1, n2)[label-1], rect)
        typed[label-1].append(rect)
    normal, reversed_order = lib.check_generate(req, [predictions, predictions[::-1]])
    opposite = [2, 1, 4, 3][direction-1]
    swapped = dict(req, relationship=DIRECTIONS[opposite-1])
    flipped, = lib.check_generate(swapped, [predictions])
    assert normal == flipped == reversed_order
    # Only change pair eligibility. Every retained pair uses the pinned score unaltered.
    axis = (direction-1)//2
    paired, signed, reverse = 0., 0., 0.
    retained = ([], [], [])
    for a, b in product(*typed):
        points = lib.get_position_score(req["relationship"], a, b)
        paired = max(paired, points)
        candidates = [(n1, a), (n2, b)]
        retained[0].append(candidates)
        difference = (a[axis] + a[axis+2]) - (b[axis] + b[axis+2])
        if difference == 0:
            assert not points
        elif (difference < 0) == (direction in (1, 3)):
            signed = max(signed, points)
            retained[1].append(candidates)
        else:
            reverse = max(reverse, points)
            retained[2].append(candidates)
    # A single intervention at the input to check_generate. Also confirm that evaluating all
    # eligible pairs separately through the unchanged frame scorer gives exactly these maxima.
    for pairs, expected in zip(retained, (paired, signed, reverse), strict=True):
        assert max(lib.check_generate(req, pairs), default=0.) == expected
    assert max(signed, reverse) == paired <= normal <= 1
    return tuple(map(float, (normal, paired, signed, reverse)))


def controls(lib, out, prompts):
    a = [0, 0, 10, 10]
    b = [20, 0, 30, 10]
    c = [0, 20, 10, 30]
    cases = []

    def add(direction, *items):
        boxes = [[j, label, *rect] for j, (label, rect) in enumerate(items)]
        cases.append([len(cases)+1, direction, *points(lib, direction, len(items), boxes)])

    for d, one, two in ((1, a, b), (2, b, a), (3, a, c), (4, c, a)):
        add(d, (1, one), (2, two))
        add(d, (1, two), (2, one))
    add(1, (1, a), (1, b))
    add(1, (1, a), (2, c))
    add(1, (1, a), (2, [10, 10, 20, 20]))
    add(1, (1, [8, 0, 18, 10]), (2, a))
    add(1, (1, a), (2, [8, 0, 18, 10]))
    add(1, (1, [0, 0, 11, 10]), (2, [9, 0, 20, 10]))
    add(1, (2, b))
    add(1)
    add(1, (1, a), (1, b), (2, c))
    add(1, (2, b), (1, a))
    add(1, (1, a), (1, [40, 0, 50, 10]), (2, b))
    save(out, "controls", "id direction original paired signed opposite", cases)
    layout, lookup, ids = [], {}, {}
    for i, row in enumerate(prompts, 1):
        data = row["auxiliary_info"][DIM][DIM]
        pair = data["object_a"], data["object_b"]
        assert pair[0] != pair[1]
        pattern = r"(?:an? )?{} {} (?:an? )?{}, front view".format(
            *map(re.escape, (pair[0], data["relationship"], pair[1])))
        assert re.fullmatch(pattern, row["prompt_en"])
        pid = ids.setdefault(pair, len(ids)+1)
        d = DIRECTIONS.index(data["relationship"])+1
        assert (pid, d) not in lookup
        lookup[pid, d] = i
        x, y = (a, b) if d == 1 else (b, a) if d == 2 else (a, c) if d == 3 else (c, a)
        results = []
        for label, first, second in ((2, x, y), (2, y, x), (1, x, y)):
            pair_rows = [[0, 1, *first], [1, label, *second]]
            values = points(lib, d, 2, pair_rows, meta=data)
            results.extend(int(x) for x in values[::2])
        layout.append([i, d, pid, *results])
    for row in layout:
        row.append(lookup.get((row[2], [2, 1, 4, 3][row[1]-1]), 0))
    save(out, "prompts", "prompt direction pair ok0 ok2 flip0 flip2 same0 same2 mirror", layout)


def aggregate_weight(src, out):
    scripts = src / "scripts"
    assert sha(scripts / "cal_final_score.py") == "1d3150e66429fde427c77168ab4c1c9839f9cd42291304cab148213de4ff28fc"
    assert sha(scripts / "constant.py") == "c265be4cb51f95257e0b9dfbcb95453d39edca47ee14cb3f7b11e6f20f165e17"
    sys.path.insert(0, str(scripts))
    import cal_final_score as calc
    if Path(calc.__file__).resolve() != scripts / "cal_final_score.py":
        raise RuntimeError("wrong scoring package")
    tests = []
    for x in (0., 0.5, 1.):
        data = {key: calc.NORMALIZE_DIC[key]["Min"] for key in calc.TASK_INFO}
        data["spatial relationship"] = x
        values = calc.get_nomalized_score(data)
        quality = calc.get_quality_score(values)
        semantic = calc.get_semantic_score(values)
        total = calc.get_final_score(quality, semantic)
        tests.append([x, semantic, total])
        assert abs(total - x/45) < 1e-10
    save(out, "weight", "input semantic total", tests)


def records(root, group):
    path = (root/"all"/"frames.jsonl" if group == 5 else
            root/str(group)/"observed.jsonl")
    assert sha(path) == (path.parent/"complete.txt").read_text().strip()
    lines = path.read_bytes().splitlines()
    assert len(lines) == 420
    return list(map(json.loads, lines))


def export(lib, root, out, prompts, groups):
    meta = [x["auxiliary_info"][DIM][DIM] for x in prompts]
    frames, boxes, videos, media, ai = [], [], [], [], []
    changes = []
    for g in groups:
        all_gif = records(root, 5) if g >= 4 else None
        m = min(g, 4)
        for i, obs in enumerate(records(root, m)):
            model, p, v, d, hw, digest, rgb, rows = obs
            assert (model, p, v) == (m, i//5+1, i%5) and len(rows) == 16
            assert d == DIRECTIONS.index(meta[p-1]["relationship"])+1
            indices = list(range(16))
            if all_gif is not None:
                a, b, c, checksum, indices, full = all_gif[i]
                assert (a, b, c, checksum) == (p, v, d, digest)
                assert len(indices) == len(set(indices)) == 16
                if g == 5:
                    for k, source_index in enumerate(indices):
                        if full[source_index] != rows[k]:
                            changes.append((p, v, k))
                    rows = full
                    indices = list(range(len(rows)))
            if g <= 4:
                media.append(f"{digest}  {m}-{p}-{v}")
                if rgb:
                    expected_video, t = selected(m, p)
                    assert expected_video == v
                    ai.append(f"{rgb}  {m}-{p}-{v}-{t}")
            scores = []
            for slot, (t, (n, score, det)) in enumerate(zip(indices, rows, strict=True)):
                value = points(lib, d, n, det, meta=meta[p-1])
                assert value[0] == score, (g, p, v, t)
                fid = len(frames)+1
                na = sum(box[1] == 1 for box in det)
                frames.append([fid, g, p, v, slot, t, n, na, len(det)-na, *value])
                boxes.extend([fid, *box] for box in det)
                scores.append(value[:3])
            result = [math.fsum(col)/len(scores) for col in zip(*scores)]
            videos.append([g, p, v, d, *hw, len(scores), *result,
                           sum(a > 0 for a, b, c in scores),
                           sum(a-c > 1e-8 for a, b, c in scores),
                           sum(a > 0 and c == 0 for a, b, c in scores)])
        print("verified group", g, "cumulative frames", len(frames), "boxes", len(boxes),
              flush=True)
    print("differences among repeated GIF positions", len(changes))
    save(out, "frames", "id group prompt video slot source total a b original paired signed opposite",
         frames, limit=3500)
    save(out, "boxes", "id rank label x0 y0 x1 y1", boxes, limit=4800)
    save(out, "videos", "group prompt video direction height width n original paired signed positive lower lost",
         videos)
    assert len(ai) == 84 * sum(g < 5 for g in groups)
    (out/"videos-sha256.txt").write_text("\n".join(media) + "\n", encoding="ascii")
    (out/"sample-sha256.txt").write_text("\n".join(ai) + "\n", encoding="ascii")


def main():
    if not __debug__:
        raise SystemExit("Run without -O")
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("source", "detectron", "results", "out"):
        parser.add_argument(flag, type=Path)
    parser.add_argument("--controls-only", action="store_true")
    parser.add_argument("--groups", type=int, choices=range(1, 6), nargs="+", default=list(range(1, 6)))
    args = parser.parse_args()
    src, d2, results, out = [x.resolve() for x in
                              (args.source, args.detectron, args.results, args.out)]
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", MPLBACKEND="Agg")
    sys.path[:0] = [str(src), str(d2)]
    prompts = inputs(src)
    from vbench import spatial_relationship as lib
    assert Path(lib.__file__).resolve() == src / "vbench/spatial_relationship.py"
    out.mkdir(parents=True, exist_ok=False)
    controls(lib, out, prompts)
    aggregate_weight(src, out)
    if not args.controls_only:
        export(lib, results, out, prompts, args.groups)


if __name__ == "__main__":
    main()
