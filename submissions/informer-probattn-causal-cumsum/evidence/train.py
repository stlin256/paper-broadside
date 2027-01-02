"""Run one isolated upstream experiment with the same schedule in both arms."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import runpy
import shutil
import sys
import tempfile

ATTN = "d9a294d829371759f1984f9f8fee12408774dda1a3de662313151d86e8513528"
DATA = {1: "f18de3ad269cef59bb07b5438d79bb3042d3be49bdeecf01c1cd6d29695ee066",
        2: "a3dc2c597b9218c7ce1cd55eb77b283fd459a1d09d753063f944967dd6b9218b"}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def stage(src, dest, arm):
    """Copy the selected local checkout privately. Change only the causal initializer."""
    for f in sorted(src.rglob("*.py")):
        path = f.relative_to(src)
        if path.parts[0] not in ("data", "exp", "models", "utils", "main_informer.py"):
            continue
        target = dest / path
        target.parent.mkdir(parents=True, exist_ok=True)
        content = f.read_bytes()
        if path.as_posix() == "models/attn.py":
            assert sha(content) == ATTN
            if arm == 1:
                lines = content.splitlines(keepends=True)
                line = lines[77]
                assert line.strip().endswith(b"V.cumsum(dim=-2)")
                divisor = b" / torch.arange(1, L_V + 1, dtype=V.dtype, device=V.device)[None, None, :, None]"
                lines[77] = line.rstrip() + divisor + line[len(line.rstrip()):]
                content = b"".join(lines)
        target.write_bytes(content)
    changed = [f.relative_to(dest).as_posix() for f in dest.rglob("*.py")
               if f.read_bytes() != (src / f.relative_to(dest)).read_bytes()]
    assert changed == (["models/attn.py"] if arm == 1 else [])
    return sha((dest / "models/attn.py").read_bytes())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path, help="reviewed Informer2020 checkout")
    p.add_argument("data", type=Path, help="path to ETT-small")
    p.add_argument("out", type=Path, help="new local directory; do not distribute")
    p.add_argument("dataset", type=int, choices=DATA)
    p.add_argument("seed", type=int)
    p.add_argument("arm", type=int, choices=(0, 1), help="0 upstream, 1 prefix average")
    p.add_argument("--swap-factor", action="store_true", help="extra short experiment only")
    a = p.parse_args()
    assert __debug__
    src, data, out = [f.resolve() for f in (a.source, a.data, a.out)]
    name = "ETTh%d" % a.dataset
    assert sha((data / (name + ".csv")).read_bytes()) == DATA[a.dataset]
    out.mkdir(parents=True, exist_ok=False)
    os.chdir(out)
    sys.dont_write_bytecode = True
    import numpy as np
    import torch
    import pandas as pd
    random.seed(a.seed)
    np.random.seed(a.seed)
    torch.manual_seed(a.seed)
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True
    desc = dict(dataset=a.dataset, seed=a.seed, arm=a.arm, torch=str(torch.__version__),
                python=sys.version.split()[0], numpy=np.__version__, pandas=pd.__version__,
                gpu=torch.cuda.get_device_name(0) if torch.cuda.is_available() else None)
    print("versions", desc, flush=True)

    def fingerprint(module, batch):
        if type(module).__name__ != "Informer":
            return
        hook.remove()
        h = hashlib.sha256()
        for k, v in module.state_dict().items():
            h.update(k.encode())
            h.update(v.detach().cpu().contiguous().numpy().tobytes())
        desc["initial"] = h.hexdigest()
        desc["first_batch"] = sha(b"".join(v.detach().cpu().numpy().tobytes() for v in batch))
        print("initial state", desc["initial"], "first batch", desc["first_batch"], flush=True)

    hook = torch.nn.modules.module.register_module_forward_pre_hook(fingerprint)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        folder = Path(tmp)
        desc["attn"] = stage(src, folder, a.arm)
        sys.path.insert(0, str(folder))
        sys.argv = ["main_informer.py", "--model", "informer", "--data", name,
                    "--features", "M", "--seq_len", "48", "--label_len", "48",
                    "--pred_len", "24", "--e_layers", "2", "--d_layers", "1",
                    "--attn", "prob", "--des", "Exp", "--itr", "1",
                    "--root_path", str(data)]
        if a.swap_factor:
            desc["factor"] = 5 if a.dataset == 1 else 3
            sys.argv.extend(["--factor", str(desc["factor"])])
        elif a.dataset == 1:
            sys.argv.extend(["--factor", "3"])
        runpy.run_path(str(folder / "main_informer.py"), run_name="__main__")
        assert Path(sys.modules["models.attn"].__file__).resolve() == folder / "models/attn.py"
        assert desc["initial"] and desc["first_batch"]
    for f in ("pred", "true", "metrics"):
        path, = out.glob("results/*/" + f + ".npy")
        desc[f] = sha(path.read_bytes())
    desc["cpu_rng_final"] = sha(torch.get_rng_state().numpy().tobytes())
    if torch.cuda.is_available():
        desc["gpu_rng_final"] = sha(torch.cuda.get_rng_state().cpu().numpy().tobytes())
    (out / "run.json").write_text(json.dumps(desc, indent=2) + "\n", encoding="utf-8")
    print("completed", name, a.seed, a.arm, desc["pred"], flush=True)


if __name__ == "__main__":
    main()
