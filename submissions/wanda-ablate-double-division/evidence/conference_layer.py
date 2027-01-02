"""Check ICLR's pruning class on the first decoder layer, without a full model score."""
import argparse
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import conference
import run_wanda as run
from wanda_source import check


class Done(Exception):
    pass


def install(args, code, original, archive):
    import numpy as np
    import torch
    import lib.ablate as a
    original(args, code)
    impl = [conference.stage(args.source, archive, args.out, v)[0] for v in (0, 1)]
    native = a.AblateGPT.add_batch
    cache, seen = {}, []
    write = run.table(args.out, "iclr_layer", "matrix format total m0 m1 mask_xor z0 z1 "
                      "zero_xor miss0 miss1 extra0 extra1 changed")
    hashes = (args.out / "iclr_layer.sha256").open("x", buffering=1)
    formats = ((.5, 0, 0), (.5, 4, 8), (.5, 2, 4), (.7, 0, 0))

    def log(key, value):
        raw = value if isinstance(value, str) else sha256(value.tobytes()).hexdigest()
        print(raw, " " + key, file=hashes)

    def record(obj, x, y):
        check(x.dtype == torch.float16 and x.shape[:2] == (1, 2048), "input")
        cache.setdefault(obj, []).append(x.detach().cpu().contiguous())
        return native(obj, x, y)

    @torch.no_grad()
    def step(obj, arg, sparsity, *rest, **kw):
        # No changes to this layer have been made in the GitHub run.
        i = len(seen)
        check(sparsity == .5 and kw.get("mask") is not None, "starting method")
        batch = cache.pop(obj)
        check(len(batch) == 128 and len(cache) == 6-i, "first layer")
        h = sha256()
        for x in batch:
            h.update(memoryview(x.numpy()))
        log(f"input/{i}", h.hexdigest())
        log(f"before/{i}", obj.layer.weight.detach().cpu().numpy())
        saved = {}
        for v, make in enumerate(impl):
            # Re-use that arm's calibration across the four sparsity formats.
            acc = make(obj.layer)
            for x in batch:
                acc.add_batch(x.to(obj.dev), None)
            check(torch.equal(acc.H, obj.H), "common H")
            if v == 0:
                check(torch.equal(acc.scaler_row, obj.scaler_row), "original scale")
            log(f"{v}/{i}-H", acc.H.cpu().numpy())
            log(f"{v}/{i}-scale", acc.scaler_row.cpu().numpy())
            for fmt, (share, n, m) in enumerate(formats):
                layer = deepcopy(obj.layer)
                prune = make(layer)
                prune.H = acc.H.clone()
                prune.scaler_row = acc.scaler_row.clone()
                prune.nsamples = acc.nsamples
                plan = prune.get_wanda_mask(share)
                if not fmt and not v:
                    check(torch.equal(plan, kw["mask"]), "initial selection")
                mask = plan.cpu().numpy()
                prune.fasterprune(share, mask=plan, prune_n=n, prune_m=m,
                                  blocksize=128, percdamp=.01)
                output = layer.weight.detach().cpu().numpy()
                check(np.isfinite(output).all(), "finite layer weights")
                zero = output == 0
                for tag, value in (("mask", mask), ("zeros", np.packbits(zero)), ("after", output)):
                    log(f"{v}/{fmt}/{i}-{tag}", value)
                if not v:
                    saved[fmt] = (mask, zero, output)
                else:
                    p, z, y = saved.pop(fmt)
                    write([i, fmt, output.size, p.sum(), mask.sum(), (p ^ mask).sum(),
                           z.sum(), zero.sum(), (z ^ zero).sum(), (p & ~z).sum(),
                           (mask & ~zero).sum(), (z & ~p).sum(), (zero & ~mask).sum(),
                           np.count_nonzero(output != y)])
                print("matrix", i, "version", v, "format", fmt, flush=True)
                del layer, prune, plan
            del acc
        seen.append(i)
        if len(seen) == 7:
            hashes.close()
            raise Done()

    a.AblateGPT.add_batch = record
    a.AblateGPT.fasterprune = step


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("source", "model", "data", "archive", "out"):
        p.add_argument(arg, type=Path)
    args = p.parse_args()
    check(args.model.name == "open_llama_7b", "OpenLLaMA-7B")
    archive = args.archive.resolve()
    check(sha256(archive.read_bytes()).hexdigest() == conference.ZIP, "ICLR archive")
    out = args.out.resolve()
    prior = run.observe
    run.observe = lambda opts, code: install(opts, code, prior, archive)
    sys.argv = [sys.argv[0], str(args.source), str(args.model), str(args.data), str(out),
                "--method", "ablate_wanda_seq", "--format", "unstructured"]
    try:
        run.main()
    except Done:
        (out / "iclr-done").write_text("first layer only, no full model score\n")
    else:
        raise ValueError("first layer not reached")


if __name__ == "__main__":
    main()
