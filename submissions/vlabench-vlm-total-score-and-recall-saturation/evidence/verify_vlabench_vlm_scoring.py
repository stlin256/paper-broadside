#!/usr/bin/env python3
"""
Standalone verification script for VLABench VLM evaluation scoring.

Verifies:
1. Official VLABench/evaluation/utils.py:get_final_score (commit cf588fe60c0c7282174fe979f5913170cfe69017)
   omits skill_with_entity_match_score (weight 0.1) and exact_match_score (weight 0.1)
   from total_score, capping total_score at 80.0 and leaving it invariant to skill-parameter
   binding and DAG dependency order.
2. Because SR, PR, and SPR in both arXiv:2412.18194v1 §9.3 Eq. (2)-(4) and utils.py are pure
   multiset recall without precision or length penalties, a dataset-agnostic constant skill
   sequence built purely from the 9 skills in eval_vlm_en.txt and integer IDs 0..19 achieves
   79.99-80.00 / 80.00 under official get_final_score and 89.65-90.00 / 100.00 even after
   restoring the missing weights in Eq. (6), across all 4,500 episodes of
   VLABench/vlm_evaluation_v1.0 (commit b432f0c69ec0731935ff49a916d460936a000624).

Usage:
  # Minimal check (downloads pinned utils.py from GitHub):
  uv run --with networkx --with matplotlib python3 verify_vlabench_vlm_scoring.py

  # Full 4,500-episode check against local git clone of VLABench/vlm_evaluation_v1.0:
  #   GIT_LFS_SKIP_SMUDGE=1 git clone --depth 1 https://huggingface.co/datasets/VLABench/vlm_evaluation_v1.0 vlm_eval_v1
  uv run --with networkx --with matplotlib python3 verify_vlabench_vlm_scoring.py \
      --dataset-git-dir ./vlm_eval_v1
"""

import argparse
import hashlib
import importlib.util
import json
import subprocess
import tempfile
from collections import defaultdict
from pathlib import Path

CODE_COMMIT = "cf588fe60c0c7282174fe979f5913170cfe69017"
DATASET_COMMIT = "b432f0c69ec0731935ff49a916d460936a000624"

UTILS_URL = (
    f"https://raw.githubusercontent.com/OpenMOSS/VLABench/{CODE_COMMIT}"
    "/VLABench/evaluation/utils.py"
)
SEQ_INDEP_URL = (
    f"https://raw.githubusercontent.com/OpenMOSS/VLABench/{CODE_COMMIT}"
    "/VLABench/configs/evaluation/seq_independent_task.json"
)

EXPECTED_UTILS_SHA256 = (
    "b3dc7d2a9943f0aaed5d2e60db9c5d78c747350fdc4ae19d4dc1953b141544ed"
)
EXPECTED_SEQ_INDEP_SHA256 = (
    "19a46a0bb4087374e30a54cdb2ba90aae93b7342af11612a1d090f6e4e35827d"
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_or_fetch(local_path: str | None, url: str, expected_sha256: str) -> bytes:
    if local_path:
        data = Path(local_path).read_bytes()
    else:
        data = subprocess.check_output(["curl", "-fsSL", url])
    actual = sha256_bytes(data)
    if actual != expected_sha256:
        raise RuntimeError(
            f"SHA-256 mismatch: expected {expected_sha256}, got {actual}"
        )
    return data


def import_module_from_bytes(name: str, source: bytes):
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / f"{name}.py"
        p.write_bytes(source)
        spec = importlib.util.spec_from_file_location(name, str(p))
        mod = importlib.util.module_from_spec(spec)
        assert spec is not None and spec.loader is not None
        spec.loader.exec_module(mod)
        return mod


def eq6_total(res: dict) -> float:
    return (
        0.4 * res["skill_match_score"]
        + 0.4 * res["entity_match_score"]
        + 0.1 * res["skill_with_entity_match_score"]
        + 0.1 * res["exact_match_score"]
    )


def make_blind_constant_seq(
    max_id: int = 19, reps_param: int = 1, reps_noparam: int = 3
) -> list[dict]:
    """
    Construct a fixed, dataset-agnostic skill sequence strictly following the
    9-skill call format in VLABench/configs/prompt/eval_vlm_en.txt:
      - entity skills: pick, press -> {"target_entity_name": i}
      - container skills: place, insert, pour, push -> {"target_container_name": i}
      - no-param skills: open_door, pull, lift -> {}
    Reads no image and no instruction.
    """
    seq: list[dict] = []
    for _ in range(reps_param):
        for i in range(max_id + 1):
            for sk in ("pick", "press"):
                seq.append({"name": sk, "params": {"target_entity_name": i}})
            for sk in ("place", "insert", "pour", "push"):
                seq.append({"name": sk, "params": {"target_container_name": i}})
    for _ in range(reps_noparam):
        for sk in ("open_door", "pull", "lift"):
            seq.append({"name": sk, "params": {}})
    return seq


def reverse_names_keep_params(gt: list[dict]) -> list[dict]:
    if len(gt) <= 1:
        return list(gt)
    names = [step["name"] for step in gt][::-1]
    params = [step["params"] for step in gt]
    return [{"name": n, "params": p} for n, p in zip(names, params)]


def run_minimal_check(vu) -> None:
    print("=== Minimal Check (Single Ground-Truth Sequence: M&T/add_condiment/example0) ===")
    gt = [
        {"name": "pick", "params": {"target_entity_name": 4}},
        {"name": "pour", "params": {"target_container_name": 2}},
    ]
    cases = [
        ("Exact GT (pred == gt)", gt),
        ("Reversed Names + Original Params", reverse_names_keep_params(gt)),
        ("Blind Constant (IDs 0..19, rep=1, 129 steps)", make_blind_constant_seq(19, 1, 3)),
        ("Blind Constant (IDs 0..19, rep=5, 615 steps)", make_blind_constant_seq(19, 5, 5)),
    ]
    for label, pred in cases:
        res = vu.get_final_score(gt, pred, dependency="Sequential")
        print(
            f"  {label:46s} | SR={res['skill_match_score']:6.2f} "
            f"PR={res['entity_match_score']:6.2f} "
            f"SPR={res['skill_with_entity_match_score']:6.2f} "
            f"PM={res['exact_match_score']:6.2f} | "
            f"official_total={res['total_score']:6.2f} "
            f"eq6_total={eq6_total(res):6.2f}"
        )


def load_dataset_from_git(dataset_git_dir: str) -> tuple[str, list[tuple[str, str, str, list[dict]]]]:
    head = (
        subprocess.check_output(["git", "-C", dataset_git_dir, "rev-parse", "HEAD"])
        .decode("utf-8")
        .strip()
    )
    tree_out = subprocess.check_output(
        ["git", "-C", dataset_git_dir, "ls-tree", "-r", "--name-only", "HEAD"]
    ).decode("utf-8")
    op_files = sorted(
        p for p in tree_out.splitlines() if p.endswith("output/operation_sequence.json")
    )

    proc = subprocess.Popen(
        ["git", "-C", dataset_git_dir, "cat-file", "--batch"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    )
    query = "".join(f"HEAD:{f}\n" for f in op_files).encode("utf-8")
    raw, _ = proc.communicate(query)
    if proc.returncode != 0:
        raise RuntimeError("git cat-file --batch failed")

    records: list[tuple[str, str, str, list[dict]]] = []
    pos = 0
    for fpath in op_files:
        nl = raw.index(b"\n", pos)
        header = raw[pos:nl].decode("utf-8")
        size = int(header.split()[2])
        content = raw[nl + 1 : nl + 1 + size].decode("utf-8")
        pos = nl + 1 + size + 1
        data = json.loads(content)
        dim, task, ex = fpath.split("/")[:3]
        records.append((dim, task, ex, data["skill_sequence"]))
    return head, records


def run_full_dataset_audit(vu, seq_indep: set[str], dataset_git_dir: str) -> None:
    head, records = load_dataset_from_git(dataset_git_dir)
    print("\n=== Full Dataset Audit: VLABench/vlm_evaluation_v1.0 ===")
    print(f"Dataset git commit: {head} (matches pinned {DATASET_COMMIT}: {head == DATASET_COMMIT})")
    print(f"Total episodes: {len(records)}")

    blind_k1 = make_blind_constant_seq(max_id=19, reps_param=1, reps_noparam=3)
    blind_k5 = make_blind_constant_seq(max_id=19, reps_param=5, reps_noparam=5)
    print(f"Blind constant lengths: rep=1 -> {len(blind_k1)} steps, rep=5 -> {len(blind_k5)} steps")

    strategies = [
        ("Exact Ground Truth (pred == gt)", lambda gt: gt),
        ("Reversed Names + Original Params", reverse_names_keep_params),
        ("Blind Constant (IDs 0..19, rep=1, 129 steps)", lambda _gt: blind_k1),
        ("Blind Constant (IDs 0..19, rep=5, 615 steps)", lambda _gt: blind_k5),
    ]
    dim_order = ["M&T", "Spatial", "CommenSence", "Semantic", "PhysicsLaw", "Complex", "ALL"]

    for name, pred_fn in strategies:
        by_dim = defaultdict(lambda: defaultdict(list))
        errors = 0
        for dim, task, _ex, gt in records:
            dep = "Seq-independent" if task in seq_indep else "Sequential"
            pred = pred_fn(gt)
            try:
                res = vu.get_final_score(gt, pred, dependency=dep)
                res["eq6_total"] = eq6_total(res)
                for k, v in res.items():
                    by_dim[dim][k].append(v)
                    by_dim["ALL"][k].append(v)
            except Exception:
                errors += 1

        print(f"\n--- Strategy: {name} (errors={errors}) ---")
        for dim in dim_order:
            d = by_dim[dim]
            n = len(d["total_score"])
            print(
                f"  {dim:12s} (n={n:4d}): "
                f"SR={sum(d['skill_match_score'])/n:6.2f}  "
                f"PR={sum(d['entity_match_score'])/n:6.2f}  "
                f"SPR={sum(d['skill_with_entity_match_score'])/n:6.2f}  "
                f"PM={sum(d['exact_match_score'])/n:6.2f}  "
                f"official_total={sum(d['total_score'])/n:6.2f}  "
                f"eq6_total={sum(d['eq6_total'])/n:6.2f}"
            )


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify VLABench VLM scoring behavior.")
    parser.add_argument("--utils-py", default=None, help="Optional local path to pinned utils.py")
    parser.add_argument(
        "--seq-indep-json",
        default=None,
        help="Optional local path to pinned seq_independent_task.json",
    )
    parser.add_argument(
        "--dataset-git-dir",
        default=None,
        help="Optional local git clone of VLABench/vlm_evaluation_v1.0",
    )
    args = parser.parse_args()

    utils_bytes = load_or_fetch(args.utils_py, UTILS_URL, EXPECTED_UTILS_SHA256)
    seq_indep_bytes = load_or_fetch(
        args.seq_indep_json, SEQ_INDEP_URL, EXPECTED_SEQ_INDEP_SHA256
    )
    seq_indep = set(json.loads(seq_indep_bytes.decode("utf-8")))
    vu = import_module_from_bytes("vlabench_utils_pinned", utils_bytes)

    print(f"Code commit: {CODE_COMMIT}")
    print(f"utils.py SHA-256 verified: {EXPECTED_UTILS_SHA256}")
    print(f"seq_independent_task.json SHA-256 verified: {EXPECTED_SEQ_INDEP_SHA256}")
    print(f"Seq-independent tasks: {sorted(seq_indep)}\n")

    run_minimal_check(vu)
    if args.dataset_git_dir:
        run_full_dataset_audit(vu, seq_indep, args.dataset_git_dir)


if __name__ == "__main__":
    main()
