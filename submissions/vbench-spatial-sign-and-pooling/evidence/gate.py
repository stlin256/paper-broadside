"""Check the complete frame loop by changing only eligibility at its pair-score call."""
import argparse
from collections import defaultdict
from itertools import groupby
import os
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_video import DIM, DIRECTIONS, inputs
from replay import save
from verify_vbench_spatial import read


def check(lib, metadata, frames):
    original = lib.get_position_score
    lookup = {}
    predictions, expected = [], []
    targets = (metadata["object_a"], metadata["object_b"])
    assert len(set(targets)) == 2 and "_" not in targets
    for total, boxes, values in frames:
        row = [("_", [0, 0, 1, 1])] * total
        for rank, which, *coords in boxes:
            assert 0 <= rank < total and row[rank][0] == "_" and which in (1, 2)
            row[rank] = (targets[which-1], coords)
            lookup[id(coords)] = which
        predictions.append(row)
        expected.append(values)
    # First, keep the original checker and pair scorer untouched.
    prior = lib.check_generate(metadata, predictions)
    assert list(prior) == [v[0] for v in expected]
    relation = metadata["relationship"]
    counters = [0, 0, 0]
    stage = 1

    def guarded_score(requested, left, right):
        assert requested == relation
        a, b = lookup[id(left)], lookup[id(right)]
        if stage == 1:
            counters[0] += 1
        if a == b:
            return 0.0
        if stage == 1:
            counters[1] += 1
        if stage == 2:
            first, second = (left, right) if a == 1 else (right, left)
            axis, sign = ((0, -1), (0, 1), (1, -1), (1, 1))[DIRECTIONS.index(requested)]
            directed = sum((first[k]-second[k])*sign for k in (axis, axis+2))
            if directed <= 0:
                return 0.0
            counters[2] += 1
        return original(requested, left, right)

    # Same per-frame object lists, the same function, and the same order (including repeats).
    with patch.object(lib, "get_position_score", guarded_score):
        for stage in (1, 2):
            current = lib.check_generate(metadata, predictions)
            assert list(current) == [v[stage] for v in expected]
    assert lib.get_position_score is original
    assert lib.check_generate(metadata, predictions) == prior
    return [len(predictions), *counters]


def run(src, d2, tables, out):
    prompts = inputs(src)
    sys.path[:0] = [str(src), str(d2)]
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", MPLBACKEND="Agg")
    from vbench import spatial_relationship as lib
    assert Path(lib.__file__).resolve() == src / "vbench/spatial_relationship.py"
    boxes = defaultdict(list)
    for fid, *data in read(tables, "boxes-*", "id rank label x0 y0 x1 y1", 7):
        boxes[fid].append(data)
    summary = defaultdict(lambda: [0]*4)
    cols = "id group prompt video slot source total a b original paired signed opposite"
    rows = read(tables, "frames-*", cols, 9)
    for (model, p, v), items in groupby(rows, key=lambda row: row[1:4]):
        req = prompts[p-1]["auxiliary_info"][DIM][DIM]
        data = [(r[6], boxes.pop(r[0], []), r[9:12]) for r in items]
        assert len(data) == (33 if model == 5 else 16)
        result = check(lib, req, data)
        summary[model] = [a+b for a, b in zip(summary[model], result, strict=True)]
    assert not boxes and summary
    out.mkdir(parents=True, exist_ok=True)
    rows = [[g, *v] for g, v in sorted(summary.items())]
    save(out, "gate", "group positions calls eligible_class eligible_direction", rows)
    print("one call site, three policies, original restored after each video", rows)


if __name__ == "__main__":
    assert __debug__
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "detectron", "tables", "out"):
        parser.add_argument(name, type=Path)
    run(*(p.resolve() for p in vars(parser.parse_args()).values()))
