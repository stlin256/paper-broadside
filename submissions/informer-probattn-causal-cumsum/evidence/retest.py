"""Post hoc test draws at the same weights. Local results include private inputs."""
import argparse
import json
import os
from pathlib import Path
import random
import runpy
import sys
import tempfile

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from train import DATA, sha, stage


def reset(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


def test_draws(args):
    source, data, runs, root = [p.resolve() for p in
                                (args.source, args.data, args.runs, args.out)]
    ds, arm = args.dataset, args.arm
    name = "ETTh%d" % ds
    assert sha((data / (name + ".csv")).read_bytes()) == DATA[ds]
    root.mkdir(parents=True, exist_ok=True)
    os.chdir(root)
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True
    sys.dont_write_bytecode = True
    with tempfile.TemporaryDirectory(dir=root) as directory:
        p = Path(directory)
        digest = stage(source, p, arm)
        sys.path.insert(0, str(p))
        sys.argv = ["main_informer.py", "--model", "informer", "--data", name,
                    "--features", "M", "--seq_len", "48", "--label_len", "48",
                    "--pred_len", "24", "--e_layers", "2", "--d_layers", "1",
                    "--attn", "prob", "--des", "Exp", "--itr", "0",
                    "--root_path", str(data)]
        if ds == 1:
            sys.argv += ["--factor", "3"]
        main = runpy.run_path(str(p / "main_informer.py"), run_name="__main__")
        assert Path(sys.modules["models.attn"].__file__).resolve() == p / "models/attn.py"
        for seed in args.seeds:
            for trained in (0, 1):
                run = runs / f"{ds}-{seed}-{trained}"
                info = json.loads((run / "run.json").read_text())
                assert (info["dataset"], info["seed"], info["arm"]) == (ds, seed, trained)
                if trained == arm:
                    assert digest == info["attn"]
                reset(seed)
                exp = main["Exp"](main["args"])
                checkpoint, = run.glob("checkpoints/*/checkpoint.pth")
                state = torch.load(checkpoint, map_location="cpu", weights_only=True)
                exp.model.load_state_dict(state, strict=True)
                for draw in (range(101, 106) if trained == arm else [101]):
                    key = f"{ds}-{seed}-{trained}-{arm}-{draw}"
                    dest = root / "results" / key
                    if dest.exists():
                        raise FileExistsError(key)
                    memo, hooks = {}, []
                    if draw == 101:
                        layer = exp.model.decoder.layers[0]

                        def monitor(label, module):
                            def save_first(m, ins, out):
                                if label in memo:
                                    return
                                x = out[0] if isinstance(out, tuple) else out
                                memo[label] = x.detach().cpu().numpy().copy()
                                if label == "projected":
                                    memo["skip"] = ins[0].detach().cpu().numpy().copy()
                                if label == "norm":
                                    memo["residual"] = ins[0].detach().cpu().numpy().copy()
                            hooks.append(module.register_forward_hook(save_first))

                        monitor("raw", layer.self_attention.inner_attention)
                        monitor("projected", layer.self_attention)
                        monitor("norm", layer.norm1)
                        monitor("forecast", exp.model)
                    reset(draw)
                    print("test", key, flush=True)
                    exp.test(key)
                    for hook in hooks:
                        hook.remove()
                    assert sha((dest / "true.npy").read_bytes()) == info["true"]
                    if memo:
                        np.testing.assert_allclose(memo["skip"] + memo["projected"],
                                                   memo["residual"], atol=1e-6)
                        np.testing.assert_array_equal(memo["forecast"], np.load(dest / "pred.npy")[:32])
                        np.savez(dest / "layers.npz", **memo)
                    rng_end = sha(torch.get_rng_state().numpy().tobytes())
                    (dest / "rng.sha256").write_text(rng_end + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("source", "data", "runs", "out"):
        p.add_argument(key, type=Path)
    p.add_argument("dataset", type=int, choices=DATA)
    p.add_argument("arm", type=int, choices=(0, 1))
    p.add_argument("--seeds", type=int, nargs="+", default=list(range(5)))
    test_draws(p.parse_args())
