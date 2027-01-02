"""Control runs without measurement hooks. Separate, short, seed 99 trials."""
from pathlib import Path
import argparse
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_td


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--action-seed", action="store_true")
    arg = cli.parse_args()

    def execute(trainer, args, original_train):
        if arg.action_seed:
            trainer.env.action_space.seed(99)
        return original_train(trainer)

    run_td.record = execute
    sys.argv = ["run_td.py", str(arg.source), str(arg.output), "--seed", "99",
                "--task", "cheetah-run", "--steps", "3500", "--period", "3500",
                "--episodes", "1"]
    run_td.main()


if __name__ == "__main__":
    main()
