#!/usr/bin/env python3
"""AST-only witness for RecBole Pop duplicate counting.

The script downloads two pinned upstream files, extracts the real
Pop.calculate_loss method with the standard-library ast module, and runs it
against a tiny tensor-like model. No third-party package is imported.
"""
from __future__ import annotations

import ast
from fractions import Fraction
import hashlib
import json
import urllib.request

OLD_COMMIT = "7b02be5ec80a88310f2d04a27a82adfcbb5dc211"
FIX_COMMIT = "32a0d9a848676931769cfbb1e4fa706218035e01"
PATH = "recbole/model/general_recommender/pop.py"
BASE = "https://raw.githubusercontent.com/RUCAIBox/RecBole/{}/{}"
ITEMS = [3, 5, 3, 7, 3, 5]
N_ITEMS = 10


class FakeTensor:
    def __init__(self, values):
        self.values = list(values)

    def __len__(self):
        return len(self.values)

    def __iter__(self):
        return iter(self.values)

    def unsqueeze(self, _dim):
        return self

    def to(self, *_args, **_kwargs):
        return self

    def __add__(self, other):
        if isinstance(other, FakeTensor):
            return FakeTensor([a + b for a, b in zip(self.values, other.values)])
        return FakeTensor([a + other for a in self.values])

    def __repr__(self):
        return repr(self.values)


class FakeSelection(FakeTensor):
    pass


class FakeCount:
    def __init__(self, n_items):
        self.values = [0] * n_items
        self.dtype = "long"

    def __getitem__(self, key):
        indices, _column = key
        return FakeSelection([self.values[i] for i in indices.values])

    def __setitem__(self, key, value):
        indices, _column = key
        # In this stand-in, duplicate destinations
        # receive identical RHS values. No backend write order is assumed.
        for index, new_value in zip(indices.values, value.values):
            self.values[index] = new_value

    def scatter_add_(self, _dim, index, values):
        for item, increment in zip(index.values, values.values):
            self.values[item] += increment
        return self

    def __repr__(self):
        return repr(self.values)


class FakeTorch:
    class nn:
        @staticmethod
        def Parameter(value):
            return value

    @staticmethod
    def ones_like(value):
        return FakeTensor([1] * len(value))

    @staticmethod
    def zeros(_n):
        return FakeTensor([0])

    @staticmethod
    def max(value, dim=0):
        return (FakeTensor([max(value.values)]), None)


def fetch(commit):
    url = BASE.format(commit, PATH)
    with urllib.request.urlopen(url, timeout=30) as response:
        source = response.read()
    expected = {
        OLD_COMMIT: "f83c5e876bcdc67ff34774759385b2b70a53ce5ddaa39ea93faa7488989cb151",
        FIX_COMMIT: "2e16ecba7cb81a3982f1999a2a9a42f11f079f5970eea8b04cecd57854ed5078",
    }
    if hashlib.sha256(source).hexdigest() != expected[commit]:
        raise ValueError("unexpected source digest")
    return url, source


def load_method(source):
    tree = ast.parse(source.decode("utf-8"), filename=PATH)
    pop_class = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "Pop")
    method = next(node for node in pop_class.body if isinstance(node, ast.FunctionDef) and node.name == "calculate_loss")
    wrapper = ast.Module(
        body=[ast.ClassDef(name="WitnessPop", bases=[], keywords=[], body=[method], decorator_list=[])],
        type_ignores=[],
    )
    ast.fix_missing_locations(wrapper)
    namespace = {"torch": FakeTorch}
    exec(compile(wrapper, PATH, "exec"), namespace)
    return namespace["WitnessPop"].calculate_loss


def run(commit):
    url, source = fetch(commit)
    method = load_method(source)
    model = type("Model", (), {})()
    model.ITEM_ID = "item_id"
    model.device = "cpu"
    model.item_cnt = FakeCount(N_ITEMS)
    model.max_cnt = None
    interaction = {model.ITEM_ID: FakeTensor(ITEMS)}
    method(model, interaction)
    return {
        "commit": commit,
        "source_url": url,
        "source_sha256": hashlib.sha256(source).hexdigest(),
        "counts": model.item_cnt.values,
        "max_cnt": model.max_cnt.values,
    }


def main():
    old = run(OLD_COMMIT)
    fixed = run(FIX_COMMIT)
    expected = [0] * N_ITEMS
    for item in ITEMS:
        expected[item] += 1
    for result in (old, fixed):
        maximum, = result["max_cnt"]
        assert maximum == max(result["counts"])
        result["sample_scores_by_id"] = {
            str(i): str(Fraction(result["counts"][i], maximum)) for i in sorted(set(ITEMS))
        }
    assert old["sample_scores_by_id"] == {"3": "1", "5": "1", "7": "1"}
    assert fixed["counts"] == expected
    assert fixed["sample_scores_by_id"] == {"3": "1", "5": "2/3", "7": "1/3"}
    out = {
        "ast": "stdlib ast.parse + exec of pinned upstream Pop.calculate_loss",
        "batch_item_ids": ITEMS,
        "expected_counts": expected,
        "old": old,
        "fixed": fixed,
        "verdict": {
            "old_unique_item_counts": {str(i): old["counts"][i] for i in sorted(set(ITEMS))},
            "fixed_counts": {str(i): fixed["counts"][i] for i in sorted(set(ITEMS))},
            "old_is_wrong": old["counts"] != expected,
            "fixed_matches_expected": fixed["counts"] == expected,
        },
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
