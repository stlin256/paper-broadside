"""Trace the first update of the released Atari DT on fixed Minari windows.

Missing inputs are downloaded from pinned public URLs. Only verified bytes
are cached and used. The output file must be new. No ROM or checkpoint is used.
"""
import argparse
import ast
import copy
import hashlib
import io
import json
import platform
from urllib.request import urlopen
from contextlib import redirect_stdout
from pathlib import Path

import h5py
import numpy as np
import PIL
import torch
from PIL import Image
from torch.utils.data import Dataset

COMMIT = "e2d82e68f330c00f763507b3b01d774740bee53f"
BASE_URL = f"https://raw.githubusercontent.com/kzl/decision-transformer/{COMMIT}/atari/"
FILES = {
    "create_dataset.py": "5b96823d963c7aae119f28c9cc6eb93ae06cb6923a11d5f8bad35d3af99be712",
    "run_dt_atari.py": "dd2b722ecfa94b15a2cfeffcbee02e31b13c738ec097dd46ce1d2495044e2be2",
    "run.sh": "35c6cb1383fded2bfbcb863b7b677b0e3c9174039d60fac649f25eb2dd273ae3",
    "mingpt/model_atari.py": "5218506db5cefa15239e9e890372cb923037c1fde8e46aef4d0e65b8a75f5910",
    "mingpt/trainer_atari.py": "03cf6bc2b1b2a258d6e6d7894d1c811ebb29cb2ba37fe2e8a51ca1ac586dac0f",
}
SIZES = {"create_dataset.py": 3877, "run_dt_atari.py": 3656, "run.sh": 1656,
         "mingpt/model_atari.py": 13938, "mingpt/trainer_atari.py": 13660}
DATA_URL = ("https://huggingface.co/datasets/farama-minari/atari/resolve/"
            "9bb759a7fcc0c720f944307ba4e5c3e0acac59bf/breakout/expert-v0/data/main_data.hdf5")
DATA_HASH = "d5c11e828652f9b24a57239a49cbb65f2bf9482c39f05d4a4891089487458861"
DATA_SIZE = 70286492
K = 30
SEEDS = (123, 231, 312)
TARGET = 90


def fetch(path, url, size, expected):
    cached = path.exists()
    if not cached:
        print(f"Fetching {path.name} ({size} bytes)", flush=True)
    with (path.open("rb") if cached else urlopen(url, timeout=180)) as stream:
        data = stream.read(size + 1)
    if len(data) != size or hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"Size or SHA-256 mismatch for {path.name}. No input was overwritten.")
    if not cached:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
    return data


def upstream(reader, sources):
    # Only run the pinned definitions. Do not start an Atari environment or CLI.
    ns = dict(np=np, torch=torch, Dataset=Dataset, FixedReplayBuffer=reader)
    for filename, definition in [
        ("create_dataset.py", "create_dataset"),
        ("run_dt_atari.py", "StateActionReturnDataset"),
        ("mingpt/trainer_atari.py", "TrainerConfig"),
        ("mingpt/model_atari.py", None),
    ]:
        path = "atari/" + filename
        tree = ast.parse(sources[filename], path)
        if definition:
            tree.body = [n for n in tree.body if getattr(n, "name", None) == definition]
            assert len(tree.body) == 1
        exec(compile(tree, str(path), "exec"), ns)
    return ns


def inputs(path, sources):
    # Decode only the union of the two measured windows. Other observations
    # are unused by both the timestamp generator and the selected samples.
    actions, rewards, ends, pixels = [], [], [], {}
    start = 0
    with h5py.File(path, "r") as f:
        assert len(f) == 10
        for ep in range(10):
            g = f[f"episode_{ep}"]
            a, r, terminal, trunc = (g[k][:] for k in
                                     ("actions", "rewards", "terminations", "truncations"))
            assert a.shape == r.shape == terminal.shape == trunc.shape
            assert terminal[-1] and terminal.sum() == 1 and not trunc.any()
            assert np.isfinite(r).all() and len(a) > 3 * K + 1
            assert len(g["observations"]) == len(a) + 1
            history = np.zeros((84, 84, 4), dtype=np.uint8)
            for j in range(K + 1):
                with Image.open(io.BytesIO(g["observations"][j].tobytes())) as im:
                    assert im.size == (160, 210)
                    frame = im.convert("L").resize((84, 84), Image.Resampling.BILINEAR)
                history = np.roll(history, -1, axis=2)
                history[:, :, -1] = np.asarray(frame)
                pixels[start + j] = history
            actions.append(a)
            rewards.append(r)
            start += len(a)
            ends.append(start)

    act, rew = np.concatenate(actions), np.concatenate(rewards)
    flags = np.zeros(len(act), dtype=bool)
    flags[np.array(ends) - 1] = True
    blank = np.zeros((84, 84, 4), dtype=np.uint8)

    class Reader:
        def __init__(self, **kwargs):
            self._loaded_buffers = True

        def sample_transition_batch(self, batch_size, indices):
            i, = indices
            assert batch_size == 1
            return (pixels.get(i, blank)[None], act[[i]], rew[[i]], None, None, None,
                    flags[[i]], indices)

    ns = upstream(Reader, sources)
    # Stop at the tenth termination. Upstream checks the quota before decrementing.
    np.random.seed(123)
    with redirect_stdout(io.StringIO()):
        obs, a, _, done, rtg, raw = ns["create_dataset"](1, len(act), "Breakout", "", 9)
    assert len(obs) == len(act) == 23075 and np.array_equal(done, ends)
    assert np.array_equal(a, act)
    assert np.array_equal(rtg, np.concatenate([np.cumsum(r[::-1])[::-1] for r in rewards]))
    local = np.concatenate([np.arange(len(r)) for r in rewards])
    dataset = ns["StateActionReturnDataset"]
    versions = [dataset(obs, 3 * K, a, done, rtg, t) for t in (raw, local)]
    # Count requests, not unique windows. Mirror the end-of-episode shift in
    # __getitem__ without creating 22,985 image tensors.
    requests = np.arange(len(versions[0]))
    stop = done[np.searchsorted(done, requests, side="right")]
    starts = np.minimum(requests + K, stop) - K
    orig_zero, local_zero = raw[starts] == 0, local[starts] == 0
    changed = requests[orig_zero != local_zero]
    assert np.array_equal(changed, np.sort(np.r_[done[:-1], done[:-1] + 1]))
    coverage = dict(requests=len(requests), any_index_change=int((raw[starts] != local[starts]).sum()),
                    original_zero=requests[orig_zero].tolist(), local_zero=requests[local_zero].tolist(),
                    zero_membership_changes=len(changed))
    windows, records = [], []
    for ep, start in enumerate([0] + ends[:-1]):
        assert start + 1 < len(versions[0])
        pair = []
        for offset in (0, 1):
            idx = start + offset
            x, y, r, t = versions[0][idx]
            x2, y2, r2, t2 = versions[1][idx]
            assert torch.equal(x, x2) and torch.equal(y, y2) and torch.equal(r, r2)
            assert all(j in pixels for j in range(idx, idx + K))
            assert t2.item() == offset and torch.equal(y[:, 0], torch.tensor(a[idx:idx + K]))
            pair.append((x, y, r, t, t2))
        batch = tuple(torch.stack(b) for b in zip(*pair))
        x, y, r, t, t2 = batch
        assert t.flatten().tolist() == ([0, 1] if ep == 0 else [len(actions[ep-1]) - int(ep > 1), 0])
        windows.append(batch)
        records.append(dict(episode=ep, start=start, length=len(actions[ep]),
                            first_rtg=r[0, 0, 0].item(), original=t.flatten().tolist(),
                            local=t2.flatten().tolist(),
                            input_sha256=hashlib.sha256(b"".join(z.numpy().tobytes()
                                                               for z in (x, y, r))).hexdigest()))
    assert all(torch.equal(w[0][0, 0], windows[0][0][0, 0]) for w in windows)
    return ns, windows, records, int(raw.max()), coverage


def step(model, cfg, x, y, r, t, rng):
    model.train()
    optimizer = model.configure_optimizers(cfg)
    torch.set_rng_state(rng)
    logits, loss = model(x, y, y, r, t)
    model.zero_grad()
    loss.backward()
    grad = model.global_pos_emb.grad[0]
    rows = grad.abs().sum(-1).nonzero().flatten()
    assert rows.tolist() == sorted(t.flatten().tolist())
    by_window = grad[t.flatten()].clone()
    torch.nn.utils.clip_grad_norm_(model.parameters(), cfg.grad_norm_clip)
    optimizer.step()  # learning rate scheduling in the trainer starts after this step
    return logits.detach(), loss.item(), by_window


@torch.no_grad()
def predict(model, state, row):
    model.eval()
    logits, _ = model(state, None, None, torch.tensor([[[TARGET]]]), torch.tensor([[[row]]]))
    return logits[0, -1].softmax(dim=-1)


def trial(base, cfg, rng, batch, seed, ep, count):
    x, y, r, old, new = (z[:count] for z in batch)
    a, b = copy.deepcopy(base), copy.deepcopy(base)
    pred_a, loss_a, grad_a = step(a, cfg, x, y, r, old, rng)
    pred_b, loss_b, grad_b = step(b, cfg, x, y, r, new, rng)
    assert torch.equal(pred_a, pred_b) and loss_a == loss_b
    assert torch.equal(grad_a, grad_b)
    # A change in the order of rows can cause rounding in the norm reduction.
    # Check every parameter, including the global table after mapping the rows.
    max_shared = 0.0
    for name, tensor in a.named_parameters():
        if name != "global_pos_emb":
            max_shared = max(max_shared, (tensor.detach() - b.get_parameter(name).detach()).abs().max().item())
    assert max_shared == 0
    ga, gb = (m.global_pos_emb.detach()[0] for m in (a, b))
    assert torch.equal(ga[old.flatten()], gb[new.flatten()])
    assert torch.count_nonzero(ga.abs().sum(-1)) == torch.count_nonzero(gb.abs().sum(-1)) == count
    state = x[:1, :1]
    pa, pb = predict(a, state, 0), predict(b, state, 0)
    assert torch.equal(predict(a, state, 2), predict(b, state, 2))  # neither touched row 2
    assert torch.equal(predict(a, state, old[0].item()), pb)         # match first training row
    if ep == 0:
        assert torch.equal(pa, pb)
    return dict(seed=seed, episode=ep, batch_size=count, loss=loss_a,
                raw_grad_norm_by_window=grad_a.norm(dim=1).tolist(),
                non_global_param_max_diff=max_shared, p_original=pa.tolist(), p_local=pb.tolist(),
                tv=(pa.double() - pb.double()).abs().sum().item() / 2,
                argmax_original=int(pa.argmax()), argmax_local=int(pb.argmax()))


def summary(results):
    out = []
    for size in (1, 2):
        for group in ("first", "later"):
            rows = [z for z in results if z["batch_size"] == size and
                    (z["episode"] == 0) == (group == "first")]
            tv = [z["tv"] for z in rows]
            out.append(dict(batch_size=size, group=group, pairs=len(rows),
                            changed=sum(v > 0 for v in tv),
                            argmax_changed=sum(z["argmax_original"] != z["argmax_local"] for z in rows),
                            tv_min=min(tv), tv_median=float(np.median(tv)), tv_max=max(tv)))
    return out


def main():
    if not __debug__:
        raise RuntimeError("Please run without -O. Assertions are part of the experiment.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True, help="Input cache outside the submission")
    parser.add_argument("--out", type=Path, required=True, help="New JSON output file")
    args = parser.parse_args()
    if args.out.exists() or args.out.is_symlink():
        parser.error("Choose a new --out file. Existing files are protected.")
    root = args.cache / "upstream" / "atari"
    sources = {name: fetch(root / name, BASE_URL + name, SIZES[name], digest)
               for name, digest in FILES.items()}
    data = fetch(args.cache / "cache" / "breakout.hdf5", DATA_URL, DATA_SIZE, DATA_HASH)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    with io.BytesIO(data) as replay:
        ns, windows, records, max_time, coverage = inputs(replay, sources)
    del data
    model_args = dict(vocab_size=4, block_size=3*K, n_layer=6, n_head=8, n_embd=128,
                      model_type="reward_conditioned", max_timestep=max_time)
    cfg = ns["TrainerConfig"](learning_rate=6e-4)
    results = []
    for seed in SEEDS:
        torch.manual_seed(seed)
        base = ns["GPT"](ns["GPTConfig"](**model_args))
        assert not torch.count_nonzero(base.global_pos_emb)
        rng = torch.get_rng_state()
        for ep, batch in enumerate(windows):
            for size in (1, 2):
                results.append(trial(base, cfg, rng, batch, seed, ep, size))
        print(f"Completed seed {seed}", flush=True)
    report = dict(
        software=dict(python=platform.python_version(), numpy=np.__version__, h5py=h5py.__version__,
                      pillow=PIL.__version__, torch=torch.__version__, device="cpu", threads=1),
        source=dict(upstream_commit=COMMIT, sha256=FILES, data=DATA_URL, data_sha256=DATA_HASH),
        config=dict(model=model_args, seeds=SEEDS, target=TARGET, probe_row=0, steps=1,
                    lr=cfg.learning_rate, betas=cfg.betas, clip=cfg.grad_norm_clip,
                    weight_decay=cfg.weight_decay),
        checks=["matching window content and dropout RNG", "identical initial training logits and loss",
                "equal gradient vectors at corresponding rows before clipping",
                "identical non-global parameters and matching updated rows",
                "identical first-state probabilities when reading row 2 or corresponding first rows"],
        request_counts=coverage, windows=records, summary=summary(results), trials=results)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps(report["summary"], indent=2))


if __name__ == "__main__":
    main()
