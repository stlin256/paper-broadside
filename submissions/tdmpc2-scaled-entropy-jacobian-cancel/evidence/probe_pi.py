"""Probe actual pi methods with prescribed network outputs and fixed Gaussian noise."""
import argparse
import csv
from hashlib import sha256
import importlib.util
import math
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_td import load_source, require

C = 0.9189385175704956
HISTORY = {
    "math": "1da8ff5667957aa39381247c202e33cb9125a1ae08a265fd102343f10184d666",
    "world_model": "2bb93358e48e775e1d6793036c0b33282aa15942bbdb120155fb44ffd53688ed",
}


MARCH = {
    "math": "c421d47c848e41cea4bae62df6cc0d92b4c3b1f6c769cd3a9a4041e1529e7f3e",
    "world_model": "a04bef98c4ae2f55ad2fc6dd8ba0f1204c754a6896f40d71266d77312ca9b0f7",
}


def earlier(path, name, hashes=HISTORY):
    f = path / "tdmpc2/common" / (name + ".py")
    require(sha256(f.read_bytes()).hexdigest() == hashes[name], "history")
    spec = importlib.util.spec_from_file_location("old_" + name, f)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def cases():
    # Entries (d, pre-tanh mean, log std, noise). All coordinates identical.
    yield 6, 0., 0., 0.
    yield 6, 2., 0., 0.
    for target in (0., -5e-9, -2e-8, -9.9e-9, -1.01e-8, 1e-3):
        mean = math.atanh(math.sqrt(1 + 1e-6 - math.exp(-C - target / 6)))
        yield 6, mean, 0., 0.
    yield 6, 0.5, -0.2, 0.75
    yield 1, -1., -1., 0.5
    yield 2, 1., 0.25, -1.
    yield 38, 1.5, 0.5, 0.


def case(method, kind, device, bits, d, mean, ls, noise):
    import torch
    kw = dict(dtype=getattr(torch, "float" + str(bits)), device=device)
    mu = torch.full((1, d), mean, requires_grad=True, **kw)
    raw = torch.full((1, d), math.atanh((ls + 4.) / 6.), requires_grad=True, **kw)
    obj = SimpleNamespace(cfg=SimpleNamespace(multitask=False),
                          _pi=lambda _: torch.cat([mu, raw], -1), log_std_min=torch.tensor(-10., **kw),
                          log_std_dif=torch.tensor(12., **kw))
    eps = torch.full_like(mu, noise)
    with patch.object(torch, "randn_like", return_value=eps):
        result = method(obj, None, None)
    if kind >= 2:
        _, action, legacy, std = result
        s = -legacy
    else:
        action, info = result
        std, s = info["log_std"], info["scaled_entropy"]
    from common import math as math_up
    g = math_up.gaussian_logprob(eps, std)
    _, _, lp = math_up.squash(mu, mu + eps * std.exp(), g)
    if kind < 2:
        require(torch.equal(-info["entropy"], lp), "log density")
    dm, dl = torch.autograd.grad(s.sum(), (mu, std))
    return [d, mu[0, 0].item(), std[0, 0].item(), noise, action[0, 0].item(),
            g.item(), lp.item(), s.item(), dm[0, 0].item(), dl[0, 0].item()]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "proposal", "earlier", "march", "out"):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    root = args.source.resolve()
    original = load_source(root).pi
    proposal = load_source(root, args.proposal.resolve()).pi
    hist = earlier(args.earlier, "world_model")
    hist.math = earlier(args.earlier, "math")
    march = earlier(args.march, "world_model", MARCH)
    march.math = earlier(args.march, "math", MARCH)
    methods = [original, proposal, hist.WorldModel.pi, march.WorldModel.pi]
    import torch
    with args.out.open("x", newline="") as out:
        wr = csv.writer(out, lineterminator="\n")
        wr.writerow("case device bits version d mu logstd noise action G L S d_mu d_logstd".split())
        for dev, device in enumerate(["cpu", "cuda"] if torch.cuda.is_available() else ["cpu"]):
            for bits in (64, 32):
                for i, values in enumerate(cases(), 1):
                    for kind, method in enumerate(methods):
                        result = case(method, kind, device, bits, *values)
                        wr.writerow([i, dev, bits, kind, *result])
    print("Done. Version 0 is the main branch, 1 applies proposal 95, 2 and 3 use pre-refactor and March 2024 pi and math.")


if __name__ == "__main__":
    main()
