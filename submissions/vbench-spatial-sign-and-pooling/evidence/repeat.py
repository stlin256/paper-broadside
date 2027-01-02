"""Keep the overlapping beginning of a separate LaVie run outside the main score."""
import argparse
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from replay import points, save
from run_video import DIM, DIRECTIONS, inputs, sha


def collect(src, d2, first, videos, out):
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", MPLBACKEND="Agg")
    sys.path[:0] = [str(src), str(d2)]
    prompts = inputs(src)
    from vbench import spatial_relationship as lib
    assert Path(lib.__file__).resolve() == src / "vbench/spatial_relationship.py"
    readings = (first / "observed.jsonl").read_bytes().splitlines()
    assert len(readings) >= 245
    scores, rects = [], []
    for k, line in enumerate(readings[:245]):
        model, p, v, d, hw, digest, _, rows = json.loads(line)
        assert (model,p,v) == (1,k//5+1,k%5) and hw == [512,512] and len(rows) == 16
        info = prompts[p-1]
        assert digest == sha(videos/"lavie"/(info["prompt_en"] + f"-{v}.mp4"))
        req = info["auxiliary_info"][DIM][DIM]
        assert req["relationship"] == DIRECTIONS[d-1]
        for t, (total, score, boxes) in enumerate(rows):
            fid = 16*k+t+1
            values = points(lib, d, total, boxes, meta=req)
            assert values[0] == score
            scores.append([fid,p,v,t,total,len(boxes),*values])
            rects.extend([fid,*q] for q in boxes)
    out.mkdir(parents=True, exist_ok=True)
    save(out, "repeat", "id prompt video slot total targets original paired signed opposite", scores)
    save(out, "repeat-boxes", "id rank label x0 y0 x1 y1", rects, 4000)
    print("second set, not part of main totals", len(scores), "positions", len(rects), "target boxes")


if __name__ == "__main__":
    assert __debug__
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("src", "d2", "first", "videos", "out"):
        cli.add_argument(name, type=Path)
    collect(*(p.resolve() for p in vars(cli.parse_args()).values()))
