"""Additional ETTh1 720-hour runs. Two private output trees per training run."""
import argparse
import json
import os
from pathlib import Path
import random
import runpy
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from train import DATA, sha, stage


def main():
    assert __debug__
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "data", "runs", "retest"):
        p.add_argument(name, type=Path)
    p.add_argument("seed", type=int)
    p.add_argument("arm", type=int, choices=(0, 1))
    a = p.parse_args()
    root, data, runs, tests = [p.resolve() for p in (a.source, a.data, a.runs, a.retest)]
    assert sha((data / "ETTh1.csv").read_bytes()) == DATA[1]
    key = f"3-{a.seed}-{a.arm}"
    draw = f"3-{a.seed}-{a.arm}-{a.arm}-101"
    folder = runs / key
    target = tests / "results" / draw
    if target.exists():
        raise FileExistsError(draw)
    folder.mkdir(parents=True, exist_ok=False)
    tests.mkdir(parents=True, exist_ok=True)
    sys.dont_write_bytecode = True
    import numpy as np
    import pandas as pd
    import torch

    def reset(seed):
        random.seed(seed)
        np.random.seed(seed)
        torch.manual_seed(seed)

    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True
    reset(a.seed)
    os.chdir(folder)
    info = dict(dataset=1, horizon=720, seed=a.seed, arm=a.arm, torch=str(torch.__version__),
                python=sys.version.split()[0], numpy=np.__version__, pandas=pd.__version__,
                gpu=torch.cuda.get_device_name(0) if torch.cuda.is_available() else None)
    print("versions", info, flush=True)

    def save_initial(model, ins):
        if type(model).__name__ != "Informer":
            return
        handle.remove()
        import hashlib
        h = hashlib.sha256()
        for k, tensor in model.state_dict().items():
            h.update(k.encode())
            h.update(tensor.detach().cpu().contiguous().numpy().tobytes())
        info["initial"] = h.hexdigest()
        info["first_batch"] = sha(b"".join(x.detach().cpu().numpy().tobytes() for x in ins))
        print("initial state", info["initial"], "first batch", info["first_batch"], flush=True)

    handle = torch.nn.modules.module.register_module_forward_pre_hook(save_initial)
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        active = Path(tmp)
        info["attn"] = stage(root, active, a.arm)
        sys.path.insert(0, str(active))
        sys.argv = ["main_informer.py", "--model", "informer", "--data", "ETTh1",
                    "--features", "M", "--seq_len", "336", "--label_len", "336",
                    "--pred_len", "720", "--e_layers", "2", "--d_layers", "1",
                    "--attn", "prob", "--des", "Exp", "--itr", "1", "--root_path", str(data)]
        scope = runpy.run_path(str(active / "main_informer.py"), run_name="__main__")
        assert Path(sys.modules["models.attn"].__file__).resolve() == active / "models/attn.py"
        for f in ("pred", "true", "metrics"):
            npy, = folder.glob("results/*/" + f + ".npy")
            info[f] = sha(npy.read_bytes())
        info["cpu_rng_final"] = sha(torch.get_rng_state().numpy().tobytes())
        if torch.cuda.is_available():
            info["gpu_rng_final"] = sha(torch.cuda.get_rng_state().cpu().numpy().tobytes())
        assert info["initial"] and info["first_batch"]
        (folder / "run.json").write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
        print("completed ETTh1 long", a.seed, a.arm, info["pred"], flush=True)
        # Main keeps the validation-selected model in exp. Check the parameters before testing.
        exp = scope["exp"]
        checkpoint, = folder.glob("checkpoints/*/checkpoint.pth")
        state = torch.load(checkpoint, map_location="cpu", weights_only=True)
        assert set(state) == set(exp.model.state_dict())
        assert all(torch.equal(t.detach().cpu(), state[k]) for k, t in exp.model.state_dict().items())
        os.chdir(tests)
        reset(101)
        print("test", draw, flush=True)
        exp.test(draw)
        assert sha((target / "true.npy").read_bytes()) == info["true"]
        rng = sha(torch.get_rng_state().numpy().tobytes())
        (target / "rng.sha256").write_text(rng + "\n", encoding="ascii")


if __name__ == "__main__":
    main()
