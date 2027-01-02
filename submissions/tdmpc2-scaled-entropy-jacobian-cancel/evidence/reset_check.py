"""Try to reconstruct the initial observations, without actions, in a new process."""
import argparse
import csv
from hashlib import sha256
from pathlib import Path
from struct import pack
import sys
import warnings

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from run_td import TASKS, load_source, require


def replay(task, seed, emit):
    from common.seed import set_seed
    from envs import make_env
    from omegaconf import OmegaConf
    set_seed(seed)
    cfg = OmegaConf.create(dict(task=TASKS[task-1], obs="state", seed=seed, multitask=False))
    env = make_env(cfg)
    require(cfg.episode_length == 500, "time limit")
    env.action_space.seed(seed)
    ordinary, shifted = sha256(), sha256()
    width = (17, 24, 6)[task-1]
    # 5 evaluation resets followed by 20 training resets, except after the last evaluation.
    for ordinal in range(130):
        obs = env.reset().numpy()
        require(obs.shape == (width,) and obs.dtype.str == "<f4", "observation layout")
        checkpoint, offset = divmod(ordinal, 25)
        if 5 <= offset < 24:
            continue
        if offset == 24:
            # Immediately before the next evaluation. A training reset, not an evaluation.
            checkpoint += 1
            ep = 0
        else:
            ep = offset + 1
        if ep:
            ordinary.update(obs.tobytes())
        # If exactly one training reset before the second evaluation were omitted.
        if checkpoint == 0 or ep < 5:
            shifted.update(obs.tobytes())
        vals = [format(float(t), ".8e") for t in obs]
        require(pack(f"<{width}f", *map(float, vals)) == obs.tobytes(), "round trip")
        emit([task, seed, checkpoint*10000, ep, ordinal, width, *vals, *([0]*(24-width))])
    return ordinary.hexdigest(), shifted.hexdigest()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("out", type=Path)
    cli.add_argument("--check", type=Path, help="states.sha256 from training")
    args = cli.parse_args()
    warnings.filterwarnings("ignore")
    load_source(args.root.resolve())
    book = {}
    if args.check:
        for line in args.check.read_text().splitlines():
            digest, key = line.split()
            book[key] = digest
    with args.out.open("x", newline="", encoding="utf-8") as out:
        emit = csv.writer(out, lineterminator="\n").writerow
        emit(["task", "seed", "step", "ep", "ordinal", "dim", *[f"x{i}" for i in range(24)]])
        for task in (1, 2, 3):
            for seed in range(1, 6):
                a, b = replay(task, seed, emit)
                require(a != b, "one-reset offset")
                if args.check:
                    for v in range(3 if (task, seed) == (1, 1) else 2):
                        name = f"{task}-{seed}-{v}/eval-resets"
                        require(book[name] == a and book[name] != b, name)
                print(task, seed, a, b)


if __name__ == "__main__":
    main()
