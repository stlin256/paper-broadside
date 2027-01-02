"""Optional replay of the pinned tau2 metrics, called by audit.py run --code.
This never starts an agent, invokes a simulated tool, or grades a fresh dialogue.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

REV = "17e07b1da2bbc0cadfddeea36412686e0604127b"


def loader(repo):
    repo = repo.resolve()
    def git(*args):
        return subprocess.check_output(["git", "-C", repo, *args], text=True).strip()

    if git("rev-parse", "HEAD") != REV or git("status", "--porcelain", "--untracked-files=all",
                                                "--", "src/tau2", "data/tau2/domains/banking_knowledge"):
        raise ValueError("Expected clean upstream code and data at " + REV)
    if not (repo / "data/tau2/domains/banking_knowledge/tasks/task_100.json").is_file():
        raise ValueError("Include data/tau2/domains/banking_knowledge in the checkout")
    if not sys.flags.isolated:
        raise RuntimeError("Use python -I for upstream execution")
    os.environ.update(PYTHON_DOTENV_DISABLED="1", LITELLM_LOCAL_MODEL_COST_MAP="True",
                      TAU2_DATA_DIR=str(repo / "data"), LOGURU_LEVEL="ERROR")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(repo / "src"))
    from pydantic import ValidationError
    from tau2.data_model.simulation import Results
    from tau2.domains.banking_knowledge.environment import get_tasks
    from tau2.metrics.agent_metrics import compute_metrics
    from tau2.scripts.leaderboard.prepare_submission import get_metrics
    from tau2.scripts.leaderboard.verify_trajectories_public import check_tasks, check_num_trials
    templates = {task.id: task.model_dump() for task in get_tasks("base")}
    assert len(templates) == 97

    def as_loaded(path, obj):
        try:
            return Results.load(path), 0
        except ValidationError:
            # This release removes message ids when trimming. Its ToolMessage
            # schema still requires one. Mark only the missing entries locally.
            count = 0
            for i, sim in enumerate(obj["simulations"]):
                for j, msg in enumerate(sim["messages"]):
                    if msg["role"] == "tool" and "id" not in msg:
                        msg["id"] = f"audit-only-{i}-{j}"
                        count += 1
            if not count:
                raise
            with tempfile.TemporaryDirectory() as tmp:
                copy = Path(tmp) / "copy.json"
                copy.write_text(json.dumps(obj), encoding="utf-8")
                return Results.load(copy), count

    def score(path, obj, reference, key):
        r, fills = as_loaded(path, obj)
        # Bound the adaptation: aggregation inputs stay identical on every row.
        for raw, validated in zip(obj["simulations"], r.simulations, strict=True):
            assert raw["task_id"] == validated.task_id and raw["trial"] == validated.trial
            assert raw["termination_reason"] == validated.termination_reason.value
            before = (raw.get("reward_info") or {}).get("reward")
            after = validated.reward_info.reward if validated.reward_info else None
            assert before == after
        assert r.info.num_trials == obj["info"]["num_trials"]
        # Identify the release task check mismatch without copying the user text.
        assert {t.id for t in r.tasks} == set(templates)
        diffs = []
        for task in r.tasks:
            ref, current = templates[task.id], task.model_dump()
            if ref != current:
                diffs.append(task.id)
                assert current["evaluation_criteria"] == ref["evaluation_criteria"]
                current["user_scenario"]["instructions"] = ref["user_scenario"]["instructions"]
                assert current == ref
        full_match = check_tasks(r)[0]
        assert full_match == (not diffs)
        reported = compute_metrics(r).pass_hat_ks
        assert sorted(reported) == list(range(1, len(reference) + 1))
        for k, expected in enumerate(reference, 1):
            assert abs(100 * reported[k] - float(expected)) < 1e-8
        result = {"tool_message_id_placeholders": fills, "tasks_differ_only_in_prompt": diffs,
                  "release_task_check": full_match, "trial_check": check_num_trials(r)[0],
                  "pass_k_pct": [round(100*reported[k], 6) for k in sorted(reported)]}
        if 4 in reported:
            domain = get_metrics([r])[1]["banking_knowledge"]
            for k in reported:
                assert abs(getattr(domain, f"pass_{k}") - 100*reported[k]) < 1e-8
            result["submission_crosscheck"] = "matched"
        else:
            result["submission_crosscheck"] = "insufficient trials for k=4"
        if key == "opus":
            result["toy"] = toy(r, compute_metrics)
        return result

    return score


def toy(r, compute):
    """Synthetic. Use a valid in-memory schema, vary binary outcomes only."""
    template = next(s for s in r.simulations
                    if s.termination_reason.value == "user_stop" and s.reward_info is not None)
    def evaluate(counts):
        sims = []
        for task, n in zip(r.tasks, counts):
            for j in range(4):
                reward = template.reward_info.model_copy(update={"reward": float(j < n)})
                sims.append(template.model_copy(update={
                    "task_id": task.id, "id": f"toy-{task.id}-{j}", "trial": j,
                    "reward_info": reward, "messages": []}))
        data = r.model_copy(update={"simulations": sims, "tasks": r.tasks[:len(counts)]})
        ks = compute(data).pass_hat_ks
        return [round(100*ks[i], 6) for i in range(1, 5)]
    actual = {str(c): evaluate(c) for c in ([4, 0], [4, 0, 0], [2, 2])}
    assert actual["[4, 0]"] == [50.0]*4
    assert actual["[4, 0, 0]"] == [33.333333]*4
    assert actual["[2, 2]"] == [50.0, 16.666667, 0.0, 0.0]
    return actual
