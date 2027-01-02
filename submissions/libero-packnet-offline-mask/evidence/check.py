"""Check PackNet's old-task effective weights. No training data or external checkpoints.
CPython 3.12, torch 2.8.0 CPU. Read only the hash-pinned LIBERO files below.
"""

import argparse
import ast
from hashlib import sha256
from io import BytesIO
import json
import os
import textwrap
from pathlib import Path
from types import SimpleNamespace as NS
from urllib.request import urlopen

import torch
import torch.nn as nn

REV = "8f1084e3132a39270c3a13ebe37270a43ece2a01"
ORIGIN = f"https://raw.githubusercontent.com/Lifelong-Robot-Learning/LIBERO/{REV}/"
FILES = {
    "eval": (
        "libero/lifelong/evaluate.py",
        "84dea8f168406884e460acd5df9d2dcab5802e297b9a7b4333a5c17fcb24b50f",
    ),
    "pack": (
        "libero/lifelong/algos/packnet.py",
        "34e6c7f42d781fae2f824068d9a5121971a7e1feba2e05a292e893e48e88a226",
    ),
    "metric": (
        "libero/lifelong/metric.py",
        "4fe37407f23cd9c1ceb4c93670f308d2fed6d34b2c2139d86123702c849cabcb",
    ),
    "base": (
        "libero/lifelong/algos/base.py",
        "2cdf82c29af629df4c6625c74a45a7b7b36b6f605d0d8d4659f76811fc4c6658",
    ),
    "utils": (
        "libero/lifelong/utils.py",
        "d1df48c6984a2938d60eebf70ba1c61cd2ea512e859fa0ed11abfc550beee3f1",
    ),
    "head": (
        "libero/lifelong/models/policy_head.py",
        "8a5ad5890e84c700d26bfde58c6de833107e6ceab832494ce803ae47a027d4e0",
    ),
    "bc": (
        "libero/lifelong/models/bc_transformer_policy.py",
        "41c98aa445432eca58b31293148dd20b726e95f34d3cfb55f4358e0af63016e9",
    ),
    "config": (
        "libero/configs/lifelong/packnet.yaml",
        "9c443ac203fa110469d95d549e385af589b07d8130f2b38d74a4129d9759d43d",
    ),
    "cfg_bc": (
        "libero/configs/policy/bc_transformer_policy.yaml",
        "9a13955b95968b86cea49c8e19eeab79899a7b69cd589eb03f7201ef87f198e3",
    ),
    "cfg_head": (
        "libero/configs/policy/policy_head/gmm_head.yaml",
        "5d5f7a131ecaebfdfa7d0e74a5a9a6149f90f11696da0b84e751cebd837e1853",
    ),
}


def read_sources(root):
    contents = {}
    for name, (path, digest) in FILES.items():
        if root is None:
            with urlopen(ORIGIN + path, timeout=60) as response:
                data = response.read()
        else:
            data = (root / path).read_bytes()
        if sha256(data).hexdigest() != digest:
            raise ValueError("Unexpected version: " + path)
        contents[name] = data.decode("utf-8")
    return contents


def block(text, start, stop):
    """Take a reviewed source interval without changing the order of statements."""
    return textwrap.dedent("\n".join(text.splitlines()[start - 1 : stop]))


def components(src):
    # Keep upstream methods in their class context, omitting registration and simulator imports.
    base = ast.parse(src["base"])
    select = next(n for n in base.body if isinstance(n, ast.ClassDef) and n.name == "Sequential")
    select.keywords = []  # remove AlgoMeta registry only
    select.body = [
        m
        for m in select.body
        if isinstance(m, ast.FunctionDef) and m.name in {"__init__", "start_task", "reset"}
    ]
    pack = next(
        n
        for n in ast.parse(src["pack"]).body
        if isinstance(n, ast.ClassDef) and n.name == "PackNet"
    )
    pack.body = [
        m
        for m in pack.body
        if isinstance(m, ast.FunctionDef)
        and m.name in {"__init__", "pruning_mask", "prune", "start_task", "get_eval_algo"}
    ]
    head = next(
        n
        for n in ast.parse(src["head"]).body
        if isinstance(n, ast.ClassDef) and n.name == "GMMHead"
    )
    funcs = [
        n
        for n in ast.parse(src["utils"]).body
        if isinstance(n, ast.FunctionDef)
        and n.name in {"safe_device", "torch_save_model", "torch_load_model"}
    ]
    # No imports, entry point or third-party checkpoint is run. Only locally created
    # CPU tensors and this script's own configuration travel through torch.save/load.
    ns = dict(
        nn=nn,
        torch=torch,
        F=torch.nn.functional,
        D=torch.distributions,
        os=os,
        print=lambda *a, **kw: None,
        LIBERO_SPATIAL=lambda: NS(n_tasks=10),
    )
    nodes = ast.Module(body=funcs + [select, pack, head], type_ignores=[])
    exec(compile(nodes, "pinned_methods", "exec"), ns)
    save, load = ns["torch_save_model"], ns["torch_load_model"]
    store = {}

    def write_buffer(model, path, **kw):
        store[path] = BytesIO()
        save(model, store[path], **kw)

    def read_buffer(path, **kw):
        store[path].seek(0)
        with torch.serialization.safe_globals([NS]):
            return load(store[path], **kw)

    ns["torch_save_model"], ns["torch_load_model"] = write_buffer, read_buffer
    ns["get_policy_class"] = lambda kind: Policy
    ns["algo_map"] = {"packnet": "PackNet"}

    class Policy(nn.Module):
        def __init__(self, cfg, shape_meta):
            super().__init__()
            kind = cfg.policy.policy_type
            if kind == "linear":
                self.net = nn.Linear(4, 1, bias=False)
            elif kind == "conv":
                self.net = nn.Conv2d(4, 1, 1, bias=False)
            elif kind == "gmm":
                self.net = ns["GMMHead"](
                    input_size=64,
                    output_size=7,
                    hidden_size=1024,
                    num_layers=2,
                    num_modes=5,
                    min_std=0.0001,
                    low_eval_noise=False,
                )
            else:
                raise ValueError(kind)

        def reset(self):
            pass

    # The actual metric conditional and the actual standalone branch, including
    # creation of a fresh algorithm. Standalone starts just after config loading.
    ns["source"] = src["eval"]
    ns["online"] = compile(block(src["metric"], 62, 65), "metric.py:62-65", "exec")
    ns["offline"] = compile(block(src["eval"], 164, 179), "evaluate.py:164-179", "exec")
    assert "prune_perc: 0.75" in src["config"]
    assert "embed_size: 64" in src["cfg_bc"] and "hidden_size: 1024" in src["cfg_head"]
    assert "dist = self.policy_head(x[:, -1])" in src["bc"]
    return ns


def cfg(kind):
    return NS(
        lifelong=NS(algo="PackNet", prune_perc=0.75),
        device="cpu",
        policy=NS(policy_type=kind),
        experiment_dir="memory",
        shape_meta={},
        train=NS(
            loss_scale=1.0,
            scheduler=None,
            optimizer=NS(name="torch.optim.AdamW", kwargs=dict(lr=0.0001, weight_decay=0.0001)),
        ),
        benchmark_name="LIBERO_SPATIAL",
    )


def layers(algo):
    for i, module in enumerate(algo.policy.modules()):
        if isinstance(module, (nn.Conv2d, nn.Linear)):
            yield i, module.weight


def snapshot(ns, source):
    name = "task_model.pth"
    ns["torch_save_model"](
        source.policy, name, cfg=source.cfg, previous_masks=source.previous_masks
    )
    return ns["torch_load_model"](name, map_location="cpu")


def compare(ns, live, task_id):
    sd, config, saved = snapshot(ns, live)
    a = dict(algo=live, cfg=config, task_id=task_id)
    exec(ns["online"], ns, a)
    online = a["algo"]
    b = dict(sd=sd, cfg=config, previous_mask=saved, args=NS(task_id=task_id, algo="packnet"))
    exec(ns["offline"], ns, b)
    offline = b["algo"]
    offline.eval()
    for alg in (online, offline):
        alg.reset()
    assert offline.policy.previous_mask is saved
    assert all(not m.any() for m in offline.previous_masks.values())
    assert all(torch.equal(v, sd[k]) for k, v in offline.policy.state_dict().items())
    count = 0
    for (i, x), (j, y), (_, w) in zip(layers(online), layers(offline), layers(live), strict=True):
        active = (saved[i] > 0) & (saved[i] <= task_id + 1)
        assert i == j and torch.equal(x, w * active) and torch.equal(y, w)
        count += int(torch.count_nonzero(x != y))
    return online, offline, saved, count


def counterfactual(ns, live, task_id, fix_field, fix_order):
    """Ablations on the standalone block. Do not change any saved weights."""
    sd, config, saved = snapshot(ns, live)
    nodes = ast.parse(block(ns["source"], 164, 179))
    fresh, field, mask, restore = nodes.body
    if fix_field:
        field = ast.parse("algo.previous_masks = previous_mask").body[0]
    nodes.body = [fresh, field] + ([restore, mask] if fix_order else [mask, restore])
    b = dict(sd=sd, cfg=config, previous_mask=saved, args=NS(task_id=task_id, algo="packnet"))
    exec(compile(nodes, "one_factor_controls", "exec"), ns, b)
    return b["algo"].policy.net


def small(ns, kind):
    live = ns["PackNet"](10, cfg(kind))
    layer = live.policy.net
    x = torch.tensor([[1.0, 1.0, 0.0, 0.0], [1.0, 0.0, 0.0, 0.0]])
    if kind == "conv":
        x = x[:, :, None, None]
    live.start_task(0)
    layer.weight.view(-1).copy_(torch.tensor([2.0, 0.5, 0.3, 0.1]))
    live.prune()
    a, b, _, n = compare(ns, live, 0)
    assert n == 0 and torch.equal(a.policy.net(x), b.policy.net(x))
    first = a.policy.net(x).flatten().tolist()
    live.start_task(1)
    layer.weight.view(-1)[1:].copy_(torch.tensor([-3.0, 0.2, 0.1]))
    live.prune()
    results = {"first_checkpoint_task0": first, "weights": layer.weight.flatten().tolist()}
    for tid in (0, 1):
        a, b, saved, n = compare(ns, live, tid)
        pred = [algo.policy.net(x).flatten().tolist() for algo in (a, b)]
        results["mask"] = next(iter(saved.values())).flatten().tolist()
        results[f"second_checkpoint_task{tid}"] = {
            "online": pred[0],
            "standalone": pred[1],
            "weight_differences": n,
        }
        assert pred == ([[2, 2], [-1, 2]] if tid == 0 else [[-1, 2], [-1, 2]])
    assert results["mask"] == [1, 2, 0, 0] and results["weights"] == [2, -3, 0, 0]
    controls = {}
    for f, o in [(False, False), (True, False), (False, True), (True, True)]:
        net = counterfactual(ns, live, 0, f, o)
        controls[f"field_{int(f)}_order_{int(o)}"] = net(x)[0].item()
    assert list(controls.values()) == [-1, -1, 0, 2]
    results["old_task_controls_first_input"] = controls
    return results


def head_case(ns, seed):
    """A synthetic feature probe on the released GMM action head, without policy training."""
    torch.manual_seed(seed)
    source = ns["PackNet"](10, cfg("gmm"))
    source.start_task(0)
    source.prune()
    # Fill only unallocated coordinates from a second initialized head.
    other = ns["PackNet"](10, cfg("gmm"))
    unused = {i: m.eq(0) for i, m in source.previous_masks.items()}
    source.start_task(1)
    for (i, w), (j, v) in zip(layers(source), layers(other), strict=True):
        assert i == j
        w[unused[i]] = v[unused[i]]
    source.prune()
    x = torch.eye(64)
    out = {"seed": seed, "weight_count": sum(w.numel() for _, w in layers(source))}
    for tid in (0, 1):
        online, solo, _, diff = compare(ns, source, tid)
        means = [a.policy.net(x).mean for a in (online, solo)]
        aligned = counterfactual(ns, source, tid, True, True)(x).mean
        assert torch.equal(aligned, means[0])
        delta = (means[0] - means[1]).abs()
        assert delta.shape == (64, 7) and torch.isfinite(delta).all()
        out[f"task{tid}"] = {
            "different_weights": diff,
            "input_vectors_with_any_delta_over_1e-6": int((delta.amax(dim=1) > 1e-6).sum()),
            "mean_abs_difference": round(delta.double().mean().item(), 8),
            "max_abs_difference": round(delta.max().item(), 8),
            "both_changes_match_online": True,
        }
    assert out["task1"]["different_weights"] == 0
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--root", type=Path, help="local LIBERO repo at the pinned commit; default fetch HTTPS"
    )
    root = ap.parse_args().root
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    src = read_sources(root)
    ns = components(src)
    torch.manual_seed(0)
    with torch.no_grad():
        tiny = {kind: small(ns, kind) for kind in ("linear", "conv")}
        assert tiny["linear"] == tiny["conv"]
        heads = [head_case(ns, seed) for seed in (100, 200, 300)]
    print(json.dumps({"libero": REV, "tiny": tiny, "gmm_head": heads}, indent=2, sort_keys=True))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Please keep assertions enabled")
    main()
