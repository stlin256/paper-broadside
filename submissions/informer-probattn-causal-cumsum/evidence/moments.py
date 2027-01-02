"""Post-hoc scale check at the first decoder normalizer, no new accuracy trials."""
import argparse
import csv
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from train import sha, DATA, stage


def row_statistics(keys, x, y, z):
    length = 1056 if keys[0] == 3 else 72
    assert x.shape == y.shape == z.shape == (32, length, 512)
    assert x.dtype == y.dtype == z.dtype == np.float32
    np.testing.assert_allclose(x+y, z, rtol=1e-6, atol=1e-6)
    for last in (0, 1):
        sample = slice(-1, None) if last else slice(None)
        def centered(tensor):
            values = tensor[:, sample, :].astype(np.float64)
            return values - values.mean(axis=2, keepdims=True)
        u,v,w = [centered(q) for q in (x,y,z)]
        vx, vy, cov, vz = [np.mean(a*b) for a,b in ((u,u),(v,v),(u,v),(w,w))]
        np.testing.assert_allclose(vx+vy+2*cov, vz, rtol=1e-6, atol=1e-8)
        assert all(np.isfinite(t) for t in (vx,vy,cov,vz))
        yield [*keys,last,u.size//512,512,*[format(t,'.15g') for t in (vx,vy,cov,vz)]]


def saved(directory, prefix):
    for series in (1,2):
        for k in range(5):
            for trained in (0,1):
                shared = None
                for tested in (0,1):
                    keys = series,k,trained,tested
                    path = directory / ("-".join(map(str, keys))+"-101")
                    with np.load(path/"layers.npz", allow_pickle=False) as a:
                        pred = np.load(path/"pred.npy", mmap_mode="r", allow_pickle=False)[:32]
                        np.testing.assert_array_equal(a["forecast"], pred)
                        x,y,z = a["skip"],a["projected"],a["residual"]
                        if shared is None:
                            shared = x
                        else:
                            np.testing.assert_array_equal(shared,x)
                        yield from row_statistics(keys,x,y,z)
                print(prefix, series, k, trained, "same inputs, both saved predictions matched")


def replay(src, data, runs, directory, arm, seeds):
    """Replay just the first of the 67 long-horizon batches. Check against the saved draw."""
    import torch
    from retest import reset

    assert sha((data/"ETTh1.csv").read_bytes()) == DATA[1]
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True
    with tempfile.TemporaryDirectory() as dest:
        tmp = Path(dest)
        old = Path.cwd()
        try:
            digest = stage(src, tmp, arm)
            sys.path.insert(0, str(tmp))
            os.chdir(tmp)
            sys.argv = ["main_informer.py","--model","informer","--data","ETTh1",
                        "--features","M","--seq_len","336","--label_len","336","--pred_len","720",
                        "--e_layers","2","--d_layers","1","--attn","prob","--des","Exp","--itr","0",
                        "--root_path",str(data)]
            setup = runpy.run_path(str(tmp/"main_informer.py"),run_name="__main__")
            assert Path(sys.modules["models.attn"].__file__).resolve() == tmp/"models/attn.py"
            for k in seeds:
                key = f"3-{k}-{arm}"
                run = runs / key
                state = json.loads((run/"run.json").read_bytes())
                assert (state["attn"], state["horizon"], state["arm"], state["seed"]) == (digest,720,arm,k)
                record = directory/f"{key}-{arm}-101"
                assert sha((record/"true.npy").read_bytes()) == state["true"]
                reset(k)
                exp = setup["Exp"](setup["args"])
                ckpt, = run.glob("checkpoints/*/checkpoint.pth")
                params = torch.load(ckpt,map_location="cpu",weights_only=True)
                exp.model.load_state_dict(params, strict=True)
                memo = {}

                def branch(module, inputs, result):
                    memo["x"] = inputs[0].detach().cpu().numpy().copy()
                    memo["y"] = result[0].detach().cpu().numpy().copy()

                def before_norm(module, inputs):
                    memo["z"] = inputs[0].detach().cpu().numpy().copy()

                layer = exp.model.decoder.layers[0]
                handles = [layer.self_attention.register_forward_hook(branch),
                           layer.norm1.register_forward_pre_hook(before_norm)]
                reset(101)
                test, loader = exp._get_data(flag="test")
                exp.model.eval()
                assert len(loader) == 67 and not layer.dropout.training
                values = next(iter(loader))
                pred, target = exp._process_one_batch(test,*values)
                for handle in handles:
                    handle.remove()
                for obj,f in ((pred,"pred.npy"),(target,"true.npy")):
                    saved_array = np.load(record/f, mmap_mode="r", allow_pickle=False)
                    assert saved_array.shape == (2144,720,7)
                    np.testing.assert_array_equal(obj.detach().cpu().numpy(), saved_array[:32])
                yield from row_statistics((3,k,arm,arm),memo["x"],memo["y"],memo["z"])
                print("long", k, arm, "first prediction and target matched",flush=True)
                del pred,target,memo,layer,exp,params
        finally:
            os.chdir(old)


def main():
    assert __debug__
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("source","data","runs","retest","out"):
        p.add_argument(k, type=Path)
    p.add_argument("mode", choices=["short","0","1"])
    p.add_argument("--seeds",nargs="+",type=int,default=list(range(5)),choices=range(5))
    args = p.parse_args()
    src, data, runs, retest, out = (q.resolve() for q in
                                   (args.source,args.data,args.runs,args.retest,args.out))
    out.mkdir(parents=True,exist_ok=True)
    results = retest/"results"
    if args.mode == "short":
        assert args.seeds == list(range(5))
        rows = list(saved(results,"short"))
        assert len(rows) == 80
    else:
        assert len(set(args.seeds)) == len(args.seeds)
        rows = list(replay(src,data,runs,results,int(args.mode),args.seeds))
        assert len(rows) == 2*len(args.seeds)
    with (out/f"moments-{args.mode}.csv").open("x",encoding="ascii",newline="") as f:
        write = csv.writer(f,lineterminator="\n")
        write.writerow("series seed trained evaluated last rows features vx vy cov vz".split())
        write.writerows(rows)


if __name__ == "__main__":
    main()
