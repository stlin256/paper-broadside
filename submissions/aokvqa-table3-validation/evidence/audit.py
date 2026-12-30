"""Audit ECCV 2022 A-OKVQA Table 3 validation scores. Python 3.10+, stdlib."""
import ast
from collections import Counter
from hashlib import sha256
import io
import json
from string import ascii_lowercase
import tarfile
from urllib.request import urlopen

DATA = "https://prior-datasets.s3.us-east-2.amazonaws.com/aokvqa/aokvqa_v1p0.tar.gz"
DATA_SHA = "3992b488babc0c1147f0def18c7a55274aeeb37ab668cf80226b8f62ee35a8e1"
VERSIONS = {
    "before": ("f186a15563c7b98800e449fa5b6d0dae6252438d",
               "33fd439798575ae6a3dd0d9999439ecec923b09452fbe41b4b54a3a69a5d6a5f"),
    "after": ("42e8c44ff40d13cf272776a3197365f582137772",
              "7234655c05764a554c9c5a592cfa069e4469d1a0db5d0b2361b5d4f1eb372b76"),
}

# Schwenk et al., ECCV 2022, p. 10, Table 3 (a-p).
# Validation percentages in hundredths of a percentage point, MC then DA.
MC = [2670, 2949, 3070, 3293, 3274, 3042, 3740, 3507, 2819, 3321, 5628, 5256, 4084, 4819, 5377, 5693]
DA = [3, 15, 175, 952, 1310, 44, 556, 1298, 268, 515, 224, 233, 1895, 108, 1036, 3089]


def checked(url, digest):
    with urlopen(url, timeout=60) as response:
        data = response.read()
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"Unexpected content at {url}")
    return data


def evaluator(revision, digest):
    url = f"https://raw.githubusercontent.com/allenai/aokvqa/{revision}/evaluation/eval_predictions.py"
    tree = ast.parse(checked(url, digest))
    # Keep only the reviewed scoring function. Skip imports and CLI.
    tree.body = [f for f in tree.body if isinstance(f, ast.FunctionDef) and f.name == "eval_aokvqa"]
    if len(tree.body) != 1:
        raise ValueError("Missing scoring function")
    namespace = {}
    exec(compile(tree, url, "exec"), namespace)
    return namespace["eval_aokvqa"]


def incompatible(values, units):
    # Enumerate every integer numerator. Include both endpoints of rounding
    # intervals so that tie-breaking cannot produce a false incompatibility.
    bad = []
    for row, value in zip(ascii_lowercase, values):
        if not any(2 * abs(10000 * k - value * units) <= units for k in range(units + 1)):
            bad.append(row)
    return "".join(bad) or "-"


def main():
    with tarfile.open(fileobj=io.BytesIO(checked(DATA, DATA_SHA)), mode="r:gz") as archive:
        train = json.load(archive.extractfile("aokvqa_v1p0_train.json"))
        val = json.load(archive.extractfile("aokvqa_v1p0_val.json"))
    full = len(val)
    kept = sum(x["difficult_direct_answer"] is False for x in val)
    if (len(train), full, kept, len({x["question_id"] for x in val})) != (17056, 1145, 1075, 1145):
        raise ValueError("Unexpected split or duplicate validation IDs")

    # Reimplement heuristics/most_common_answer.py, preserving option order on ties.
    freq = Counter(x["choices"][x["correct_choice_idx"]] for x in train)
    default = max(freq, key=freq.get)
    mc, da = {}, {}
    for x in val:
        q = x["question_id"]
        known = [c for c in x["choices"] if c in freq]
        mc[q] = max(known, key=freq.get, default=default)
        da[q] = default

    print("train, val, retained:", len(train), full, kept)
    print("MC predictions outside choices:", sum(mc[x["question_id"]] not in x["choices"] for x in val))
    for name, version in VERSIONS.items():
        score = evaluator(*version)
        n_mc, n_da = (kept, full) if name == "before" else (full, kept)
        print(name, "incompatible MC:", incompatible(MC, n_mc),
              "DA:", incompatible(DA, 3 * n_da))
        for task, pred, is_mc, n in [("MC", mc, True, n_mc), ("DA", da, False, n_da)]:
            pct = score(val, pred, multiple_choice=is_mc, strict=False)
            units = n if is_mc else 3 * n
            print(name, task, f"{round(pct * units / 100)}/{units} = {pct:.6f}%")


if __name__ == "__main__":
    main()
