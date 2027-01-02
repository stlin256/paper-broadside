"""Replay one public BIRD question. Usage: python replay.py INPUT_DIRECTORY"""

import hashlib
import importlib.util
import itertools
import json
import sqlite3
import sys
from pathlib import Path


INPUTS = {
    "dev.json": "ffd8018378ddb1a8794753e0a31cfc81862ff7318a5184c22f3dc4ce03a03feb",
    "superhero.sqlite": "75e94a2c3236ee3bb2c01fb97a1c4b4c1c269bcefd4eab1d04be323d2d0825b1",
    "evaluation.py": "2f591e559dc2d97e5b35d5b656e80b0c2edf968f0bb5a78ddfd1d88b4bbbc472",
    "turbo_dev.json": "4e74ed8a34192f60f65751beef7da7d6dd0b6ee71d894ecfe642bbf46786d181",
    "turbo_kg_dev.json": "1511489c56a7845ac281110a801fc8d21d8d332f7c230d411620878e9abda8c4",
}


def replay(folder):
    for filename, expected in INPUTS.items():
        if hashlib.sha256((folder / filename).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Unexpected file revision: {filename}")
    spec = importlib.util.spec_from_file_location("bird_scoring", folder / "evaluation.py")
    scorer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scorer)
    items = json.loads((folder / "dev.json").read_text(encoding="utf-8"))
    item, = [entry for entry in items if entry["question_id"] == 824]
    assert item["db_id"] == "superhero" and "alphabetical order" in item["question"]
    gold = item["SQL"].strip().rstrip(";")
    assert gold.endswith("ORDER BY T1.superhero_name")
    database = folder / "superhero.sqlite"
    connection = sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        reference = connection.execute(gold).fetchall()
        initials = "".join(row[0][0] for row in reference)
        assert initials == "CRT" and reference == sorted(reference)

        def score(label, query):
            rows = connection.execute(query).fetchall()
            letters = "".join(row[0][0] for row in rows)
            ordered = rows == reference
            official = scorer.execute_sql(query, gold, str(database))
            print(f"{label}\t{letters or '(empty)'}\t{int(ordered)}\t{official}")
            return letters, ordered, official

        print("case\tinitials\tordered_equal\tBIRD_EX")
        assert score("gold", gold) == ("CRT", True, 1)
        assert score("reverse", gold + " DESC") == ("TRC", False, 1)
        assert score("omit-last", gold + " LIMIT 2") == ("CR", False, 0)
        passes = ordered_passes = 0
        for order in itertools.permutations(initials):
            weights = " ".join(f"WHEN '{name}' THEN {idx}" for idx, name in enumerate(order))
            query = f"SELECT superhero_name FROM ({gold}) ORDER BY CASE substr(superhero_name,1,1) {weights} END"
            letters, ordered, official = score("perm-" + "".join(order), query)
            assert letters == "".join(order)
            passes += official
            ordered_passes += ordered
        assert (passes, ordered_passes) == (6, 1)

        for name, expected in [("turbo_dev", ("", False, 0)), ("turbo_kg_dev", ("CRT", True, 1))]:
            predictions = json.loads((folder / f"{name}.json").read_text(encoding="utf-8"))
            query, db_name = predictions["824"].split("\t----- bird -----\t")
            assert db_name == item["db_id"]
            assert score(name, query) == expected
    finally:
        connection.close()


if __name__ == "__main__":
    if len(sys.argv) != 2 or not __debug__:
        sys.exit("Usage: python replay.py INPUT_DIRECTORY (without -O)")
    replay(Path(sys.argv[1]))
