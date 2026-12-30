"""Paired DLinear tests on local ILI data and checkpoints trained in this run."""

from contextlib import redirect_stdout
from hashlib import sha256
from io import BytesIO, StringIO
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from traceback import extract_tb
from types import SimpleNamespace
from zipfile import ZipFile

import numpy as np

old = "a65bd85be6dd2f73f7b3fcea5e26374b0592e44b"
middle = "6fe4c28ff36b4228792f2bbe513e807577e4a57e"
fixed = "0c113668a3b88c4c4ee586b8c5ec3e539c4de5a6"
horizons = (24, 36, 48, 60)


def evaluate(version):
    sys.path.insert(0, os.getcwd())
    import torch
    import pandas as pd
    from data_provider.data_factory import data_provider
    from utils.metrics import metric

    torch.set_num_threads(1)

    def count(data, h, b):
        ili = data == "custom"
        args = SimpleNamespace(
            data=data,
            train_only=False,
            embed="timeF",
            freq="h",
            features="M",
            target="OT",
            num_workers=0,
            batch_size=b,
            seq_len=104 if ili else 336,
            label_len=18 if ili else 48,
            pred_len=h,
            root_path="./dataset/",
            data_path="national_illness.csv" if ili else "ETTh1.csv",
        )
        with redirect_stdout(StringIO()):
            dataset, loader = data_provider(args, "test")
        ids = [k for batch in loader.batch_sampler for k in batch]
        total = (193 if ili else 2880) - h + 1
        used = total // b * b if version == old else total
        assert len(dataset) == total and ids == list(range(used))
        print(data, h, "batch", b, "windows", total, "used", used, "omitted", total - used)
        return used

    print("revision", version, flush=True)
    if version != middle:
        date = pd.date_range("2000-01-01", periods=17420, freq="h")
        df = pd.DataFrame(
            {
                "date": date,
                **{c: np.arange(len(date)) for c in "abcdef"},
                "OT": np.arange(len(date)),
            }
        )
        df.to_csv("dataset/ETTh1.csv", index=False)
        count("ETTh1", 96, 32)
        for b in (1, 8, 16, 32):
            n = count("custom", 36, b)
            true = np.arange(1.0, 159.0)[:, None, None]
            pred = true.copy()
            pred[128:] += 1
            mae, mse = metric(pred[:n], true[:n])[:2]
            print(f"tail-unit probe: MAE={mae:.6f} MSE={mse:.6f}")
            assert np.allclose([mae, mse], (n - 128) / n)
            assert metric(true[:n] + 1, true[:n])[:2] == (1, 1)
        print("unit error on all origins: MAE=MSE=1")
    for h in (36,) if version == middle else horizons:
        n = count("custom", h, 32)
        sys.argv = (
            "run_longExp.py --is_training "
            + str(int(version == old))
            + " --root_path ./dataset/ --data_path national_illness.csv "
            + f"--model_id national_illness_104_{h} --model DLinear --data custom "
            + f"--features M --seq_len 104 --label_len 18 --pred_len {h} "
            + "--enc_in 7 --des Exp --itr 1 --batch_size 32 --learning_rate 0.01 --num_workers 0"
        ).split()
        buf = StringIO()
        try:
            with redirect_stdout(buf):
                runpy.run_path("run_longExp.py", run_name="__main__")
        except ValueError as exc:
            if version == middle and "inhomogeneous shape" in str(exc):
                where = extract_tb(exc.__traceback__)[-1]
                assert Path(where.filename).name == "exp_main.py" and where.lineno == 280
                print("intermediate version: exp_main.py:280 ValueError, inhomogeneous shape")
                return
            raise
        output = buf.getvalue()
        match = re.search(r"mse:([0-9.e+-]+), mae:([0-9.e+-]+)", output)
        mse, mae = map(float, match.groups())
        (file,) = Path("results").glob(f"national_illness_104_{h}_*/pred.npy")
        yhat = np.load(file, allow_pickle=False)
        assert yhat.shape == (n, h, 7)
        # Independently build targets from the source CSV with train-only scaling.
        raw = pd.read_csv("dataset/national_illness.csv").iloc[:, 1:].to_numpy(dtype=np.float64)
        assert raw.shape == (966, 7)
        z = (raw - raw[:676].mean(0)) / raw[:676].std(0)
        truth = np.stack([z[i : i + h] for i in range(773, 773 + n)]).astype(np.float32)
        errors = yhat - truth
        assert np.allclose([mse, mae], [(errors**2).mean(), np.abs(errors).mean()], rtol=1e-6)
        np.save(f"errors-{h}.npy", errors)
        print(
            "trained" if version == old else "reloaded",
            "H",
            h,
            "shape",
            yhat.shape,
            f"MSE={mse:.6f} MAE={mae:.6f}",
            flush=True,
        )


def paired(repo, data):
    assert (
        sha256(data.read_bytes()).hexdigest()
        == "93601f64d2566dc796ca4305adad8b8560c2db1a1ff04543c3bd813a7263570a"
    )
    with TemporaryDirectory() as tmp:
        for version in (old, middle, fixed):
            dest = Path(tmp) / version
            bundle = subprocess.check_output(
                [
                    "git",
                    "-C",
                    str(repo),
                    "archive",
                    "--format=zip",
                    version,
                    "data_provider",
                    "utils",
                    "models",
                    "exp",
                    "layers",
                    "run_longExp.py",
                ]
            )
            with ZipFile(BytesIO(bundle)) as arc:
                arc.extractall(dest)
            (dest / "dataset").mkdir()
            shutil.copyfile(data, dest / "dataset/national_illness.csv")
            if version != old:
                shutil.copytree(Path(tmp) / old / "checkpoints", dest / "checkpoints")
            env = dict(
                os.environ, CUDA_VISIBLE_DEVICES="-1", MPLBACKEND="Agg", OMP_NUM_THREADS="1"
            )
            subprocess.run(
                [sys.executable, str(Path(__file__).resolve()), "--worker", version],
                cwd=dest,
                env=env,
                check=True,
            )
        print("Paired prefix check and errors on restored windows")
        for h in horizons:
            a, b = [np.load(Path(tmp) / rev / f"errors-{h}.npy") for rev in (old, fixed)]
            n = len(a)
            diff = np.max(np.abs(a - b[:n]))
            assert diff < 1e-5
            tail = b[n:]
            print(
                "H",
                h,
                "max_prefix_diff",
                float(diff),
                "restored",
                len(tail),
                f"tail_MSE={(tail**2).mean():.6f} tail_MAE={np.abs(tail).mean():.6f}",
            )
            assert np.isclose((b**2).mean(), ((a**2).sum() + (tail**2).sum()) / b.size)


if __name__ == "__main__":
    if sys.argv[1] == "--worker":
        evaluate(sys.argv[2])
    else:
        paired(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
