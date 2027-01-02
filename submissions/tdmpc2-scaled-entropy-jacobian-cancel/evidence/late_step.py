"""Post hoc, single-update comparisons on a fixed segment of one baseline replay."""
import argparse
from copy import deepcopy
from hashlib import sha256
import importlib.util
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_td as r


class Captured(Exception):
    pass


def trace(trainer, config, train, proposal, original, first=39501, last=40000):
    import torch
    from common import math
    check = r.require
    agent = trainer.agent
    model = agent.model
    params = tuple(model._pi.parameters())
    optimizer = agent.pi_optim
    check(len(optimizer.param_groups) == 1 and tuple(map(id, params)) ==
          tuple(map(id, optimizer.param_groups[0]["params"])), "Adam parameters")
    update = agent.update_pi
    episode = r.table(config.out, "nearest",
                      "update pos draws ties dim G L den S below raw grad move")
    values = r.table(config.out, "alternatives",
                     "update mode grad dgrad cos_grad move dmove cos_move")
    count = 0

    def flat(it):
        return torch.cat([x.detach().reshape(-1) for x in it])

    def decimal(*vals):
        return [format(float(x), ".16e") for x in vals]

    def paired(*args, **kwargs):
        nonlocal count
        count += 1
        if not first <= count <= last:
            return update(*args, **kwargs)
        check(all(p.grad is None for p in params), "dirty gradient")
        start = flat(params)
        scale = agent.scale.value.detach().clone()
        pi, q = model.pi, model.Q
        gaussian, clip = math.gaussian_logprob, torch.nn.utils.clip_grad_norm_
        saved = [{}, {}, {}, {}]

        def capture(*a, **kw):
            out = gaussian(*a, **kw)
            check("G" not in saved[mode], "additional density call")
            saved[mode]["G"] = out
            return out

        def policy(*a, **kw):
            d = saved[mode]
            if mode == 1:
                act, info = proposal(model, *a, **kw)
            else:
                act, info = pi(*a, **kw)
            d.update(act=act.detach(), L=-info["entropy"].detach(),
                     S=info["scaled_entropy"].detach(), dim=act.size(-1))
            if mode in (2, 3):
                reduced = -d["dim"] * d["G"]
                check(reduced.shape == d["S"].shape, "shape")
                if mode == 2:
                    info["scaled_entropy"] = reduced
                else:
                    index = (d["L"] + 1e-8).abs().argmin()
                    use = torch.arange(d["L"].numel(), device=act.device) == index
                    info["scaled_entropy"] = torch.where(
                        use.reshape_as(reduced), reduced, info["scaled_entropy"])
            return act, info

        def critic(*a, **kw):
            out = q(*a, **kw)
            saved[mode]["q"] = out.detach().clone()
            return out

        def intercept(parameters, *a, **kw):
            items = tuple(parameters)
            check(tuple(map(id, items)) == tuple(map(id, params)), "parameter order")
            d = saved[mode]
            d.update(grad=flat(p.grad for p in items), scale=agent.scale.value.detach().clone(),
                     rng=torch.cuda.get_rng_state(0), cpu=torch.get_rng_state())
            # Clip and take one real Adam step on a disjoint copy, including all moments.
            copy = deepcopy(optimizer)
            group = copy.param_groups[0]["params"]
            for x, y in zip(items, group):
                check(x.data_ptr() != y.data_ptr(), "copied parameter")
                for key in ("step", "exp_avg", "exp_avg_sq"):
                    check(optimizer.state[x][key].data_ptr() != copy.state[y][key].data_ptr(),
                          "copied state")
                y.grad = x.grad.detach().clone()
            clip(group, *a, **kw)
            copy.step()
            d["next"] = flat(group)
            if mode:
                raise Captured()
            return clip(items, *a, **kw)

        model.pi, model.Q = policy, critic
        math.gaussian_logprob = capture
        torch.nn.utils.clip_grad_norm_ = intercept
        try:
            for mode in (1, 2, 3):
                with torch.random.fork_rng(devices=[0]):
                    try:
                        update(*args, **kwargs)
                    except Captured:
                        optimizer.zero_grad(set_to_none=True)
                        agent.scale.value.copy_(scale)
                    else:
                        raise ValueError("no gradient interception")
                check(torch.equal(flat(params), start), "shadow altered policy")
            mode = 0
            result = update(*args, **kwargs)
        finally:
            torch.nn.utils.clip_grad_norm_ = clip
            math.gaussian_logprob = gaussian
            del model.pi, model.Q
        ref = saved[0]
        check(torch.equal(flat(params), ref["next"]), "real vs copied step")
        for mode in (1, 2, 3):
            for key in ("act", "L", "q", "scale", "rng", "cpu"):
                check(torch.equal(ref[key], saved[mode][key]), key)
            if mode > 1:
                for key in ("G", "S"):
                    check(torch.equal(ref[key], saved[mode][key]), key)
        L = ref["L"].flatten()
        den = (L + 1e-8).abs()
        index = int(den.argmin())
        check(L.numel() == 256, "samples")
        for d in saved:
            d["grad"] = d["grad"].cpu().double()
            d["move"] = d["next"].cpu().double() - start.cpu().double()
        episode([count, index, L.numel(), int((den == den[index]).sum()), ref["dim"],
                 *decimal(ref["G"].detach().flatten()[index], L[index],
                          den[index], ref["S"].flatten()[index]),
                 int((den <= 1e-4).sum()), *decimal(result["pi_grad_norm"],
                                                    ref["grad"].norm(), ref["move"].norm())])
        for mode in (1, 2, 3):
            row = [count, mode]
            for key in ("grad", "move"):
                x, y = ref[key], saved[mode][key]
                check(x.norm() > 0 and y.norm() > 0, "zero norm")
                row += decimal(y.norm(), (x-y).norm(), (x @ y)/(x.norm()*y.norm()))
            values(row)
        return result

    agent.update_pi = paired
    original(trainer, config, train)
    check(count == config.steps and count >= last, "updates")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("source", "proposal", "out"):
        p.add_argument(key, type=Path)
    args = p.parse_args()
    path = args.proposal.resolve()
    r.require(sha256(path.read_bytes()).hexdigest() == r.HEAD, "revision")
    original = r.record

    def measure(trainer, config, train):
        spec = importlib.util.spec_from_file_location("proposal95", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        trace(trainer, config, train, mod.WorldModel.pi, original)

    r.record = measure
    sys.argv = ["run_td.py", str(args.source), str(args.out),
                "--task", "reacher-easy", "--seed", "3"]
    r.main()


if __name__ == "__main__":
    main()
