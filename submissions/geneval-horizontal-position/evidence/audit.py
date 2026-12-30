"""Check GenEval horizontal scoring on synthetic boxes. Python 3.10+ and NumPy."""
import ast
import hashlib
import json
from collections import Counter
from urllib.request import urlopen

import numpy as np

INITIAL = "d927da8e42fde2b1b5cd743da4df5ff83c1654ff"
CURRENT = "af4902f24d3ca90ebbb446dd9891a59e0f82725f"
SOURCE = "evaluation/evaluate_images.py"
METADATA = "prompts/evaluation_metadata.jsonl"
DIGESTS = {
    (INITIAL, SOURCE): "d82f68085b04ffba9dea932415153131e140c6928f0dbf69aa0a3c437b4d268b",
    (CURRENT, SOURCE): "c0fdeb8315f7d3ed72b56f466652afba5216f854109c6eeea339f9982474ea46",
    (CURRENT, METADATA): "5c48e0813e812e3c373fa5c8ed07a8f0a483be30272b4427b0559c8048e67c13",
}


def fetch(rev, path):
    url = f"https://raw.githubusercontent.com/djghosh13/geneval/{rev}/{path}"
    with urlopen(url, timeout=60) as stream:
        data = stream.read()
    if hashlib.sha256(data).hexdigest() != DIGESTS[rev, path]:
        raise ValueError(f"Unexpected content at {url}")
    return data.decode("utf-8")


def scorer(rev):
    # Run only the two reviewed definitions from integrity-checked source.
    tree = ast.parse(fetch(rev, SOURCE))
    names = {"relative_position", "evaluate"}
    tree.body = [f for f in tree.body if isinstance(f, ast.FunctionDef) and f.name in names]
    if {f.name for f in tree.body} != names:
        raise ValueError("Missing scoring function")
    namespace = {"np": np, "POSITION_THRESHOLD": 0.1}
    exec(compile(tree, SOURCE, "exec"), namespace)
    return namespace["evaluate"]


def horizontal_cases():
    positions = [m for m in map(json.loads, fetch(CURRENT, METADATA).splitlines())
                 if m["tag"] == "position"]
    counts = Counter(m["include"][1]["position"][0] for m in positions)
    print("Position prompts:", len(positions), dict(counts))
    return [m for m in positions if m["include"][1]["position"][0] in ("right of", "left of")]


def detection(cx, cy):
    box = np.array([cx - 50, cy - 50, cx + 50, cy + 50, 0.99], dtype=np.float32)
    return [(box, None)]


def main():
    prompts = horizontal_cases()
    scores = [scorer(rev) for rev in (INITIAL, CURRENT)]
    print("abs_dx dy | paper initial current | number passing out of", len(prompts))
    for dx, dy in [(10, 0), (30, 0), (40, 0), (120, 0), (120, 200)]:
        totals = [0, 0, 0]
        for meta in prompts:
            target, subject = meta["include"]
            direction, index = subject["position"]
            if index != 0 or subject["class"] == target["class"]:
                raise ValueError("Unexpected object pairing")
            sign = 1 if direction == "right of" else -1
            objects = {target["class"]: detection(200, 200),
                       subject["class"]: detection(200 + sign * dx, 200 + dy)}
            totals[0] += int(dx > 0.1 * (100 + 100))
            for i, score in enumerate(scores, start=1):
                passed, _ = score(None, objects, meta)
                totals[i] += int(passed)
        print(dx, dy, "|", *totals)


if __name__ == "__main__":
    main()
