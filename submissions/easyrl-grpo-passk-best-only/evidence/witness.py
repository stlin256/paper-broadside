#!/usr/bin/env python3
"""Stdlib-only witness for EasyR1 GRPO-Pass@k best-only advantage bug.

Fetches both fixed commits, verifies whole-file SHA-256, extracts the upstream
function with AST, and executes the extracted function against a tiny stdlib
Tensor/torch double. No vendored upstream source is stored in this directory.
"""
from __future__ import annotations

import ast
import hashlib
import json
import math
import urllib.request
from collections import defaultdict
from pathlib import Path

OLD_COMMIT = "4d13ebe55ad75230305e58a3e9cf48cd58042258"
FIX_COMMIT = "4c04e9d68a1882fe7ddcd6e853cb414017d9e247"
SOURCE_PATH = "verl/trainer/core_algos.py"
SOURCE_URL = "https://raw.githubusercontent.com/hiyouga/EasyR1/{commit}/" + SOURCE_PATH
OUT = Path(__file__).with_name("witness-output.txt")
EXPECTED_SHA256 = {
    OLD_COMMIT: "6ceafc31738f423910b1cb99ecda4e1a023a08068b32b6eb843c24c67f7980b2",
    FIX_COMMIT: "9d0bd0ff116f8cfe554022d79e76d8cdc6bf5f31c7cae67e384fa59d2ce72733",
}


class Tensor:
    """Minimal nested-list tensor double sufficient for the extracted function."""

    def __init__(self, data):
        if isinstance(data, Tensor):
            data = data.data
        if isinstance(data, (list, tuple)):
            self.data = [x.data if isinstance(x, Tensor) else x for x in data]
        else:
            self.data = data

    @property
    def shape(self):
        if isinstance(self.data, list):
            if self.data and isinstance(self.data[0], list):
                return (len(self.data), len(self.data[0]))
            return (len(self.data),)
        return ()

    def __getitem__(self, key):
        value = self.data[key]
        return Tensor(value) if isinstance(value, list) else value

    def __setitem__(self, key, value):
        self.data[key] = value.data if isinstance(value, Tensor) else value

    def sum(self, dim=-1):
        if dim != -1 or not isinstance(self.data, list):
            raise ValueError("witness only implements row sum dim=-1")
        if self.data and isinstance(self.data[0], list):
            return Tensor([sum(row) for row in self.data])
        return Tensor(sum(self.data))

    def unsqueeze(self, dim):
        if dim != -1 or not isinstance(self.data, list):
            raise ValueError("witness only implements unsqueeze(-1)")
        return Tensor([[x] for x in self.data])

    def __mul__(self, other):
        other = other.data if isinstance(other, Tensor) else other
        if isinstance(self.data, list) and isinstance(other, list):
            if self.data and isinstance(self.data[0], list):
                rows = []
                for row, orow in zip(self.data, other):
                    if len(row) == 1 and len(orow) > 1:
                        rows.append([row[0] * b for b in orow])
                    elif len(orow) == 1 and len(row) > 1:
                        rows.append([a * orow[0] for a in row])
                    else:
                        rows.append([a * b for a, b in zip(row, orow)])
                return Tensor(rows)
            return Tensor([a * b for a, b in zip(self.data, other)])
        return Tensor(self.data * other)

    __rmul__ = __mul__

    def to_plain(self):
        return self.data


class TorchDouble:
    Tensor = Tensor

    @staticmethod
    def tensor(value):
        return Tensor(value)

    @staticmethod
    def zeros_like(value):
        if isinstance(value.data, list):
            return Tensor([0.0 for _ in value.data])
        return Tensor(0.0)

    @staticmethod
    def topk(value, k=2):
        pairs = sorted(enumerate(value.data), key=lambda pair: pair[1], reverse=True)[:k]
        return Tensor([p[1] for p in pairs]), Tensor([p[0] for p in pairs])

    @staticmethod
    def std(value):
        xs = list(value.data)
        if len(xs) < 2:
            return 0.0
        mean = sum(xs) / len(xs)
        return math.sqrt(sum((x - mean) ** 2 for x in xs) / (len(xs) - 1))


def fetch_and_extract(commit):
    url = SOURCE_URL.format(commit=commit)
    req = urllib.request.Request(url, headers={"User-Agent": "paper-broadside-witness"})
    with urllib.request.urlopen(req, timeout=30) as response:
        source = response.read()
    digest = hashlib.sha256(source).hexdigest()
    if digest != EXPECTED_SHA256[commit]:
        raise RuntimeError(f"SHA-256 mismatch for {commit}: {digest}")
    tree = ast.parse(source.decode("utf-8"), filename=url)
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == "compute_grpo_passk_outcome_advantage":
            # Drop the registration decorator while retaining the exact upstream body and signature.
            node.decorator_list = []
            return source, node
    raise LookupError("target function not found")


def execute(commit, token_level_rewards, response_mask, index):
    source, node = fetch_and_extract(commit)
    module = ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[]))
    namespace = {
        "torch": TorchDouble(),
        "defaultdict": defaultdict,
        "register_adv_estimator": lambda *_a, **_k: (lambda fn: fn),
        "AdvantageEstimator": type("AdvantageEstimator", (), {"GRPO_PASSK": "GRPO_PASSK"}),
    }
    exec(compile(module, f"<upstream {commit[:8]} AST>", "exec"), namespace)
    fn = namespace["compute_grpo_passk_outcome_advantage"]
    result = fn(Tensor(token_level_rewards), Tensor(response_mask), index)
    return {
        "commit": commit,
        "source_sha256": hashlib.sha256(source).hexdigest(),
        "returns": result[1].to_plain(),
    }


def main():
    # Three responses in one rollout group. Reward sums are 1.0, 0.5, 0.25.
    rewards = [[0.5, 0.5], [0.25, 0.25], [0.125, 0.125]]
    mask = [[1.0, 1.0], [1.0, 1.0], [1.0, 1.0]]
    indices = ["group-0", "group-0", "group-0"]
    old = execute(OLD_COMMIT, rewards, mask, indices)
    fixed = execute(FIX_COMMIT, rewards, mask, indices)
    old_row_sums = [sum(row) for row in old["returns"]]
    fixed_row_sums = [sum(row) for row in fixed["returns"]]
    # The paper's pass@k rule requires only the best response to be non-zero.
    assert old_row_sums[1:] != [0.0, 0.0], old_row_sums
    assert fixed_row_sums[1:] == [0.0, 0.0], fixed_row_sums
    assert fixed_row_sums[0] > 0.0
    output = {
        "case": "one group, reward sums [1.0, 0.5, 0.25]",
        "valid_positions_per_row": 2,
        "response_mask": mask,
        "input_per_token_rewards": rewards,
        "paper_rule": "only the best generation has non-zero advantage r_max-r_second_max",
        "old": old,
        "fixed": fixed,
        "old_row_sums": old_row_sums,
        "fixed_row_sums": fixed_row_sums,
        "verdict": "old leaves non-best raw rewards; merged fix zeros non-best advantages",
    }
    rendered = json.dumps(output, sort_keys=True, indent=2) + "\n"
    OUT.write_text(rendered, encoding="utf-8")
    print(rendered, end="")


if __name__ == "__main__":
    main()
