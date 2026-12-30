"""Replay two published TabMWP runs without a model, and audit unambiguous final options."""

import argparse
import ast
import importlib.util
import json
import random
import re
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

PIN = "5a1a52214521590b075f545b76a4f5ce666345e3"
TRAIN = "data/tabmwp/problems_train.json"
TEST = "data/tabmwp/problems_test.json"
RUNS = (
    ("run_gpt3_rl", "results/gpt3_rl/exp1_test_TQ-SA_2_seed_2.json", "cand_number", "cand_pids"),
    ("run_gpt3", "results/gpt3/exp4_test_TQ-SA_2_seed_2.json", "shot_number", "shot_pids"),
)
MARKER = "The answer is "


def load(repo, path):
    return json.loads((repo / path).read_text(encoding="utf-8"))


def functions(repo, folder):
    source = repo / folder / "utilities.py"
    spec = importlib.util.spec_from_file_location("extractor_" + folder, source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if hasattr(module, "normalize_answer"):
        return module.extract_prediction, module.normalize_answer
    # In the baseline driver load only the pure normalizer, not its model/API imports.
    driver = repo / folder / "run_gpt3.py"
    nodes = [n for n in ast.parse(driver.read_text()).body
             if isinstance(n, ast.FunctionDef) and n.name == "normalize_answer"]
    assert len(nodes) == 1
    namespace = {"re": re}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(driver), "exec"), namespace)
    return module.extract_prediction, namespace["normalize_answer"]


class Labels(list):
    def index(self, value, *args):
        self.requested.append(value)
        return super().index(value, *args)


def terminal_option(output, choices, labels):
    """Select from the output and choices only, never from the reference or stored grade."""
    text = output.strip()
    pos = text.rfind(MARKER)
    if pos < 0:
        return None
    prefix_match = re.match(r"^([A-Za-z]). ", text)
    first_capital = re.search(r"[Th]he answer is [A-Z]", text)
    if ((prefix_match and prefix_match[1].upper() in labels) or not first_capital
            or first_capital.start() != pos):
        return None
    tail = text[pos + len(MARKER):]
    candidates = [choice for choice in choices if len(choice) > 1 and choice[0] in labels
                  and tail in (choice, choice + ".")]
    if len(candidates) != 1:
        return None
    prefix = text[:pos]
    if not prefix.strip() or re.search(r"(?:[.!?][ \t]*|[\r\n]\s*)\Z", prefix):
        boundary = "ordinary_boundary"
    elif prefix.endswith(r"\n"):
        boundary = "literal_backslash_n"
    else:
        return None
    return candidates[0], boundary


def audit(repo, train_ids, test, folder, path, draw_key, ids_key):
    record = load(repo, path)
    archive, args = record["results"], record["args"]
    extract, norm = functions(repo, folder)
    letters = args["option_inds"]
    assert letters == list("ABCDEF") and list(test) == list(archive)
    choices = ["Blue", "Red", "Green"]
    for output, expected in (("Blue", "Blue"), ("The answer is A.", "Blue"),
                             ("The answer is Blue.", "Red")):
        assert extract(output, choices, letters) == expected
    random.seed(args["seed"])
    assert random.sample(train_ids, args[draw_key]) == record[ids_key]
    labels = Labels(letters)
    stats = Counter()
    groups = defaultdict(Counter)
    for pid, problem in test.items():
        row = archive[pid]
        raw, choices, unit = row["output"], problem["choices"], problem["unit"]
        # Keep the RNG stream intact, including out-of-range labels in non-selected rows.
        labels.requested = []
        pred = extract(raw, choices, labels)
        assert pred == row["prediction"]
        explicit = terminal_option(raw, choices, letters) if choices else None
        answer = norm(problem["answer"], unit).lower()
        old = norm(pred, unit).lower() == answer
        assert old == row["true_false"]
        stats["n"] += 1
        stats["mc"] += bool(choices)
        stats["original"] += old
        new = old
        if explicit is not None:
            name, boundary = explicit
            assert labels.requested == [name[0]]
            letter_index = letters.index(name[0])
            in_range = letter_index < len(choices)
            if in_range:
                assert pred == choices[letter_index]
            new = norm(name, unit).lower() == answer
            for key in ("all", "in_range" if in_range else "out_of_range", boundary):
                c = groups[key]
                c["n"] += 1
                c["different_choice"] += pred != name
                c["wrong_to_right"] += new and not old
                c["right_to_wrong"] += old and not new
        stats["explicit_text_first"] += new
    assert stats["n"] == record["count"] and stats["original"] == record["correct"]
    print(path, dict(stats))
    for name, counts in groups.items():
        print(" ", name, dict(counts))
    n = stats["n"]
    print(f"  accuracy: {100*stats['original']/n:.5f}% -> {100*stats['explicit_text_first']/n:.5f}%")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path, help="Clean checkout of the pinned PromptPG revision")
    repo = parser.parse_args().checkout.resolve()
    pin = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
    if pin != PIN:
        raise SystemExit(f"Use upstream revision {PIN}")
    files = [TRAIN, TEST]
    for folder, path, _, _ in RUNS:
        files.extend([path, folder + "/utilities.py", folder + "/run_gpt3.py"])
    subprocess.run(["git", "-C", str(repo), "diff", "--quiet", "HEAD", "--", *files], check=True)
    train_ids = list(load(repo, TRAIN))
    test = load(repo, TEST)
    for run in RUNS:
        audit(repo, train_ids, test, *run)


if __name__ == "__main__":
    main()
