"""Run one fresh upstream process. See RUN.md for pinned sources and dependencies."""
import argparse
import csv
from hashlib import sha256
import importlib.util
import inspect
import os
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import warnings

HERE = Path(__file__).resolve().parent
TASKS = ("cheetah-run", "walker-run", "reacher-easy")
MAIN = "fabf5bf9bc9a85b9851d12a2881925ef7582f60ad16fd4b9c09a838d8ac90313"
HEAD = "51a74430fdbea33945d8a81103a4be574cb27c4415cc42dc14530a021ddc9871"
VM = Path("tdmpc2/common/world_model.py")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load_source(root, proposed=None):
    """Do not edit either checkout. Change exactly one method in the variant."""
    for line in (HERE / "td-source.sha256").read_text().splitlines():
        digest, rel = line.split("  ", 1)
        require(sha256((root / rel).read_bytes()).hexdigest() == digest, rel)
    require(sha256((root / VM).read_bytes()).hexdigest() == MAIN, "main revision")
    sys.path.insert(0, str(root / "tdmpc2"))
    from common.world_model import WorldModel
    require(Path(inspect.getfile(WorldModel)).resolve() == root / VM, "module path")
    if proposed:
        require(sha256(proposed.read_bytes()).hexdigest() == HEAD, "PR 95 revision")
        spec = importlib.util.spec_from_file_location("proposal95", proposed)
        proposal = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(proposal)
        WorldModel.pi = proposal.WorldModel.pi
    return WorldModel


def table(folder, name, header):
    f = (folder / (name + ".csv")).open("x", newline="", encoding="utf-8", buffering=1)
    writer = csv.writer(f, lineterminator="\n")
    writer.writerow(header.split())
    return writer.writerow


def weights(model):
    dig = sha256()
    for name, p in sorted(model.named_parameters()):
        if p.is_meta:
            continue
        dig.update(name.encode() + b"\0")
        dig.update(p.detach().contiguous().cpu().numpy().tobytes())
    return dig.hexdigest()


def record(trainer, args, train):
    """Seed the Gym space once and collect readouts without new random draws."""
    import numpy as np
    import torch
    cfg = trainer.cfg
    require((cfg.seed_steps, cfg.episode_length, cfg.horizon, cfg.batch_size,
             cfg.iterations, cfg.num_samples, cfg.num_elites, cfg.num_pi_trajs,
             cfg.mpc, cfg.model_size, cfg.num_q, cfg.entropy_coef,
             cfg.grad_clip_norm, cfg.rho, cfg.action_dim) ==
            (2500, 500, 3, 64, 2, 64, 8, 4, True, 1, 2, 0.0001, 20, 0.5,
             (6, 6, 2)[TASKS.index(cfg.task)]), "effective config")
    trainer.env.action_space.seed(cfg.seed)
    episodes = table(args.out, "episodes", "step updates ep length reward")
    points = table(args.out, "points", "step updates mean")
    stats = table(args.out, "actor", "end updates draws min_abs_L min_abs_den zeros le_1em6 "
                  "le_1em4 le_1em2 min_S max_S avg_S avg_H max_grad clip_count bad")
    hashes = (args.out / "stream.sha256").open("x", buffering=1)
    state = SimpleNamespace(active=False, updates=0, warm=0, length=0,
                            rewards=[], H=[], S=[], grad=[])
    sample = sha256()
    initial = sha256()
    step = trainer.env.step
    reset = trainer.env.reset
    evaluate = trainer.eval
    update = trainer.agent.update_pi

    def reset_obs(*a, **kw):
        obs = reset(*a, **kw)
        if state.active:
            initial.update(obs.numpy().tobytes())
        return obs

    def observe(action):
        result = step(action)
        obs, reward, done, _ = result
        if state.active:
            state.length += 1
            state.total = np.float32(state.total + np.float32(reward.item()))
            if done:
                state.rewards.append(state.total)
                episodes([trainer._step, state.updates, len(state.rewards), state.length, float(state.total)])
                state.total, state.length = np.float32(0), 0
        elif trainer._step <= cfg.seed_steps:
            state.warm += 1
            for value in (action, obs, reward):
                sample.update(value.numpy().tobytes())
        return result

    def observed_eval():
        state.active, state.total, state.rewards = True, np.float32(0), []
        s = trainer._step
        print(weights(trainer.agent.model), " model-" + str(s), file=hashes)
        result = evaluate()
        state.active = False
        require(len(state.rewards) == args.episodes and state.length == 0, "episode count")
        mean = float(result["episode_reward"])
        require(np.isfinite(mean) and mean == float(np.mean(state.rewards)), "upstream mean")
        points([s, state.updates, mean])
        return result

    def observed_pi(*a, **kw):
        info = update(*a, **kw)
        state.updates += 1
        for key, rows in [("pi_entropy", state.H), ("pi_scaled_entropy", state.S),
                          ("pi_grad_norm", state.grad)]:
            rows.append(info[key].detach())
        if len(state.H) == 500:
            H, S, grad = (torch.stack(rows) for rows in (state.H, state.S, state.grad))
            require(H.numel() == S.numel() == 500 * 4 * 64, "actor sample count")
            den = (1e-8 - H).abs()
            bad = sum((~torch.isfinite(x)).sum() for x in (H, S, grad))
            values = [H.abs().min(), den.min(), (H == 0).sum(),
                      *((den <= t).sum() for t in (1e-6, 1e-4, 1e-2)),
                      S.min(), S.max(), S.double().mean(), H.double().mean(),
                      grad.max(), (grad > 20).sum(), bad]
            stats([state.updates, len(grad), H.numel()] +
                  torch.stack([x.double() for x in values]).cpu().tolist())
            state.H.clear()
            state.S.clear()
            state.grad.clear()
        return info

    trainer.env.reset, trainer.env.step = reset_obs, observe
    trainer.eval, trainer.agent.update_pi = observed_eval, observed_pi
    train(trainer)
    require(state.updates == args.steps and not state.H and state.warm == 2501, "update count")
    print(sample.hexdigest(), " warm-2501", file=hashes)
    print(initial.hexdigest(), " eval-resets", file=hashes)
    print(weights(trainer.agent.model), " final-after-extra-step", file=hashes)
    hashes.close()
    with (cfg.work_dir / "eval.csv").open() as f, (args.out / "points.csv").open() as p:
        upstream = [(int(float(x["step"])), float(x["episode_reward"])) for x in csv.DictReader(f)]
        recorded = [(int(x["step"]), float(x["mean"])) for x in csv.DictReader(p)]
        require(upstream == recorded, "logger cross-check")
    (args.out / "complete").write_text("logger and returns agree\n")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path, help="fresh TD-MPC2 repository")
    cli.add_argument("out", type=Path, help="new private scratch directory")
    cli.add_argument("--proposal", type=Path, help="world_model.py from the PR head")
    cli.add_argument("--task", choices=TASKS, required=True)
    cli.add_argument("--seed", type=int, required=True)
    cli.add_argument("--steps", type=int, default=50000)
    cli.add_argument("--period", type=int, default=10000)
    cli.add_argument("--episodes", type=int, default=5)
    args = cli.parse_args()
    require(args.steps % args.period == args.period % 500 == 0 and args.steps > 2500,
            "use whole intervals")
    args.out = args.out.resolve()
    args.root = args.root.resolve()
    if args.proposal:
        args.proposal = args.proposal.resolve()
    args.out.mkdir(parents=True, exist_ok=False)
    os.chdir(args.out)
    os.environ.update(MUJOCO_GL="egl", LAZY_LEGACY_OP="0",
                      TORCHDYNAMO_INLINE_INBUILT_NN_MODULES="1", TORCH_LOGS="+recompiles")
    warnings.filterwarnings("ignore")
    load_source(args.root, args.proposal)
    from trainer.online_trainer import OnlineTrainer
    original = OnlineTrainer.train
    OnlineTrainer.train = lambda obj: record(obj, args, original)
    path = args.root / "tdmpc2/train.py"
    sys.argv = [str(path), "task=" + args.task, f"seed={args.seed}", "model_size=1",
                "batch_size=64", "num_samples=64", "num_elites=8", "num_pi_trajs=4",
                "iterations=2", "enable_wandb=false", "save_video=false", "save_agent=false",
                "compile=false", f"steps={args.steps}", f"eval_freq={args.period}",
                f"eval_episodes={args.episodes}", "exp_name=paired"]
    runpy.run_path(str(path), run_name="__main__")


if __name__ == "__main__":
    main()
