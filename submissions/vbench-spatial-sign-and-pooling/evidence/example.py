"""Two selected LaVie clips on CPU, running the real GRiT and both eligibility checks."""
import argparse
import os
from pathlib import Path
import random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_video import DIM, DIRECTIONS, VOCAB, WEIGHTS, inputs, sha
from replay import points, save

EXAMPLES = {
    (1, 3): "6879d2716730f6075fc6ea3bd6123cfb14aafdbbca12d6b4a2739d0a8d5b9fe3",
    (31, 0): "92149912266a9ec8e72ba2dfdd1e106c8f0744e9a3544cbc061fa7043a34bde4"
}


def main():
    assert __debug__
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("source", "detectron", "cache", "lavie", "out"):
        parser.add_argument(key, type=Path)
    a = parser.parse_args()
    src, d2, cache, video, out = (p.resolve() for p in
                                 (a.source, a.detectron, a.cache, a.lavie, a.out))
    prompts = inputs(src)
    weight = cache / "grit_model/grit_b_densecap_objectdet.pth"
    assert sha(weight) == WEIGHTS and sha(cache / "bert-base-uncased/vocab.txt") == VOCAB
    out.mkdir(parents=True, exist_ok=False)
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", MPLBACKEND="Agg",
                      TORCH_FORCE_WEIGHTS_ONLY_LOAD="1", VBENCH_CACHE_DIR=str(cache))
    sys.path[:0] = [str(src), str(d2)]
    os.chdir(cache)
    import numpy as np
    import torch
    from vbench import spatial_relationship as sr

    assert Path(sr.__file__).resolve() == src / "vbench/spatial_relationship.py"
    random.seed(0)
    np.random.seed(0)
    torch.manual_seed(0)
    torch.set_num_threads(8)
    model = sr.DenseCaptioning(torch.device("cpu"))
    model.initialize_model_det(model_weight=str(weight))
    print("CPU model initialized", flush=True)
    frames, boxes = [], []
    for (p, v), digest in EXAMPLES.items():
        request = prompts[p-1]
        path = video / (request["prompt_en"] + f"-{v}.mp4")
        assert path.parent == video and sha(path) == digest
        info = request["auxiliary_info"][DIM][DIM]
        cats = [info["object_a"], info["object_b"]]
        direction = DIRECTIONS.index(info["relationship"])+1
        pixels = sr.load_video(str(path), num_frames=16)
        assert tuple(pixels.shape) == (16,3,512,512)
        pred = sr.get_dect_from_grit(model, pixels.permute(0,2,3,1))
        raw = sr.check_generate(info, pred)
        assert len(raw) == len(pred) == 16
        for t, (found, value) in enumerate(zip(pred, raw, strict=True)):
            i = 1+16*((p-1)*5+v)+t
            kept = [[j, 1+cats.index(label), *map(int, box)]
                    for j, (label, box) in enumerate(found) if label in cats]
            scores = points(sr, direction, len(found), kept, meta=info)
            assert scores[0] == value
            boxes.extend([i, *r] for r in kept)
            frames.append([i, p, v, t, len(found), *scores])
        print("CPU clip", p, v, "original mean", float(np.mean(raw)), flush=True)
    save(out, "example-scores", "id prompt video slot total original paired signed opposite", frames)
    save(out, "example-targets", "id rank label x0 y0 x1 y1", boxes)


if __name__ == "__main__":
    main()
