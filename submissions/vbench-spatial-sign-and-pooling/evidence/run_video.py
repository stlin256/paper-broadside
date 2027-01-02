"""Run unmodified VBench. Requires Python 3.12 monitoring and reviewed local inputs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sample import DIM, MODELS, DIRECTIONS, selected

PINNED = {
    "__init__.py": "ed75ffe21eda639114cae10a0c81565f6f4b290b844895f4d4574fded2fc8cda",
    "spatial_relationship.py": "26f09a111dac904d1a92ae5bd1c332a029cebd22610d62376a09d7d634950270",
    "utils.py": "1bbccddfa5108bd4bf630f9b5176342c407511dea8bfe2bffa8141cb0957d064",
    "VBench_full_info.json": "5dd2de80ee43cda750b2b72ea7023657c0b90d3702041c7e4608c65dbe50dccd",
}
WEIGHTS = "53b6e9b3fd948eac55b574c9b6f94ad0743dff46ba449df7ac2d33009ee92ef1"
VOCAB = "07eced375cec144d27c900241f3e339478dec958f92fddbc551f295c992038a3"


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def inputs(src):
    for f, expected in PINNED.items():
        assert sha(src / "vbench" / f) == expected, f
    return [v for v in json.loads((src/"vbench/VBench_full_info.json").read_bytes())
            if DIM in v["dimension"]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "detectron", "cache", "videos", "out"):
        parser.add_argument(name, type=Path)
    parser.add_argument("model", type=int, choices=range(1, 5))
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cuda")
    a = parser.parse_args()
    src, d2, cache, videos, out = [p.resolve() for p in
                                    (a.source, a.detectron, a.cache, a.videos, a.out)]
    m = a.model
    prompts = inputs(src)
    assert len(prompts) == 84
    assert sha(cache / "grit_model/grit_b_densecap_objectdet.pth") == WEIGHTS
    assert sha(cache / "bert-base-uncased/vocab.txt") == VOCAB
    path = videos / MODELS[m-1]
    files = []
    for p, pr in enumerate(prompts, 1):
        assert "/" not in pr["prompt_en"]
        for v in range(5):
            fp = path / (pr["prompt_en"] + "-" + str(v) + (".gif" if m == 4 else ".mp4"))
            assert fp.is_file(), (p, v)
            files.append(fp)
    assert len(files) == len(set(files)) == 420
    out.mkdir(parents=True, mode=0o700, exist_ok=False)
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", MPLBACKEND="Agg",
                      TORCH_FORCE_WEIGHTS_ONLY_LOAD="1", VBENCH_CACHE_DIR=str(cache))
    os.chdir(cache)
    sys.path[:0] = [str(src), str(d2)]
    import numpy as np
    import torch
    from vbench import VBench
    from vbench import spatial_relationship as sr
    assert Path(sr.__file__).resolve() == src / "vbench/spatial_relationship.py"
    assert not torch.distributed.is_initialized()
    random.seed(0)
    np.random.seed(0)
    torch.manual_seed(0)
    print("Python", sys.version.split()[0], "torch", torch.__version__, "device", a.device,
          "model", m, "input files", len(list(path.iterdir())), "matched", len(files), flush=True)
    start = time.monotonic()
    state = {"i": 0}
    recorded = []
    load = sr.load_video.__code__
    detect = sr.get_dect_from_grit.__code__
    score = sr.check_generate.__code__

    def observe(code, offset, result):
        # Local return events leave upstream bytecode, arguments and return values alone.
        i = state["i"]
        p, v = i//5 + 1, i%5
        if code is load:
            assert len(result) == 16 and min(result.shape[-2:]) <= 768
            state["hw"] = [int(x) for x in result.shape[-2:]]
            sv, t = selected(m, p)
            state["rgb"] = ""
            if v == sv:
                frame = result[t].permute(1, 2, 0).contiguous().to(torch.uint8).numpy()
                state["rgb"] = hashlib.sha256(frame.tobytes()).hexdigest()
        elif code is detect:
            assert len(result) == 16 and "boxes" not in state
            state["boxes"] = result
        elif code is score:
            labels = prompts[p-1]["auxiliary_info"][DIM][DIM]
            names = labels["object_a"], labels["object_b"]
            assert names[0] != names[1] and len(result) == 16
            rows = []
            for items, value in zip(state.pop("boxes"), result):
                boxes = [[n, names.index(label)+1, *map(int, bounds)]
                         for n, (label, bounds) in enumerate(items) if label in names]
                rows.append([len(items), float(value), boxes])
            info = [m, p, v, DIRECTIONS.index(labels["relationship"])+1, state["hw"],
                    sha(files[i]), state["rgb"], rows]
            with (out / "observed.jsonl").open("a", encoding="ascii") as f:
                f.write(json.dumps(info, allow_nan=False, separators=(",", ":")) + "\n")
            recorded.append(list(map(float, result)))
            state["i"] += 1
            if i in (0, 4) or (i+1) % 20 == 0:
                print("completed videos", i+1, "elapsed seconds", round(time.monotonic()-start, 2),
                      flush=True)

    monitor = sys.monitoring
    event = monitor.events.PY_RETURN
    token = 4
    monitor.use_tool_id(token, "record local frame decisions")
    monitor.register_callback(token, event, observe)
    for code in (load, detect, score):
        monitor.set_local_events(token, code, event)
    try:
        suite = VBench(torch.device(a.device), str(src/"vbench/VBench_full_info.json"), str(out))
        suite.evaluate(str(path), "official", dimension_list=[DIM], local=True)
    finally:
        for code in (load, detect, score):
            monitor.set_local_events(token, code, 0)
        monitor.register_callback(token, event, None)
        monitor.free_tool_id(token)
    total, outputs = json.loads((out/"official_eval_results.json").read_bytes())[DIM]
    assert state["i"] == len(outputs) == 420 and total == np.mean(recorded)
    for i, row in enumerate(outputs):
        assert Path(row["video_path"]) == files[i]
        assert row["frame_results"] == recorded[i]
        assert row["video_results"] == np.mean(recorded[i])
    (out / "complete.txt").write_text(sha(out / "observed.jsonl") + "\n", encoding="ascii")
    print("verified against original frame, video and model scores", len(outputs), flush=True)


if __name__ == "__main__":
    main()
