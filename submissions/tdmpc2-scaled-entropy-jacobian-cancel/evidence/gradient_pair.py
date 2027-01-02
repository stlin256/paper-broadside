"""Cross-check the 500 paired gradients by entering update_pi twice at each state."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gradients as g


class ShadowEnd(Exception):
    pass


def segment(trainer, args, train, proposal, reference):
    import torch
    agent = trainer.agent
    cfg = trainer.cfg
    check = g.r.require
    params = tuple(agent.model._pi.parameters())
    update = agent.update_pi
    record = g.r.table(args.out, "direct", "update draws norm0 norm1 change ratio cosine clip0 clip1")
    count = 0

    def pair(*a, **kw):
        nonlocal count
        if count == 500:
            raise g.Done()
        check(trainer._step == 2500 and all(p.grad is None for p in params), "initial state")
        model = agent.model
        pi, q = model.pi, model.Q
        clip = torch.nn.utils.clip_grad_norm_
        before = agent.scale.value.detach().clone()
        seen = [{}, {}]
        version = 1

        def policy(*x, **y):
            act, info = proposal(model, *x, **y) if version else pi(*x, **y)
            seen[version].update(action=act.detach(), entropy=info["entropy"].detach())
            return act, info

        def critic(*x, **y):
            val = q(*x, **y)
            seen[version]["q"] = val.detach().clone()
            return val

        def intercept(parameters, *x, **y):
            items = tuple(parameters)
            check(tuple(map(id, items)) == tuple(map(id, params)), "parameter order")
            seen[version].update(scale=agent.scale.value.detach().clone(),
                                 rng=torch.cuda.get_rng_state(0), cpu=torch.get_rng_state(),
                                 grad=torch.cat([p.grad.detach().reshape(-1) for p in items]))
            if version:
                # End this branch before any clipping or optimizer step.
                raise ShadowEnd()
            return clip(items, *x, **y)

        model.pi, model.Q = policy, critic
        torch.nn.utils.clip_grad_norm_ = intercept
        try:
            with torch.random.fork_rng(devices=[0]):
                try:
                    update(*a, **kw)
                except ShadowEnd:
                    agent.pi_optim.zero_grad(set_to_none=True)
                    agent.scale.value.copy_(before)
                else:
                    raise ValueError("missing clipping call")
            check(all(p.grad is None for p in params), "cleared")
            version = 0
            result = update(*a, **kw)
        finally:
            torch.nn.utils.clip_grad_norm_ = clip
            del model.pi, model.Q
        for k in ("action", "entropy", "q", "scale", "rng", "cpu"):
            check(torch.equal(seen[0][k], seen[1][k]), k)
        x, y = (state["grad"].cpu().double() for state in seen)
        n0, n1 = float(x.norm()), float(y.norm())
        check(max(n0, n1) > 0 and min(n0, n1) > 0, "gradient")
        change = float((x-y).norm())
        count += 1
        record([count, seen[0]["entropy"].numel(), n0, n1, change, change/n0,
                float(x @ y)/(n0*n1), int(n0 > cfg.grad_clip_norm), int(n1 > cfg.grad_clip_norm)])
        return result

    agent.update_pi = pair
    try:
        reference(trainer, args, train)
    except g.Done:
        check(count == 500, "gradient pairs")
        (args.out / "finished").write_text("500 direct comparisons\n")
        print("direct comparisons", cfg.task, count)


if __name__ == "__main__":
    g.first_segment = segment
    g.main()
