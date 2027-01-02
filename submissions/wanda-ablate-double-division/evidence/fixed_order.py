"""Post hoc order check with one frozen set of seven first-layer inputs."""
import argparse
from hashlib import sha256
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_wanda as run
from wanda_source import check, copy_code, read_class


class Complete(Exception):
    pass


def reference(weight, squares, v, reverse):
    """Compute the closed form, without calling the implementation's scaler or mask."""
    import numpy as np
    x = squares[::-1] if reverse else squares
    n = len(x)
    coeff = np.ones(n) / n if v else 2.0 / (n * np.arange(1, n+1))
    means = np.array([math.fsum(col) for col in (x * coeff[:, None]).T])
    norm = np.sqrt(means)
    mask = np.zeros(weight.shape, dtype=np.bool_)
    for i in range(0, len(weight), 256):
        score = np.abs(weight[i:i+256].astype(np.float64)) * norm
        order = np.argsort(score, axis=-1, kind="stable")
        np.put_along_axis(mask[i:i+256], order[:, :weight.shape[1]//2], True, axis=1)
    return mask


def install(args, code, original):
    import numpy as np
    import torch
    import lib.ablate as a
    original(args, code)
    other = args.out / "moved"
    copy_code(args.source, other, True)
    implementations = [read_class(root, "ablate", "AblateGPT") for root in (code, other)]
    native = a.AblateGPT.add_batch
    cache = {}
    seen = []
    write = run.table(args.out, "fixed", "matrix version total native reference "
                      "fwd_gap rev_gap shared native_only ref_only")
    hashes = (args.out / "fixed.sha256").open("x", buffering=1)

    def record(obj, x, y):
        check(x.dtype == torch.float16 and x.shape[:2] == (1, 2048), "inputs")
        cache.setdefault(obj, []).append(x.detach().cpu().contiguous())
        return native(obj, x, y)

    def check_mask(obj, arg, sparsity, *rest, **kw):
        i = len(seen)
        check(sparsity == 0.5 and kw.get("mask") is not None, "unstructured selection")
        batch = cache.pop(obj)
        check(len(batch) == 128 and len(cache) == 6-i, "first layer")
        w = obj.layer.weight.detach().cpu().numpy()
        squares = []
        activation = sha256()
        for inp in batch:
            host = inp.numpy()
            activation.update(memoryview(host))
            x = host[0].astype(np.float64)
            squares.append(np.einsum("ij,ij->j", x, x))
        squares = np.stack(squares)
        check(np.isfinite(squares).all(), "input energies")
        print(activation.hexdigest(), " input/"+str(i), file=hashes)
        print(sha256(w.tobytes()).hexdigest(), " before/"+str(i), file=hashes)
        for v in (0, 1):
            raw, ref = [], []
            for q in (0, 1):
                acc = implementations[v](obj.layer)
                for inp in (batch if q == 0 else reversed(batch)):
                    acc.add_batch(inp.to(obj.dev), None)
                choice = acc.get_wanda_mask(.5, 0, 0)
                if v == q == 0:
                    check(torch.equal(choice, kw["mask"]), "main vs direct mask")
                    check(torch.equal(acc.scaler_row, obj.scaler_row), "main vs direct scale")
                raw.append(choice.cpu().numpy())
                ref.append(reference(w, squares, v, q))
                for k, val in [("scale", acc.scaler_row.cpu().numpy()), ("H", acc.H.cpu().numpy()),
                               ("mask", raw[-1]), ("fp64", ref[-1])]:
                    print(sha256(val.tobytes()).hexdigest(), f" {v}/{q}/{i}-{k}", file=hashes)
                check(int(raw[-1].sum()) == int(ref[-1].sum()) == w.size // 2, "mask count")
                del acc, choice, val
            x = raw[0] ^ raw[1]
            y = ref[0] ^ ref[1]
            write([i, v, w.size, x.sum(), y.sum(), (raw[0] ^ ref[0]).sum(),
                   (raw[1] ^ ref[1]).sum(), (x & y).sum(), (x & ~y).sum(), (~x & y).sum()])
        seen.append(i)
        print("matrix", i, "checked", flush=True)
        if len(seen) == 7:
            hashes.close()
            raise Complete()

    a.AblateGPT.add_batch = record
    a.AblateGPT.fasterprune = check_mask


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for k in ("source", "model", "data", "out"):
        cli.add_argument(k, type=Path)
    args = cli.parse_args()
    check(args.model.name == "open_llama_7b", "model")
    out = args.out.resolve()
    original = run.observe
    run.observe = lambda args, code: install(args, code, original)
    sys.argv += ["--method", "ablate_wanda_seq", "--format", "unstructured"]
    try:
        run.main()
    except Complete:
        (out / "fixed-done").write_text("7 matrices, stop before updating weights\n")
    else:
        raise ValueError("did not intercept first-layer masks")


if __name__ == "__main__":
    main()
