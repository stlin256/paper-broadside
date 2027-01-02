#!/usr/bin/env python3
"""Run the relevant Gemma quantization logic with only the Python stdlib.

The upstream module imports JAX/Flax, so this witness extracts the exact
axis-mapping helper with AST and executes it directly.  It also reads the
actual call-site AST to show which argument the two fixed commits pass.
"""

from __future__ import annotations

import ast
import hashlib
import json
from collections.abc import Sequence
from pathlib import Path
import sys
import urllib.request


EINSUM = "BTD,NDH->BTNH"
MODULE_NAME = "attention_proj"


def load_helper(raw, filename):
  tree = ast.parse(raw.decode("utf-8"), filename=filename)
  helper = next(
      node
      for node in tree.body
      if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
      and node.name == "get_axis_to_reduce_from_einsum_str"
  )
  module = ast.Module(body=[helper], type_ignores=[])
  ast.fix_missing_locations(module)
  namespace = {"Sequence": Sequence}
  exec(compile(module, filename, "exec"), namespace)
  return namespace[helper.name], tree


def call_argument_source(tree: ast.AST) -> str:
  # Locate the method through the class body with the standard-library AST.
  cls = next(
      node
      for node in tree.body
      if isinstance(node, ast.ClassDef)
      and node.name == "SimulateQuantizedEinsum"
  )
  method = next(node for node in cls.body if isinstance(node, ast.FunctionDef) and node.name == "__call__")
  for node in ast.walk(method):
    if not isinstance(node, ast.Call):
      continue
    if not isinstance(node.func, ast.Name) or node.func.id != "get_axis_to_reduce_from_einsum_str":
      continue
    for keyword in node.keywords:
      if keyword.arg == "einsum_str":
        return ast.unparse(keyword.value)
  raise RuntimeError("call-site keyword not found")


def resolve_call_argument(source: str) -> str:
  if source == "self.wrapped.name":
    return MODULE_NAME
  if source == "einsum_str":
    return EINSUM
  raise RuntimeError(f"unexpected call argument: {source}")


def quantize_demo(x: list[list[list[float]]], pattern_axes: bool):
  """Pure-stdlib equivalent of the two per-channel scale reductions."""
  n_size = len(x)
  d_size = len(x[0])
  h_size = len(x[0][0])
  if pattern_axes:
    maxima = [
        [max(abs(x[n][d][h]) for d in range(d_size)) for h in range(h_size)]
        for n in range(n_size)
    ]
  else:
    maxima_by_h = [
        max(abs(x[n][d][h]) for n in range(n_size) for d in range(d_size))
        for h in range(h_size)
    ]
    maxima = [list(maxima_by_h) for _ in range(n_size)]

  result: list[list[list[float]]] = []
  for n in range(n_size):
    rows: list[list[float]] = []
    for d in range(d_size):
      row: list[float] = []
      for h in range(h_size):
        scale = 7.0 / maxima[n][h]
        q = max(-8, min(7, int(round(x[n][d][h] * scale))))
        row.append(q / scale)
      rows.append(row)
    result.append(rows)
  groups = maxima if pattern_axes else [maxima_by_h]
  return result, [7.0 / peak for row in groups for peak in row]


def max_abs_diff(a: list[list[list[float]]], b: list[list[list[float]]]) -> float:
  return max(
      abs(a[n][d][h] - b[n][d][h])
      for n in range(len(a))
      for d in range(len(a[n]))
      for h in range(len(a[n][d]))
  )


def main() -> int:
  if len(sys.argv) not in (1, 3):
    raise SystemExit("usage: witness.py [BASE_SOURCE FIXED_SOURCE]")
  specs = json.loads(Path(__file__).with_name("sources.json").read_text())
  outputs = []
  for i, (label, key) in enumerate((("base", "upstream_base"), ("fixed", "upstream_fix")), 1):
    spec = specs[key]
    filename = spec["file"]
    if len(sys.argv) == 3:
      raw = Path(sys.argv[i]).read_bytes()
    else:
      url = f"https://raw.githubusercontent.com/google-deepmind/gemma/{spec['commit']}/{filename}"
      with urllib.request.urlopen(url, timeout=30) as response:
        raw = response.read()
    if hashlib.sha256(raw).hexdigest() != spec["sha256"]:
      raise ValueError("unexpected source digest")
    helper, tree = load_helper(raw, filename)
    argument_source = call_argument_source(tree)
    argument_value = resolve_call_argument(argument_source)
    outputs.append(
        {
            "label": label,
            "file": filename,
            "sha256": spec["sha256"],
            "call_argument_ast": argument_source,
            "call_argument_value": argument_value,
            "helper_result": list(helper(argument_value)) if helper(argument_value) is not None else None,
        }
    )

  weights = [
      [[0.1, 1.0], [0.2, 1.2]],
      [[8.0, 0.3], [7.0, 0.4]],
  ]
  pattern, per_nh = quantize_demo(weights, pattern_axes=True)
  fallback, per_h = quantize_demo(weights, pattern_axes=False)
  assert [item["helper_result"] for item in outputs] == [None, [1]]
  assert per_nh == [7 / m for m in (0.2, 1.2, 8., 0.4)]
  assert per_h == [7 / m for m in (8., 1.2)]
  assert max_abs_diff(pattern, fallback) == 0.2
  payload = {
      "scales_by_N_then_H": per_nh,
      "scales_by_H": per_h,
      "einsum": EINSUM,
      "module_name": MODULE_NAME,
      "ast_helper_runs": outputs,
      "demo_weights": weights,
      "pattern_axis_demo": pattern,
      "fallback_axis_demo": fallback,
      "max_abs_difference": max_abs_diff(pattern, fallback),
      "demo_note": "stdlib demonstration of per-(N,H) versus per-H INT4 scaling for a 2x2x2 kernel",
  }
  print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
