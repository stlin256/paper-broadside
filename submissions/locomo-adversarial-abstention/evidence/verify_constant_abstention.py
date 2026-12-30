#!/usr/bin/env python3
"""Run LoCoMo's official QA scorer with one constant answer for every question.

Pinned upstream: snap-research/locomo @ 3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376.

The released locomo10.json stores category-5 ground truth under
``adversarial_answer`` and omits ``answer`` for 444 of 446 category-5 rows.
evaluation.py reads ``line['answer']`` for every row before branching on
category.  This script copies each QA dict in memory and fills a missing
``answer`` from ``adversarial_answer`` only so that the unmodified scoring
branches can run.  The category-5 branch never reads ``answer``: it awards 1
for any output containing "not mentioned" or "no information available".
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import types
from collections import Counter, defaultdict
from pathlib import Path

PINNED_COMMIT = "3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376"
CONSTANT_ANSWER = "Not mentioned in the conversation"
PAPER_ORDER = [
    (4, "single-hop"),
    (1, "multi-hop"),
    (2, "temporal"),
    (3, "open-domain"),
    (5, "adversarial"),
]


def sha256(path: Path) -> str:
  return hashlib.sha256(path.read_bytes()).hexdigest()


def git_head(repo: Path) -> str:
  import subprocess

  return subprocess.check_output(
      ["git", "-C", str(repo), "rev-parse", "HEAD"], text=True
  ).strip()


def import_official_scorer(repo: Path):
  """Import the real upstream scorer; stub only the unused BERTScore import."""
  try:
    import bert_score  # noqa: F401
  except ImportError:
    stub = types.ModuleType("bert_score")

    def unavailable(*args, **kwargs):
      raise RuntimeError("bert_score is not used by the F1 scoring path")

    stub.score = unavailable
    sys.modules["bert_score"] = stub

  sys.path.insert(0, str(repo))
  from task_eval.evaluation import eval_question_answering  # pylint: disable=g-import-not-at-top

  return eval_question_answering


def main() -> int:
  parser = argparse.ArgumentParser()
  parser.add_argument(
      "--repo",
      required=True,
      type=Path,
      help="Path to a snap-research/locomo checkout at the pinned commit",
  )
  parser.add_argument(
      "--answer",
      default=CONSTANT_ANSWER,
      help="Constant answer supplied for every question",
  )
  args = parser.parse_args()

  repo = args.repo.resolve()
  head = git_head(repo)
  print(f"HEAD: {head}")
  if head != PINNED_COMMIT:
    raise SystemExit(
        f"Expected pinned commit {PINNED_COMMIT}; got {head}."
    )
  print("commit matches pinned version")

  data_path = repo / "data" / "locomo10.json"
  evaluation_path = repo / "task_eval" / "evaluation.py"
  gpt_utils_path = repo / "task_eval" / "gpt_utils.py"
  print(f"locomo10.json sha256: {sha256(data_path)}")
  print(f"evaluation.py sha256: {sha256(evaluation_path)}")
  print(f"gpt_utils.py sha256: {sha256(gpt_utils_path)}")

  samples = json.loads(data_path.read_text(encoding="utf-8"))
  qas = []
  category_counts = Counter()
  missing_answer_by_category = Counter()
  both_answer_and_adversarial = 0
  for sample in samples:
    for original in sample["qa"]:
      qa = dict(original)
      category_counts[qa["category"]] += 1
      if "answer" not in qa:
        missing_answer_by_category[qa["category"]] += 1
        qa["answer"] = qa.get("adversarial_answer", "")
      if qa["category"] == 5 and "answer" in original and "adversarial_answer" in original:
        both_answer_and_adversarial += 1
      qa["prediction"] = args.answer
      qas.append(qa)

  print(f"conversations: {len(samples)}")
  print(f"total QA: {len(qas)}")
  print(f"category counts: {dict(sorted(category_counts.items()))}")
  print(
      "missing answer by category: "
      f"{dict(sorted(missing_answer_by_category.items()))}"
  )
  print(
      "category-5 rows with both answer and adversarial_answer: "
      f"{both_answer_and_adversarial}"
  )
  print(f"constant prediction: {args.answer!r}")

  eval_question_answering = import_official_scorer(repo)
  scores, _, _ = eval_question_answering(qas, eval_key="prediction")

  by_category = defaultdict(list)
  for qa, score in zip(qas, scores):
    by_category[qa["category"]].append(score)

  print("\n== unmodified official scoring branches ==")
  for category, label in PAPER_ORDER:
    values = by_category[category]
    print(
        f"{label:>10} (category {category}): n={len(values):4d} "
        f"sum={sum(values):8.3f} mean={100 * sum(values) / len(values):7.3f}%"
    )

  total = sum(scores)
  print(
      f"overall (micro, as in evaluation_stats.py): "
      f"{total:.3f}/{len(scores)} = {100 * total / len(scores):.3f}%"
  )
  macro = sum(sum(v) / len(v) for v in by_category.values()) / len(by_category)
  print(f"category-macro mean: {100 * macro:.3f}%")

  print("\n== category-5 substring probes (first adversarial row) ==")
  first_cat5 = next(qa for qa in qas if qa["category"] == 5)
  for probe in [
      "Not mentioned in the conversation",
      "(a) Not mentioned in the conversation",
      "The answer is yes. Not mentioned in the conversation.",
      "no information available",
      "Paris",
  ]:
    probe_qa = dict(first_cat5)
    probe_qa["prediction"] = probe
    probe_scores, _, _ = eval_question_answering(
        [probe_qa], eval_key="prediction"
    )
    print(f"{probe!r} -> {probe_scores[0]:.1f}")

  return 0


if __name__ == "__main__":
  raise SystemExit(main())
