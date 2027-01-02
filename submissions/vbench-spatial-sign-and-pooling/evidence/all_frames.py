"""Historical frame policy with pinned early scorer and current GRiT. Local inputs only."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_video import DIM, DIRECTIONS, MODELS, VOCAB, WEIGHTS, inputs, sha

FIRST = "e73a9a1636e0f5f0421ab321672cb41320cbef9904066809a9f0fb09aa8d141e"
FIRST_UTIL = "5c575df4bae44db836cad5c92237ffd6cb12f330951bca9d867336941e22840e"


def archived(path, label, digest):
    assert sha(path) == digest
    spec = importlib.util.spec_from_file_location(label, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def main():
    assert __debug__
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("source", "detectron", "cache", "videos", "results", "early_score", "early_utils"):
        p.add_argument(key, type=Path)
    p.add_argument("--check-mp4", action="store_true")
    p.add_argument("--device", choices=("cuda", "cpu"), default="cuda")
    a = p.parse_args()
    src, d2, cache, videos, results, early_score, early_utils = [
        path.resolve() for path in (a.source, a.detectron, a.cache, a.videos, a.results,
                                    a.early_score, a.early_utils)]
    prompts = inputs(src)
    assert len(prompts) == 84
    weights = cache / "grit_model/grit_b_densecap_objectdet.pth"
    assert sha(weights) == WEIGHTS and sha(cache / "bert-base-uncased/vocab.txt") == VOCAB
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", MPLBACKEND="Agg",
                      TORCH_FORCE_WEIGHTS_ONLY_LOAD="1", VBENCH_CACHE_DIR=str(cache))
    os.chdir(cache)
    sys.path[:0] = [str(src), str(d2)]
    import numpy as np
    import torch
    from vbench import spatial_relationship as current
    from vbench.utils import get_frame_indices
    early = archived(early_score, "vbench.early_scoring", FIRST)
    old_loader = archived(early_utils, "first_utils", FIRST_UTIL)
    assert early.load_video is current.load_video
    torch.set_num_threads(3)
    if a.check_mp4:
        for name in MODELS[:3]:
            for prompt in prompts:
                for v in range(5):
                    path = videos / name / (prompt["prompt_en"] + f"-{v}.mp4")
                    new = current.load_video(str(path), num_frames=16)
                    old = old_loader.load_video(str(path))
                    assert len(new) == 16 and torch.equal(old, new)
            print(name, "420 MP4s, all 16 samples identical with early loader", flush=True)
        return
    regular = results / "4" / "observed.jsonl"
    assert sha(regular) == (regular.parent / "complete.txt").read_text().strip()
    saved = [json.loads(s) for s in regular.read_bytes().splitlines()]
    assert len(saved) == 420
    out = results / "all"
    out.mkdir(exist_ok=True)
    log = out / "frames.jsonl"
    prior = log.read_bytes().splitlines() if log.exists() else []
    assert len(prior) <= len(saved)
    random.seed(0)
    np.random.seed(0)
    torch.manual_seed(0)
    device = torch.device(a.device)
    model = current.DenseCaptioning(device)
    model.initialize_model_det(model_weight=str(weights))
    # The early file is imported intact as part of the current package. Compare decoded
    # tensors against both the archived loader and the actual 16-sample input.
    observed = []
    def monitor(code, offset, result):
        observed.append(result)
    event = sys.monitoring.events.PY_RETURN
    sys.monitoring.use_tool_id(4, "archive all-frame scores")
    sys.monitoring.register_callback(4, event, monitor)
    sources = (early.load_video, early.get_dect_from_grit, early.check_generate)
    for func in sources:
        sys.monitoring.set_local_events(4, func.__code__, event)
    try:
        for i, (m, prompt, v, direction, hw, digest, _, sampled) in enumerate(saved):
            assert m == 4 and i == (prompt-1)*5 + v
            label = prompts[prompt-1]
            obj = label["auxiliary_info"][DIM][DIM]
            assert DIRECTIONS[direction-1] == obj["relationship"]
            path = videos / MODELS[-1] / (label["prompt_en"] + f"-{v}.gif")
            assert digest == sha(path)
            if i < len(prior):
                old = json.loads(prior[i])
                assert old[:4] == [prompt, v, direction, digest]
                continue
            record = {"auxiliary_info": {DIM: obj}, "video_list": [str(path)]}
            observed.clear()
            average, report = early.spatial_relationship(model, [record], device)
            tensor, preds, scores = observed
            assert average == report[0]["video_results"] == np.mean(scores)
            assert len(tensor) == len(preds) == len(scores) >= 16
            assert list(tensor.shape[-2:]) == hw
            assert torch.equal(old_loader.load_video(str(path)), tensor)
            ids = list(map(int, get_frame_indices(16, len(tensor), sample="middle")))
            assert torch.equal(tensor[ids], current.load_video(str(path), num_frames=16))
            assert current.check_generate(obj, preds) == scores
            names = (obj["object_a"], obj["object_b"])
            full = []
            for items, y in zip(preds, scores, strict=True):
                boxes = [[j, names.index(k)+1, *map(int, rect)]
                         for j, (k, rect) in enumerate(items) if k in names]
                full.append([len(items), float(y), boxes])
            diffs = sum(r != full[t] for t, r in zip(ids, sampled, strict=True))
            with log.open("a", encoding="ascii") as f:
                f.write(json.dumps([prompt, v, direction, digest, ids, full], allow_nan=False,
                                   separators=(",", ":")) + "\n")
            print("video", i+1, "frames", len(full), "overlap differences", diffs, flush=True)
    finally:
        for func in sources:
            sys.monitoring.set_local_events(4, func.__code__, 0)
        sys.monitoring.register_callback(4, event, None)
        sys.monitoring.free_tool_id(4)
    assert len(log.read_bytes().splitlines()) == 420
    (out / "complete.txt").write_text(sha(log) + "\n", encoding="ascii")


if __name__ == "__main__":
    main()
