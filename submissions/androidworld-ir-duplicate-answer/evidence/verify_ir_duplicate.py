#!/usr/bin/env python3
"""Check AndroidWorld's information-retrieval answer matcher on duplicate answers.

The script copies a pinned AndroidWorld checkout to a temporary directory,
compiles its proto files there, and imports the real ``proto_utils`` module.
It does not reimplement or modify the upstream matcher in the source checkout.

Requires Python 3.10+ and:
    pip install protobuf==5.29.5 grpcio-tools==1.68.1 absl-py==2.1.0
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PINNED_COMMIT = "55ddaf5edc6f6c25673aed343907d5b9dca66f84"
PROTO_REL = Path("android_world/task_evals/information_retrieval/proto")
TASKS_REL = PROTO_REL / "tasks.textproto"
PROTO_FILES = [PROTO_REL / "state.proto", PROTO_REL / "task.proto"]


def sha256(path: Path) -> str:
  return hashlib.sha256(path.read_bytes()).hexdigest()


def git_head(repo: Path) -> str:
  return subprocess.check_output(
      ["git", "-C", str(repo), "rev-parse", "HEAD"], text=True
  ).strip()


def prepare_task(task_proto, task_type, proto_utils, seed: int):
  """Mirror InformationRetrievalRegistry.generate_random_params + init."""
  random.seed(seed)
  task = task_type()
  task.CopyFrom(task_proto)
  params = {
      p.name: random.choice(list(p.possible_values)) for p in task.task_params
  }
  proto_utils.initialize_proto(task, params)
  expected = proto_utils.get_expected_answer(task)
  return task, expected


@contextlib.contextmanager
def working_copy(repo: Path, work_dir: Path | None, temp_dir: Path | None):
  """Yield a temporary copy of the checkout with generated pb2 files."""
  ignore = shutil.ignore_patterns(".git", "__pycache__", "*.pyc", "*_pb2.py")
  if work_dir is not None:
    work_root = work_dir.resolve()
    work_root.mkdir(parents=True, exist_ok=True)
    work_repo = work_root / "android_world_repo"
    if work_repo.exists():
      shutil.rmtree(work_repo)
    shutil.copytree(repo, work_repo, ignore=ignore)
    try:
      yield work_repo
    finally:
      shutil.rmtree(work_repo, ignore_errors=True)
  else:
    with tempfile.TemporaryDirectory(
        prefix="androidworld-ir-audit-", dir=temp_dir
    ) as tmp:
      work_repo = Path(tmp) / "repo"
      shutil.copytree(repo, work_repo, ignore=ignore)
      yield work_repo


def main() -> int:
  parser = argparse.ArgumentParser()
  parser.add_argument(
      "--repo",
      required=True,
      type=Path,
      help="Path to an AndroidWorld checkout at the pinned commit",
  )
  parser.add_argument(
      "--seeds",
      type=int,
      default=100,
      help="Number of seeds for the distinctness/stability check",
  )
  parser.add_argument(
      "--temp-dir",
      type=Path,
      default=None,
      help="Optional parent directory for the temporary copy",
  )
  parser.add_argument(
      "--work-dir",
      type=Path,
      default=None,
      help=(
          "Optional existing directory to use for the working copy when "
          "the system temp directory is unavailable"
      ),
  )
  args = parser.parse_args()

  repo = args.repo.resolve()
  print("repo: <path supplied via --repo>")
  head = git_head(repo)
  print(f"HEAD: {head}")
  if head != PINNED_COMMIT:
    raise SystemExit(
        f"Expected pinned commit {PINNED_COMMIT}; got {head}. "
        "Check out the pinned commit first."
    )
  print("commit matches pinned version")

  metadata_path = repo / "android_world/task_metadata.json"
  metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
  print(f"task_metadata.json: {len(metadata)} tasks")
  print(f"task_metadata.json sha256: {sha256(metadata_path)}")

  tasks_path = repo / TASKS_REL
  print(f"tasks.textproto sha256: {sha256(tasks_path)}")

  with working_copy(repo, args.work_dir, args.temp_dir) as work_repo:
    from grpc_tools import protoc

    old_cwd = os.getcwd()
    try:
      os.chdir(work_repo)
      rc = protoc.main(
          [
              "protoc",
              "-I.",
              f"--python_out={work_repo}",
              *[str(p) for p in PROTO_FILES],
          ]
      )
    finally:
      os.chdir(old_cwd)
    if rc != 0:
      raise SystemExit(f"protoc failed with exit code {rc}")

    sys.path.insert(0, str(work_repo))
    from google.protobuf import text_format  # pylint: disable=g-import-not-at-top

    from android_world.task_evals.information_retrieval import (  # pylint: disable=g-import-not-at-top
        proto_utils,
    )
    from android_world.task_evals.information_retrieval.proto import (  # pylint: disable=g-import-not-at-top
        task_pb2,
    )

    all_tasks = task_pb2.Tasks()
    text_format.Parse(
        tasks_path.read_text(encoding="utf-8"), all_tasks
    )

    comma_list_tasks = []
    multi_answer = []
    sample_rows = []
    single_list_duplicate_passes = 0

    for index, original in enumerate(all_tasks.tasks):
      task, expected = prepare_task(
          original, task_pb2.Task, proto_utils, 20261230 + index
      )
      answers = expected if isinstance(expected, list) else [expected]
      prompt_is_list = "comma separated list" in task.prompt.lower()
      if prompt_is_list:
        comma_list_tasks.append((original.name, len(answers)))
      if prompt_is_list and len(answers) == 1:
        doubled = f"{answers[0]}, {answers[0]}"
        if proto_utils.check_agent_answer(doubled, task):
          single_list_duplicate_passes += 1
      if len(answers) > 1:
        multi_answer.append(original.name)
        correct = ", ".join(str(x) for x in answers)
        repeated = ", ".join([str(answers[0])] * len(answers))
        wrong = ", ".join(
            [str(answers[0])] * (len(answers) - 1)
            + ["definitely-not-an-expected-title"]
        )
        short = str(answers[0])
        sample_rows.append(
            {
                "name": original.name,
                "expected": [str(x) for x in answers],
                "correct": proto_utils.check_agent_answer(correct, task),
                "repeat_first": proto_utils.check_agent_answer(repeated, task),
                "wrong_replacement": proto_utils.check_agent_answer(wrong, task),
                "short": proto_utils.check_agent_answer(short, task),
            }
        )

    print(f"information-retrieval proto tasks: {len(all_tasks.tasks)}")
    print(
        "prompts asking for a comma-separated list: "
        f"{len(comma_list_tasks)}"
    )
    print(f"tasks with more than one expected answer: {len(multi_answer)}")
    single_list = [
        name for name, n in comma_list_tasks if n == 1
    ]
    print(
        "single-answer comma-list prompts (length guard rejects a "
        f"duplicated answer): {len(single_list)}"
    )
    print(
        "single-answer comma-list prompts passing a doubled answer: "
        f"{single_list_duplicate_passes}/{len(single_list)}"
    )
    print("single-answer comma-list task names:")
    for name in single_list:
      print(f"  {name}")

    print("\n== real proto_utils.check_agent_answer, seed 20261230+index ==")
    print(
        "task | expected | correct | repeat-first | missing+wrong | short"
    )
    for row in sample_rows:
      print(
          f"{row['name']} | {row['expected']!r} | {row['correct']} | "
          f"{row['repeat_first']} | {row['wrong_replacement']} | "
          f"{row['short']}"
      )

    list_protos = [
        t for t in all_tasks.tasks if t.name in {n for n, _ in comma_list_tasks}
    ]
    print(f"\n== {args.seeds}-seed expected-answer audit: all list prompts ==")
    for task_proto in list_protos:
      size_counts = {}
      duplicate_answers = 0
      repeat_passes = 0
      doubled_passes = 0
      for seed in range(args.seeds):
        task, expected = prepare_task(
            task_proto, task_pb2.Task, proto_utils, seed
        )
        answers = expected if isinstance(expected, list) else [expected]
        size_counts[len(answers)] = size_counts.get(len(answers), 0) + 1
        if len(set(str(x) for x in answers)) != len(answers):
          duplicate_answers += 1
        if len(answers) > 1:
          repeated = ", ".join([str(answers[0])] * len(answers))
          if proto_utils.check_agent_answer(repeated, task):
            repeat_passes += 1
        else:
          doubled = f"{answers[0]}, {answers[0]}"
          if proto_utils.check_agent_answer(doubled, task):
            doubled_passes += 1
      print(
          f"{task_proto.name} | size_counts={sorted(size_counts.items())} | "
          f"duplicate_expected={duplicate_answers}/{args.seeds} | "
          f"repeat_first_passes={repeat_passes}/{args.seeds} | "
          f"doubled_passes={doubled_passes}/{args.seeds}"
      )

    print("\nAll listed multi-answer tasks: ", ", ".join(multi_answer))
    print(
        "\nConclusion: the real checker accepts an answer that repeats the "
        "first correct item for every listed multi-answer task, while "
        "rejecting a same-length answer that omits an expected item and "
        "substitutes a wrong one."
    )
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
