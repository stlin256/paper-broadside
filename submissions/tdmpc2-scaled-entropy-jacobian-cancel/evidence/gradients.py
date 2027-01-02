"""Optional paired diagnostic. Re-enter the main training path for the first 500 updates."""
import argparse
import importlib.util
import sys
from hashlib import sha256
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_td as r


class Done(Exception):
    pass


def first_segment(trainer, args, train, proposal, reference):
    import torch
    agent = trainer.agent
    cfg = trainer.cfg
    require = r.require
    model = agent.model
    params = tuple(model._pi.parameters())
    original_step = agent.update_pi
    records = r.table(args.out, "gradients", "update draws raw norm0 norm1 "
                      "entropy0 entropy1 change ratio cosine clip")
    calls = 0

    def flat(xs):
        return torch.cat([x.detach().reshape(-1) for x in xs])

    def observed_step(*a, **kw):
        nonlocal calls
        if calls == 500:
            raise Done()
        require(trainer._step == 2500, "pretraining")
        data = {}
        original_pi = model.pi
        clip = torch.nn.utils.clip_grad_norm_

        def entropy_grad(s):
            rho = torch.pow(cfg.rho, torch.arange(len(s), device=agent.device))
            loss = (-(cfg.entropy_coef * s).mean(dim=(1, 2)) * rho).mean()
            return flat(torch.autograd.grad(loss, params, retain_graph=True))

        def twice(*p, **q):
            require(not data, "one policy call")
            with torch.random.fork_rng(devices=[0]):
                other_a, other = proposal(model, *p, **q)
                after = torch.cuda.get_rng_state(0)
            act, info = original_pi(*p, **q)
            require(torch.equal(torch.cuda.get_rng_state(0), after), "same random draw")
            require(torch.equal(act, other_a), "paired actions")
            for key in ("entropy", "mean", "log_std"):
                require(torch.equal(info[key], other[key]), key)
            data["old"] = entropy_grad(info["scaled_entropy"])
            data["new"] = entropy_grad(other["scaled_entropy"])
            data["n"] = info["entropy"].numel()
            return act, info

        def intercept(parameters, *rest, **kwargs):
            seen = tuple(parameters)
            require(tuple(map(id, seen)) == tuple(map(id, params)), "policy parameters")
            data["full"] = flat(p.grad for p in seen)
            return clip(seen, *rest, **kwargs)

        model.pi = twice
        torch.nn.utils.clip_grad_norm_ = intercept
        try:
            output = original_step(*a, **kw)
        finally:
            torch.nn.utils.clip_grad_norm_ = clip
            del model.pi
        calls += 1
        # The two entropy gradients have the coefficient, temporal weights and reductions
        # of update_pi. The Q gradient is common because pi only changes the loss field.
        a0, a1, whole = (data[k].cpu().double() for k in ("old", "new", "full"))
        delta = a1-a0
        other = whole+delta
        n0, n1, e0, e1, diff = (float(x.norm()) for x in (whole, other, a0, a1, delta))
        raw = float(output["pi_grad_norm"])
        cosine = float(whole @ other)/(n0*n1)
        require(abs(n0-raw) < 5e-6 * max(n0, 1e-8), "pre-clip norm")
        records([calls, data["n"], raw, n0, n1, e0, e1, diff, diff/n0, cosine, int(raw > 20)])
        return output

    agent.update_pi = observed_step
    try:
        reference(trainer, args, train)
    except Done:
        require(calls == 500, "segment length")
        (args.out / "finished").write_text("500 matched gradients\n")
        print("paired gradients", cfg.task, calls)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("proposal", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--task", choices=r.TASKS, required=True)
    args = p.parse_args()
    path = args.proposal.resolve()
    r.require(sha256(path.read_bytes()).hexdigest() == r.HEAD, "revision")
    original = r.record

    def measure(trainer, config, train):
        spec = importlib.util.spec_from_file_location("proposal95", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        first_segment(trainer, config, train, mod.WorldModel.pi, original)

    r.record = measure
    sys.argv = ["run_td.py", str(args.source), str(args.out), "--task", args.task, "--seed", "1"]
    r.main()


if __name__ == "__main__":
    main()
