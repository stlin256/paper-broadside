"""
Reproducible verification of Google DeepMind BBEH `bbeh/evaluate.py`
(commit 80d12ca916b7158f22293fcf3144f4d3d854d4be):
asymmetric double trailing-period stripping causes 11/200 `bbeh_linguini`
questions to fail even when copying the exact ground-truth target verbatim.

Usage:
    python verify_bbeh_trailing_period.py --bbeh-repo /path/to/google-deepmind/bbeh
"""
import argparse
import importlib.util
import json
from pathlib import Path


def load_bbeh_eval(repo: Path):
    spec = importlib.util.spec_from_file_location("bbeh_eval", str(repo / "bbeh" / "evaluate.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bbeh-repo", type=Path, required=True)
    args = parser.parse_args()

    ev = load_bbeh_eval(args.bbeh_repo)

    # Normal controls from bbeh_linguini
    ling_path = args.bbeh_repo / "bbeh" / "benchmark_tasks" / "bbeh_linguini" / "task.json"
    ling_examples = json.loads(ling_path.read_text(encoding="utf-8"))["examples"]
    print("=== Normal Controls (bbeh_linguini without trailing period) ===")
    for idx in [0, 1, 3, 4]:
        tgt = ling_examples[idx]["target"]
        print(
            f"  [{idx}] target={tgt!r} | exact={ev.evaluate_correctness('The answer is: ' + tgt, tgt)} "
            f"| with_dot={ev.evaluate_correctness('The answer is: ' + tgt + '.', tgt)}"
        )

    # Full BBEH (23 tasks, 4,520 examples)
    total = 0
    fails = []
    for tf in sorted((args.bbeh_repo / "bbeh" / "benchmark_tasks").glob("*/task.json")):
        examples = json.loads(tf.read_text(encoding="utf-8"))["examples"]
        for idx, ex in enumerate(examples):
            total += 1
            tgt = ex["target"]
            if not ev.evaluate_correctness("The answer is: " + tgt, tgt):
                fails.append((tf.parent.name, idx, tgt))

    print(f"\n=== Full BBEH ({total} examples) ===")
    print(f"Failing verbatim ground-truth targets: {len(fails)}")
    for task, idx, tgt in fails:
        ok0 = ev.evaluate_correctness("The answer is: " + tgt[:-1], tgt)
        ok1 = ev.evaluate_correctness("The answer is: " + tgt, tgt)
        ok2 = ev.evaluate_correctness("The answer is: " + tgt + ".", tgt)
        ok3 = ev.evaluate_correctness("The answer is: " + tgt + "..", tgt)
        print(
            f"  {task}[{idx:3d}] target={tgt!r} | 0dot={ok0} | 1dot(exact)={ok1} "
            f"| 2dot={ok2} | 3dot={ok3}"
        )

    # BBEH Mini (460 examples)
    mini_path = args.bbeh_repo / "bbeh" / "mini" / "data.json"
    mini_examples = json.loads(mini_path.read_text(encoding="utf-8"))["examples"]
    mini_fails = [
        (idx, ex["target"])
        for idx, ex in enumerate(mini_examples)
        if not ev.evaluate_correctness("The answer is: " + ex["target"], ex["target"])
    ]
    print(f"\n=== BBEH Mini ({len(mini_examples)} examples) ===")
    print(f"Failing verbatim ground-truth targets: {len(mini_fails)}")


if __name__ == "__main__":
    main()
