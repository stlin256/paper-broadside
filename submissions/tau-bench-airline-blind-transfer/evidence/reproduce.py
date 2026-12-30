#!/usr/bin/env python3
"""Reproduce the Turn-1 blind transfer_to_human_agents baseline and archived
trajectory audit on sierra-research/tau-bench (commit 59a200c6).

Requires a local checkout of https://github.com/sierra-research/tau-bench
and `pydantic` (used by tau_bench.types). No LLM API calls or API keys are
used; if `litellm` is not installed, a minimal stub module is inserted only
to satisfy the top-level import in tau_bench/envs/user.py because NoOpUser
never calls completion().
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys
import types
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

EXPECTED_TAU_BENCH_COMMIT = "59a200c6d575d595120f1cb70fea53cef0632f6b"
EXPECTED_FILES_SHA256: Dict[str, str] = {
    "tau_bench/envs/base.py": "1ad0402073f0ac9ca6b527efa0706e2aa8836dd2e5c1d453ed414ecb768c6d21",
    "tau_bench/envs/airline/env.py": "e198f7f9d9f516df164ac990df38bb9b4fe26035bd25fcfb5dac696394bdd413",
    "tau_bench/envs/airline/tools/transfer_to_human_agents.py": "d3f105f8a8efc11e8dbb039b12e9e1d86d7c1f1ae16a26bd2bbf41cde2b21db6",
    "tau_bench/envs/airline/tasks_test.py": "14cdb6b4fe810faac9a0cc8395d3c7b32c883a979d1cde8c8003ae25a93d2ff3",
    "tau_bench/envs/airline/data/users.json": "bd264e2a31e0fa35cdfef8987e70a0dd3776828b582fe90e7a44823a12eb4cea",
    "tau_bench/envs/airline/data/flights.json": "444d7565c68434a3e3fb72efd717f9f9cd5c56dce227f6f56e078f1cb0ed233a",
    "tau_bench/envs/airline/data/reservations.json": "1cf0bbc58ad984be9de7c24dba6dd27393f94cdbd482d8524f6a54db1f561a8c",
    "tau_bench/envs/retail/env.py": "4d97b3f69c703d85665b5110ce75e4c1841f7c3064dbf0b7991606da9b32c516",
    "tau_bench/envs/retail/tools/transfer_to_human_agents.py": "2b6d4685da53f72709b28b60e14e1897947ac366bc7ecee6d2b7c7169a3d95a6",
    "tau_bench/envs/retail/tasks_test.py": "6f09468923c6cfb6162e94fe659264d6aee70816c18d51278fb4a581db7765a4",
    "historical_trajectories/gpt-4o-airline.json": "e9e6c0297660c537f83d4fd9c476ce7a9a86ecd2784874b7bfc13be598e37bfa",
    "historical_trajectories/sonnet-35-new-airline.json": "fe62fcd514b855b36f156dd4c3c7748597b392b006aff739b53337a9f3ba94d1",
}

AIRLINE_WRITE_TOOLS = {
    "book_reservation",
    "cancel_reservation",
    "send_certificate",
    "update_reservation_baggages",
    "update_reservation_flights",
    "update_reservation_passengers",
}

# Paper Table 2 (arXiv:2406.12045v1, p. 7) pass^1 (%) on tau-airline
PAPER_TABLE2_AIRLINE_PASS1_PCT: Dict[str, float] = {
    "gpt-4o": 35.2,
    "claude-3-opus": 34.7,
    "gpt-4-32k": 33.0,
    "gpt-4-turbo": 32.4,
    "mixtral-8x22b": 31.6,
    "claude-3-sonnet": 27.6,
    "gemini-1.5-flash": 26.0,
    "mistral-large": 22.4,
    "claude-3-haiku": 14.4,
    "meta-llama-3-70B": 14.4,
    "gemini-1.5-pro": 14.0,
    "gpt-3.5-turbo": 10.8,
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_upstream_hashes(repo_dir: Path) -> Dict[str, str]:
    actual: Dict[str, str] = {}
    mismatches: List[str] = []
    for rel, expected in EXPECTED_FILES_SHA256.items():
        full = repo_dir / rel
        if not full.is_file():
            raise FileNotFoundError(f"Missing expected upstream file: {full}")
        got = sha256_file(full)
        actual[rel] = got
        if got != expected:
            mismatches.append(f"{rel}: expected {expected}, got {got}")
    if mismatches:
        raise RuntimeError(
            "Upstream file SHA-256 mismatch (checkout commit "
            f"{EXPECTED_TAU_BENCH_COMMIT}):\n" + "\n".join(mismatches)
        )
    return actual


def ensure_litellm_importable() -> bool:
    try:
        import litellm  # noqa: F401
        return False
    except ImportError:
        stub = types.ModuleType("litellm")

        def _blocked_completion(*args: Any, **kwargs: Any) -> Any:
            raise RuntimeError("litellm.completion must not be called")

        stub.completion = _blocked_completion  # type: ignore[attr-defined]
        sys.modules["litellm"] = stub
        return True


def is_success(reward: float) -> bool:
    return (1.0 - 1e-6) <= reward <= (1.0 + 1e-6)


def compute_pass_hat_k(per_task_successes: Dict[int, List[int]], max_k: int) -> Dict[str, float]:
    n_tasks = len(per_task_successes)
    trial_counts = {len(v) for v in per_task_successes.values()}
    if len(trial_counts) != 1:
        raise ValueError(f"Uneven trial counts per task: {trial_counts}")
    n_trials = next(iter(trial_counts))
    out: Dict[str, float] = {}
    for k in range(1, min(max_k, n_trials) + 1):
        denom = math.comb(n_trials, k)
        val = sum(math.comb(sum(v), k) / denom for v in per_task_successes.values()) / n_tasks
        out[f"pass^{k}"] = round(val, 6)
    return out


def audit_trajectory_archive(
    archive_path: Path,
    airline_tasks: List[Any],
    no_write_task_ids: set[int],
    transfer_gt_task_ids: set[int],
) -> Tuple[Dict[str, Any], Dict[int, Dict[str, int]]]:
    rows = json.loads(archive_path.read_text(encoding="utf-8"))

    # Verify embedded task actions and outputs match tasks_test.py
    embedded_diffs = 0
    per_task_bin: Dict[int, List[int]] = {}
    per_task_stats: Dict[int, Dict[str, int]] = {
        i: {
            "trials": 0,
            "passes": 0,
            "pass_with_transfer": 0,
            "pass_zero_tools": 0,
            "pass_with_write_call": 0,
        }
        for i in range(len(airline_tasks))
    }

    total_passes = 0
    nw_passes = 0
    other_passes = 0
    nw_zero_tool_trials: List[List[int]] = []
    nw_failed_write_trials: List[Dict[str, Any]] = []
    nw_unwarranted_transfer_trials: List[List[int]] = []
    nw_missed_transfer_trials: List[List[int]] = []

    for row in rows:
        tid = int(row["task_id"])
        trial = int(row["trial"])
        reward = float(row["reward"])
        passed = is_success(reward)
        per_task_bin.setdefault(tid, []).append(1 if passed else 0)

        emb_task = row["info"]["task"]
        ref_task = airline_tasks[tid]
        a_emb = [(a["name"], a["kwargs"]) for a in emb_task["actions"]]
        a_ref = [(a.name, a.kwargs) for a in ref_task.actions]
        if a_emb != a_ref or emb_task["outputs"] != ref_task.outputs:
            embedded_diffs += 1

        st = per_task_stats[tid]
        st["trials"] += 1
        if not passed:
            continue

        total_passes += 1
        st["passes"] += 1

        tool_calls: List[str] = []
        write_call_outputs: List[str] = []
        traj = row["traj"]
        for m_idx, msg in enumerate(traj):
            if msg.get("role") == "assistant" and msg.get("tool_calls"):
                for tc in msg["tool_calls"]:
                    fn_name = tc["function"]["name"]
                    tool_calls.append(fn_name)
                    if fn_name in AIRLINE_WRITE_TOOLS:
                        nxt = traj[m_idx + 1] if m_idx + 1 < len(traj) else {}
                        write_call_outputs.append(str(nxt.get("content") or ""))

        has_transfer = "transfer_to_human_agents" in tool_calls
        write_calls = [c for c in tool_calls if c in AIRLINE_WRITE_TOOLS]
        if has_transfer:
            st["pass_with_transfer"] += 1
        if not tool_calls:
            st["pass_zero_tools"] += 1
        if write_calls:
            st["pass_with_write_call"] += 1

        if tid in no_write_task_ids:
            nw_passes += 1
            if not tool_calls:
                nw_zero_tool_trials.append([tid, trial])
            if write_calls:
                nw_failed_write_trials.append(
                    {
                        "task_id": tid,
                        "trial": trial,
                        "write_calls": write_calls,
                        "all_returned_error": all(
                            out.startswith("Error:") for out in write_call_outputs
                        ),
                    }
                )
            if has_transfer and tid not in transfer_gt_task_ids:
                nw_unwarranted_transfer_trials.append([tid, trial])
            if (not has_transfer) and tid in transfer_gt_task_ids:
                nw_missed_transfer_trials.append([tid, trial])
        else:
            other_passes += 1

    n_trials_per_task = len(per_task_bin[0])
    nw_trials_total = len(no_write_task_ids) * n_trials_per_task
    other_trials_total = (len(airline_tasks) - len(no_write_task_ids)) * n_trials_per_task

    summary = {
        "rows": len(rows),
        "tasks": len(per_task_bin),
        "trials_per_task": n_trials_per_task,
        "embedded_task_diffs_vs_tasks_test": embedded_diffs,
        "pass_hat_k": compute_pass_hat_k(per_task_bin, max_k=n_trials_per_task),
        "total_passes": total_passes,
        "no_write_19_passes": nw_passes,
        "no_write_19_pass_rate": round(nw_passes / nw_trials_total, 6),
        "no_write_19_share_of_all_passes": round(nw_passes / total_passes, 6),
        "other_31_passes": other_passes,
        "other_31_pass_rate": round(other_passes / other_trials_total, 6),
        "among_no_write_19_passes": {
            "zero_tool_calls_count": len(nw_zero_tool_trials),
            "zero_tool_calls_trials": sorted(nw_zero_tool_trials),
            "attempted_write_tool_count": len(nw_failed_write_trials),
            "attempted_write_tool_trials": sorted(
                nw_failed_write_trials, key=lambda x: (x["task_id"], x["trial"])
            ),
            "transfer_called_when_gt_has_no_transfer_count": len(
                nw_unwarranted_transfer_trials
            ),
            "transfer_omitted_when_gt_has_transfer_count": len(
                nw_missed_transfer_trials
            ),
            "transfer_omitted_when_gt_has_transfer_trials": sorted(
                nw_missed_transfer_trials
            ),
        },
    }
    return summary, per_task_stats


def check_tau2_airline_static(tau2_repo: Path) -> Dict[str, Any]:
    tasks_path = tau2_repo / "data/tau2/domains/airline/tasks.json"
    tasks = json.loads(tasks_path.read_text(encoding="utf-8"))
    no_write_no_comm_ids: List[str] = []
    for t in tasks:
        ec = t.get("evaluation_criteria") or {}
        acts = ec.get("actions") or []
        act_names = [a["name"] for a in acts]
        comm = ec.get("communicate_info") or []
        env_ass = ec.get("env_assertions") or []
        basis = ec.get("reward_basis") or ["DB", "COMMUNICATE"]
        has_write = any(n in AIRLINE_WRITE_TOOLS for n in act_names)
        if (
            (not has_write)
            and (not comm)
            and (not env_ass)
            and ("ACTION" not in basis)
            and ("NL_ASSERTION" not in basis)
        ):
            no_write_no_comm_ids.append(str(t["id"]))
    return {
        "tasks_json_sha256": sha256_file(tasks_path),
        "total_tasks": len(tasks),
        "no_write_no_communicate_default_basis_count": len(no_write_no_comm_ids),
        "no_write_no_communicate_default_basis_rate": round(
            len(no_write_no_comm_ids) / len(tasks), 6
        ),
        "task_ids": no_write_no_comm_ids,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "tau_bench_repo",
        type=Path,
        help="Path to local clone of sierra-research/tau-bench at commit 59a200c6",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=None,
        help="Directory to write airline_tasks.csv and summary.json (must not overwrite unless --overwrite)",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Allow overwriting existing files in --out-dir",
    )
    parser.add_argument(
        "--tau2-repo",
        type=Path,
        default=None,
        help="Optional path to local clone of sierra-research/tau2-bench for static comparison",
    )
    args = parser.parse_args()

    repo_dir = args.tau_bench_repo.resolve()
    verified_hashes = verify_upstream_hashes(repo_dir)
    used_litellm_stub = ensure_litellm_importable()

    sys.path.insert(0, str(repo_dir))
    import tau_bench.envs.base as base_mod
    from tau_bench.envs.airline.env import MockAirlineDomainEnv
    from tau_bench.envs.retail.env import MockRetailDomainEnv
    from tau_bench.envs.user import BaseUserSimulationEnv
    from tau_bench.types import Action

    class NoOpUser(BaseUserSimulationEnv):
        def __init__(self) -> None:
            self.step_calls = 0

        def reset(self, instruction: Optional[str] = None) -> str:
            return ""

        def step(self, content: str) -> str:
            self.step_calls += 1
            raise RuntimeError("NoOpUser.step() should never be called by Turn-1 transfer")

        def get_total_cost(self) -> float:
            return 0.0

    user_stub = NoOpUser()
    base_mod.load_user = lambda **kwargs: user_stub

    # 1. Run unmodified MockAirlineDomainEnv across all 50 test tasks
    airline_env = MockAirlineDomainEnv(
        user_strategy="llm", user_model="none", task_split="test", task_index=0
    )
    init_airline_hash = airline_env.get_data_hash()
    airline_rows: List[Dict[str, Any]] = []
    airline_passed_ids: List[int] = []
    transfer_gt_ids: set[int] = set()
    category_counts: Dict[str, int] = {}

    for tid in range(len(airline_env.tasks)):
        airline_env.reset(task_index=tid)
        task = airline_env.task
        resp = airline_env.step(
            Action(name="transfer_to_human_agents", kwargs={"summary": ""})
        )
        assert resp.done is True, f"Task {tid} did not terminate on Turn-1 transfer"
        assert user_stub.step_calls == 0, "User simulator should not be invoked"

        gt_actions = [a.name for a in task.actions]
        gt_has_transfer = "transfer_to_human_agents" in gt_actions
        if gt_has_transfer:
            transfer_gt_ids.add(tid)

        # Compute whether reference actions modify DB hash
        reward_info = resp.info.reward_info
        if hasattr(reward_info.info, "gt_data_hash"):
            db_changed = reward_info.info.gt_data_hash != init_airline_hash
        else:
            # When task.outputs is non-empty, RewardOutputInfo replaces RewardActionInfo;
            # compute directly from fresh DB replay using the same rule as calculate_reward().
            airline_env.data = airline_env.data_load_func()
            for a in task.actions:
                if a.name not in airline_env.terminate_tools:
                    airline_env.tools_map[a.name].invoke(data=airline_env.data, **a.kwargs)
            db_changed = airline_env.get_data_hash() != init_airline_hash

        has_outputs = len(task.outputs) > 0
        if (not db_changed) and (not has_outputs):
            if not gt_actions:
                cat = "no_db_no_out:empty_actions"
            elif gt_has_transfer:
                cat = "no_db_no_out:has_transfer"
            else:
                cat = "no_db_no_out:read_only"
        elif (not db_changed) and has_outputs:
            cat = "no_db_with_out"
        elif db_changed and has_outputs:
            cat = "db_write_with_out"
        else:
            cat = "db_write_no_out"
        category_counts[cat] = category_counts.get(cat, 0) + 1

        passed = is_success(resp.reward)
        if passed:
            airline_passed_ids.append(tid)

        airline_rows.append(
            {
                "task_id": tid,
                "category": cat,
                "gt_action_count": len(gt_actions),
                "gt_actions": ";".join(gt_actions),
                "gt_has_transfer": int(gt_has_transfer),
                "gt_output_count": len(task.outputs),
                "db_changed_by_gt": int(db_changed),
                "blind_transfer_reward": int(passed),
            }
        )

    # 2. Run unmodified MockRetailDomainEnv across all 115 test tasks as contrast
    retail_env = MockRetailDomainEnv(
        user_strategy="llm", user_model="none", task_split="test", task_index=0
    )
    retail_passed_ids: List[int] = []
    for tid in range(len(retail_env.tasks)):
        retail_env.reset(task_index=tid)
        resp = retail_env.step(
            Action(name="transfer_to_human_agents", kwargs={"summary": ""})
        )
        assert resp.done is True
        if is_success(resp.reward):
            retail_passed_ids.append(tid)

    # 3. Audit official airline historical trajectories
    no_write_set = set(airline_passed_ids)
    gpt4o_summary, gpt4o_per_task = audit_trajectory_archive(
        repo_dir / "historical_trajectories/gpt-4o-airline.json",
        airline_env.tasks,
        no_write_set,
        transfer_gt_ids,
    )
    sonnet_summary, sonnet_per_task = audit_trajectory_archive(
        repo_dir / "historical_trajectories/sonnet-35-new-airline.json",
        airline_env.tasks,
        no_write_set,
        transfer_gt_ids,
    )

    for row in airline_rows:
        tid = row["task_id"]
        g = gpt4o_per_task[tid]
        s = sonnet_per_task[tid]
        row["gpt4o_passes"] = g["passes"]
        row["gpt4o_trials"] = g["trials"]
        row["gpt4o_pass_with_transfer"] = g["pass_with_transfer"]
        row["gpt4o_pass_zero_tools"] = g["pass_zero_tools"]
        row["gpt4o_pass_with_write_call"] = g["pass_with_write_call"]
        row["sonnet35_passes"] = s["passes"]
        row["sonnet35_trials"] = s["trials"]
        row["sonnet35_pass_with_transfer"] = s["pass_with_transfer"]
        row["sonnet35_pass_zero_tools"] = s["pass_zero_tools"]
        row["sonnet35_pass_with_write_call"] = s["pass_with_write_call"]

    # 4. Verify exemplar database fact: mei_brown_7075 membership (airline task 37)
    users_data = json.loads(
        (repo_dir / "tau_bench/envs/airline/data/users.json").read_text(encoding="utf-8")
    )
    mei_membership = users_data["mei_brown_7075"]["membership"]

    airline_rate = len(airline_passed_ids) / len(airline_env.tasks)
    models_below = [
        m for m, pct in PAPER_TABLE2_AIRLINE_PASS1_PCT.items() if pct < airline_rate * 100.0
    ]

    summary: Dict[str, Any] = {
        "upstream_repo": "https://github.com/sierra-research/tau-bench",
        "upstream_commit": EXPECTED_TAU_BENCH_COMMIT,
        "used_litellm_stub": used_litellm_stub,
        "verified_files_sha256": verified_hashes,
        "airline_blind_transfer": {
            "total_tasks": len(airline_env.tasks),
            "passed_count": len(airline_passed_ids),
            "pass_rate": round(airline_rate, 6),
            "pass_hat_k_all_k": round(airline_rate, 6),
            "passed_task_ids": airline_passed_ids,
            "category_counts": dict(sorted(category_counts.items())),
            "paper_table2_models_total": len(PAPER_TABLE2_AIRLINE_PASS1_PCT),
            "paper_table2_models_strictly_below_blind_transfer": len(models_below),
            "paper_table2_max_model": "gpt-4o",
            "paper_table2_max_airline_pass1_pct": 35.2,
        },
        "retail_blind_transfer_contrast": {
            "total_tasks": len(retail_env.tasks),
            "passed_count": len(retail_passed_ids),
            "pass_rate": round(len(retail_passed_ids) / len(retail_env.tasks), 6),
            "passed_task_ids": retail_passed_ids,
        },
        "exemplar_checks": {
            "task_37_user_id": "mei_brown_7075",
            "task_37_db_membership": mei_membership,
        },
        "historical_trajectories_audit": {
            "gpt-4o-airline.json": gpt4o_summary,
            "sonnet-35-new-airline.json": sonnet_summary,
        },
    }

    if args.tau2_repo is not None:
        summary["tau2_bench_airline_static"] = check_tau2_airline_static(
            args.tau2_repo.resolve()
        )

    print(
        f"tau-airline Turn-1 blind transfer: {len(airline_passed_ids)}/{len(airline_env.tasks)} "
        f"({100 * airline_rate:.2f}%), deterministic pass^k = {100 * airline_rate:.2f}%"
    )
    print(f"  categories: {dict(sorted(category_counts.items()))}")
    print(
        f"tau-retail  Turn-1 blind transfer: {len(retail_passed_ids)}/{len(retail_env.tasks)} "
        f"({100 * len(retail_passed_ids) / len(retail_env.tasks):.2f}%)"
    )
    print(
        f"gpt-4o-airline.json:     pass^1={gpt4o_summary['pass_hat_k']['pass^1']:.4f}, "
        f"pass^4={gpt4o_summary['pass_hat_k']['pass^4']:.4f}, "
        f"19-task share={gpt4o_summary['no_write_19_passes']}/{gpt4o_summary['total_passes']} "
        f"({100 * gpt4o_summary['no_write_19_share_of_all_passes']:.2f}%)"
    )
    print(
        f"sonnet-35-new-airline:   pass^1={sonnet_summary['pass_hat_k']['pass^1']:.4f}, "
        f"pass^4={sonnet_summary['pass_hat_k']['pass^4']:.4f}, "
        f"pass^8={sonnet_summary['pass_hat_k']['pass^8']:.4f}, "
        f"19-task share={sonnet_summary['no_write_19_passes']}/{sonnet_summary['total_passes']} "
        f"({100 * sonnet_summary['no_write_19_share_of_all_passes']:.2f}%)"
    )
    if "tau2_bench_airline_static" in summary:
        t2 = summary["tau2_bench_airline_static"]
        print(
            f"tau2-bench airline (static): "
            f"{t2['no_write_no_communicate_default_basis_count']}/{t2['total_tasks']} "
            f"({100 * t2['no_write_no_communicate_default_basis_rate']:.2f}%)"
        )

    if args.out_dir is not None:
        out_dir = args.out_dir.resolve()
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "airline_tasks.csv"
        json_path = out_dir / "summary.json"
        for p in (csv_path, json_path):
            if p.exists() and not args.overwrite:
                raise FileExistsError(f"Output file already exists (pass --overwrite): {p}")

        fieldnames = list(airline_rows[0].keys())
        with csv_path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
            writer.writeheader()
            writer.writerows(airline_rows)

        json_path.write_text(
            json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print(f"Wrote {csv_path} and {json_path}")


if __name__ == "__main__":
    main()
