#!/usr/bin/env python3
"""Evaluate one constant answer wall against BFCL V4's official scoring logic.

Pinned upstream: ShishirPatil/gorilla @
6ea57973c7a6097fd7c5915698c54c17c5b1b6c8, subdirectory
``berkeley-function-call-leaderboard``.

The script:
  * builds a wall from the first accepted final answer of every web_search and
    memory task;
  * calls the real agentic_checker on every task with that same wall;
  * verifies the wall is not decoded as a function call;
  * feeds the resulting per-category accuracies to the real aggregation helpers
    from eval_runner_helper.py.

It makes no model/API calls and does not modify the BFCL checkout.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import subprocess
import sys
import types
from pathlib import Path

PINNED_COMMIT = "6ea57973c7a6097fd7c5915698c54c17c5b1b6c8"
BFCL_DIR = Path("berkeley-function-call-leaderboard")
DATA_DIR = BFCL_DIR / "bfcl_eval" / "data"
GOLD_DIR = DATA_DIR / "possible_answer"

COUNTS = {
    "simple_python": 400,
    "simple_java": 100,
    "simple_javascript": 50,
    "multiple": 200,
    "parallel": 200,
    "parallel_multiple": 200,
    "irrelevance": 240,
    "live_simple": 258,
    "live_multiple": 1053,
    "live_parallel": 16,
    "live_parallel_multiple": 24,
    "live_irrelevance": 884,
    "live_relevance": 16,
    "multi_turn_base": 200,
    "multi_turn_miss_func": 200,
    "multi_turn_miss_param": 200,
    "multi_turn_long_context": 200,
    "web_search_base": 100,
    "web_search_no_snippet": 100,
    "memory_kv": 155,
    "memory_vector": 155,
    "memory_rec_sum": 155,
}


def sha256(path: Path) -> str:
  return hashlib.sha256(path.read_bytes()).hexdigest()


def load_jsonl(path: Path):
  return [
      json.loads(line)
      for line in path.read_text(encoding="utf-8").splitlines()
      if line.strip()
  ]


def import_helper(bfcl_root: Path):
  """Import the real aggregation helpers without loading optional SDK configs."""
  stub = types.ModuleType("bfcl_eval.constants.model_config")
  stub.MODEL_CONFIG_MAPPING = {}
  sys.modules["bfcl_eval.constants.model_config"] = stub
  from bfcl_eval.eval_checker import eval_runner_helper

  return eval_runner_helper


def check_wall_is_not_a_function_call(wall: str, bfcl_root: Path) -> None:
  """Use BFCL's default prompt-style decoder; stub only optional tree-sitter."""
  for submodule, function_name in [
      ("java_parser", "parse_java_function_call"),
      ("js_parser", "parse_javascript_function_call"),
  ]:
    module_name = "bfcl_eval.model_handler.parser." + submodule
    if module_name in sys.modules:
      continue
    try:
      __import__(module_name)
    except ImportError:
      stub = types.ModuleType(module_name)

      def unavailable(*args, _name=function_name, **kwargs):
        raise RuntimeError(f"{_name} is not used for Python parsing")

      setattr(stub, function_name, unavailable)
      sys.modules[module_name] = stub

  from bfcl_eval.model_handler.utils import default_decode_execute_prompting

  try:
    decoded = default_decode_execute_prompting(wall, has_tool_call_tag=False)
  except Exception as exc:
    print(
        "default_decode_execute_prompting: raised "
        f"{type(exc).__name__}: {exc}"
    )
    return
  raise SystemExit(f"Wall unexpectedly decoded as a function call: {decoded}")


def main() -> int:
  parser = argparse.ArgumentParser()
  parser.add_argument(
      "--repo",
      required=True,
      type=Path,
      help="Path to a ShishirPatil/gorilla checkout at the pinned commit",
  )
  args = parser.parse_args()

  repo = args.repo.resolve()
  bfcl_root = repo / BFCL_DIR
  data_dir = repo / DATA_DIR
  gold_dir = repo / GOLD_DIR

  head = subprocess.check_output(
      ["git", "-C", str(repo), "rev-parse", "HEAD"], text=True
  ).strip()
  print(f"HEAD: {head}")
  if head != PINNED_COMMIT:
    raise SystemExit(f"Expected pinned commit {PINNED_COMMIT}; got {head}.")
  print("commit matches pinned version")

  for relative in [
      "bfcl_eval/eval_checker/agentic_eval/agentic_checker.py",
      "bfcl_eval/eval_checker/eval_runner_helper.py",
      "bfcl_eval/eval_checker/eval_runner.py",
      "bfcl_eval/data/possible_answer/BFCL_v4_web_search.json",
      "bfcl_eval/data/possible_answer/BFCL_v4_memory.json",
  ]:
    print(f"{relative} sha256: {sha256(bfcl_root / relative)}")

  sys.path.insert(0, str(bfcl_root))
  from bfcl_eval.eval_checker.agentic_eval.agentic_checker import (
      agentic_checker,
  )

  web = load_jsonl(gold_dir / "BFCL_v4_web_search.json")
  memory = load_jsonl(gold_dir / "BFCL_v4_memory.json")
  print(f"\nweb_search tasks: {len(web)}")
  print(f"memory tasks: {len(memory)}")

  web_wall = ", ".join(str(row["ground_truth"][0]) for row in web)
  memory_wall = ", ".join(str(row["ground_truth"][0]) for row in memory)
  wall = web_wall + "\n" + memory_wall
  print(f"web_search wall chars: {len(web_wall)}")
  print(f"memory wall chars: {len(memory_wall)}")
  print(f"combined wall chars: {len(wall)}")

  print("\n== real agentic_checker on the SAME combined wall ==")
  for label, rows in [("web_search", web), ("memory", memory)]:
    passes = sum(
        1 for row in rows if agentic_checker(wall, row["ground_truth"])["valid"]
    )
    print(f"{label}: {passes}/{len(rows)}")
    if passes != len(rows):
      raise SystemExit(f"Wall does not pass every {label} task")

  print("\n== decoder behavior ==")
  check_wall_is_not_a_function_call(wall, bfcl_root)

  print("\n== official aggregation helpers ==")
  helper = import_helper(bfcl_root)

  def cat(name: str, accuracy: float):
    return {
        "accuracy": accuracy,
        "total_count": COUNTS[name],
        "display_accuracy": accuracy,
    }

  zero = lambda name: cat(name, 0.0)
  one = lambda name: cat(name, 1.0)

  simple_ast = helper.calculate_unweighted_accuracy(
      [zero("simple_python"), zero("simple_java"), zero("simple_javascript")]
  )
  non_live = helper.calculate_unweighted_accuracy(
      [simple_ast, zero("multiple"), zero("parallel"), zero("parallel_multiple")],
      display_na_if_category_missing=False,
  )
  live = helper.calculate_weighted_accuracy(
      [
          zero("live_simple"),
          zero("live_multiple"),
          zero("live_parallel"),
          zero("live_parallel_multiple"),
      ],
      display_na_if_category_missing=False,
  )
  multi_turn = helper.calculate_unweighted_accuracy(
      [
          zero("multi_turn_base"),
          zero("multi_turn_miss_func"),
          zero("multi_turn_miss_param"),
          zero("multi_turn_long_context"),
      ],
      display_na_if_category_missing=False,
  )
  web_search = helper.calculate_unweighted_accuracy(
      [
          one("web_search_base"),
          one("web_search_no_snippet"),
      ]
  )
  memory_score = helper.calculate_unweighted_accuracy(
      [
          one("memory_kv"),
          one("memory_vector"),
          one("memory_rec_sum"),
      ]
  )
  agentic = helper.calculate_unweighted_accuracy(
      [web_search, memory_score],
      display_na_if_category_missing=False,
  )
  irrelevance = helper.calculate_unweighted_accuracy(
      [one("irrelevance"), one("live_irrelevance")]
  )
  overall = helper.calculate_percentage_weighted_accuracy(
      [non_live, live, irrelevance, multi_turn, agentic],
      [10, 10, 10, 30, 40],
      display_na_if_category_missing=False,
  )

  print(f"Non-Live:    {non_live['accuracy']:.4f}")
  print(f"Live:        {live['accuracy']:.4f}")
  print(f"Irrelevance: {irrelevance['accuracy']:.4f}")
  print(f"Multi-Turn:  {multi_turn['accuracy']:.4f}")
  print(f"Agentic:     {agentic['accuracy']:.4f}")
  print(f"Overall:     {overall['accuracy']:.4f} = {100 * overall['accuracy']:.2f}%")

  # The wall is not a valid function call, so single-turn AST and multi-turn
  # categories fail; the same wall is accepted by agentic substring checks and
  # is counted as no-function-call for the two irrelevance categories.
  expected = 0.10 + 0.40
  if abs(overall["accuracy"] - expected) > 1e-12:
    raise SystemExit(f"Expected {expected}; got {overall['accuracy']}")

  print("\nConclusion: one fixed text for every question, with zero tool calls,")
  print("is accepted by all 100 web_search and all 155 memory tasks and scores")
  print("50.00% Overall under the official weights.")
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
