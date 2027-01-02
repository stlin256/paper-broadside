"""
Minimal reproducible verification of ShadowKV's RULER QA metric (`string_match_part`)
against NVIDIA RULER's official `string_match_part`.

Pinned sources:
- ByteDance-Seed/ShadowKV @ e51904cdeab7d4d34013370f09f2cf5fcd655e15 (data/metrics.py, squad.json, hotpotqa.json)
- NVIDIA/RULER @ 4f6507ee054935417007791211b1f33e2fa2ab68 (scripts/eval/synthetic/constants.py)

Usage:
    python verify_shadowkv_qa_metric.py --data-dir /path/to/downloaded/files
"""
import argparse
import importlib.util
import json
from pathlib import Path


def load_module(name: str, file_path: Path):
    spec = importlib.util.spec_from_file_location(name, str(file_path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_squad_answers(path: Path):
    """Exact read_squad order from data/ruler/synthetic/qa.py:L68-L89."""
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    qas = []
    for d in data["data"]:
        for p in d["paragraphs"]:
            for q in p["qas"]:
                if not q["is_impossible"]:
                    qas.append({
                        "question": q["question"],
                        "outputs": [a["text"] for a in q["answers"]],
                    })
    return qas


def load_hotpotqa_answers(path: Path):
    """Exact read_hotpotqa order from data/ruler/synthetic/qa.py:L92-L108."""
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    return [{"question": d["question"], "outputs": [d["answer"]]} for d in data]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, default=Path("."))
    args = parser.parse_args()

    shadowkv = load_module("shadowkv_metrics", args.data_dir / "metrics.py")
    nvidia_ruler = load_module("nvidia_ruler", args.data_dir / "ruler_constants.py")

    squad_all = load_squad_answers(args.data_dir / "squad.json")
    hotpot_all = load_hotpotqa_answers(args.data_dir / "hotpotqa.json")

    def score_shadowkv(pred: str, gt_list: list[str]) -> float:
        # Matches test/evaluator.py:L79-L82
        gt = gt_list[0] if isinstance(gt_list, list) and len(gt_list) == 1 else gt_list
        return shadowkv.string_match_part(pred, gt)

    def score_ruler(pred: str, gt_list: list[str]) -> float:
        # Matches NVIDIA/RULER scripts/eval/synthetic/constants.py:L23-L25
        return nvidia_ruler.string_match_part([pred], [gt_list]) / 100.0

    print("=== Normal Controls & Minimal Counterexamples (qa_1[0]) ===")
    q0 = squad_all[0]
    for pred in ["France", "The answer is France.", "New England Patriots", "", "</s>", "<|eot_id|>", "\n ", "e"]:
        print(
            f"  pred={pred!r:<24} | ShadowKV={score_shadowkv(pred, q0['outputs']):.2f} "
            f"| NVIDIA_RULER={score_ruler(pred, q0['outputs']):.2f}"
        )

    probe_preds = ["", "</s>", "<|eot_id|>", "\n", " ", "</", "e", "a", "the", "in", "1"]
    for label, subset in [
        ("qa_1 (SQuAD) first 96", squad_all[:96]),
        ("qa_2 (HotpotQA) first 96", hotpot_all[:96]),
        ("qa_1 (SQuAD) full pool", squad_all),
        ("qa_2 (HotpotQA) full pool", hotpot_all),
    ]:
        print(f"\n=== {label} (N={len(subset)}) ===")
        for pred in probe_preds:
            sk = sum(score_shadowkv(pred, x["outputs"]) for x in subset)
            nv = sum(score_ruler(pred, x["outputs"]) for x in subset)
            print(
                f"  pred={pred!r:<14} | ShadowKV={sk:4.0f}/{len(subset)} ({sk/len(subset)*100:6.2f}%) "
                f"| NVIDIA_RULER={nv:4.0f}/{len(subset)} ({nv/len(subset)*100:6.2f}%)"
            )


if __name__ == "__main__":
    main()
