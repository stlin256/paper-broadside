"""Audit unedited, archived TAT-LLM answers. Python 3.12.16, MITNC-1.0.

No model, network or external command calls. Requires a local TAT-LLM checkout.
Only pure arithmetic expressions are passed to the upstream executor.
"""
import argparse
import ast
import csv
from decimal import Decimal, InvalidOperation
import hashlib
import json
import operator
from pathlib import Path
import sys
from types import ModuleType


REV = "4d3fd213049ab87ecc6e725bc4a2cfd2421ba6fc"
EXAMPLE = "7645f09642d6f2db485e05ac58013f26"
HASHES = {
    "tat_llm_eval.py": "e5c00ee6302275b406128e0b9a07a391aba4edc4fd27b66f83cfe1e5cea21f0d",
    "tatqa_metric.py": "3b7a7b4b7ab4b9264fc7098d17870cdb8c2e791e2ad472985d4a6371588caf22",
    "tatqa_utils.py": "dfeaf8fda3d20bf03b09255efe23998d153b56d6f88869f9a2ffcf202f90caa2",
    "test": "c4d08418359c1d76468dec420ee748a37f48c06b63cb8ec2766f19d5d314b597",
    "7b-fft": "fa29b6cd81e0a1c79ea620e953a2bd14160caa08eaa4fd718b1d86efdb9806b5",
    "7b-lora": "51194a44fdd73ffda23209c22eeb3148dcf92444db5b702d6926396aab5ea55b",
    "13b-fft": "c2eaefb4fd02043ad5a158354e388443a2b2ec3cb4192a56a548d58b407f6c35",
    "13b-lora": "0df7c1b63dc4fb2f7175707bb4845d4d23f2b6eccbe6f35bbdf6026ed4b6fff0",
    "70b-fft": "3f49354d04311927e242f9c798dfb9cafce2c150049834ab96efc5793edaa7fc",
    "70b-lora": "a8cfbcab846551c034d0db44a8743fd522f7ad7c658a40642c835dcf90303c60",
}


def checked(path, key):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != HASHES[key]:
        raise ValueError(f"Unexpected {path}. Check revision {REV} and LF endings.")
    return raw.decode("utf-8")


def load(root):
    for name in ("tatqa_utils", "tatqa_metric", "tat_llm_eval"):
        module = ModuleType(name)
        sys.modules[name] = module
        file = name + ".py"
        exec(compile(checked(root / file, file), file, "exec"), vars(module))
    assert module.mode == "sft" and module.with_scale
    return module


def arithmetic(expr):
    """Only numbers, parentheses and the four arithmetic operations."""
    if len(expr) > 200:
        raise ValueError
    tree = ast.parse(expr, mode="eval")
    binary = {ast.Add: operator.add, ast.Sub: operator.sub,
              ast.Mult: operator.mul, ast.Div: operator.truediv}
    unary = {ast.UAdd: operator.pos, ast.USub: operator.neg}

    def calculate(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return node.value
        if isinstance(node, ast.UnaryOp) and type(node.op) in unary:
            return unary[type(node.op)](calculate(node.operand))
        if isinstance(node, ast.BinOp) and type(node.op) in binary:
            return binary[type(node.op)](calculate(node.left), calculate(node.right))
        raise ValueError("Expected numeric arithmetic")

    return calculate(tree.body)


def eligible(api, q, text):
    lower = text.lower()
    try:
        rows = api.analyze_sft_response(lower)
        if rows["1"] != "arithmetic":
            return False
        # Require a literal final answer, the step-4 result and the executed
        # expression to ALL equal the exact negative of the reference.
        final, label = lower.split("the answer is:")[1].strip().replace("</s>", "").split("####")
        unit = label.replace("and its corresponding scale is:", "").strip()
        if unit != rows["5"] or unit != (q["scale"] or "none"):
            return False
        gold = Decimal(str(q["answer"]))
        if not gold or Decimal(final.strip()) != -gold or Decimal(rows["4"]) != -gold:
            return False
        expr = api.clean_equation(rows["3"])
        result = arithmetic(expr)
        return Decimal(str(result)) == -gold and Decimal(str(round(result, 4))) == -gold
    except (InvalidOperation, ArithmeticError, SyntaxError, ValueError, IndexError, KeyError):
        return False


def run(api, q, text, signed=False):
    base = api.measure_match
    try:
        if signed:
            api.measure_match = lambda a, b: a * b >= 0 and base(a, b)
        pred, scale, _, _ = api.parse_pred_answer(q, text, "tatqa")
    finally:
        api.measure_match = base
    assert scale == q["scale"]
    meter = api.TATEmAndF1()
    meter(ground_truth=q, prediction=pred, pred_scale=scale)
    em, f1 = meter.get_overall_metric()[:2]
    assert em == f1 and em in (0, 1)
    return pred, int(em)


def main():
    if not __debug__:
        raise RuntimeError("Run without -O to retain all checks.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="TAT-LLM at " + REV)
    args = parser.parse_args()
    api = load(args.root)
    dataset = json.loads(checked(args.root / "data/original/tatqa/tatqa_dataset_test.json", "test"))
    gold = {q["uid"]: q for section in dataset for q in section["questions"]}
    assert len(gold) == 1663 and dataset[97]["questions"][3]["uid"] == EXAMPLE
    assert dataset[97]["table"]["table"][6] == ["Facilities", "(4,775)", "7,834"]
    # Only the pre-screened arithmetic above can reach the executor.
    api.eval = arithmetic
    output = csv.writer(sys.stdout, lineterminator="\n")
    output.writerow(["model", "arithmetic", "opposite", "original_hits", "signed_hits"])
    seen = set()
    for size in ("7b", "13b", "70b"):
        for method in ("fft", "lora"):
            model = size + "-" + method
            path = (args.root / "data/prediction" / ("tat-llm-" + size)
                    / method / f"tatqa_tat_llm_{size}_pred.json")
            rows = json.loads(checked(path, model))
            assert len(rows) == 1663 and {x["id"] for x in rows} == set(gold)
            count = opposite = original = signed = 0
            for index, row in enumerate(rows):
                uid, text = row["id"], row["prediction"]
                q = gold[uid]
                if q["answer_type"] != "arithmetic":
                    continue
                count += 1
                if not eligible(api, q, text):
                    continue
                opposite += 1
                seen.add(uid)
                first, score1 = run(api, q, text)
                second, score2 = run(api, q, text, signed=True)
                original += score1
                signed += score2
                print(model, index, uid, q["answer"], first, score1, second, score2, file=sys.stderr)
                if model == "13b-lora" and uid == EXAMPLE:
                    assert index == 586 and first == [3059] and second == [-3059]
                    for expr, expected in (("7834 - 4775", 1), ("4775 - 7834", 0),
                                           ("7834 - 4773", 0)):
                        # Keep the same archived answer except for step 3.
                        variant = text.replace("4775 - 7834", expr)
                        print("step3", expr, run(api, q, variant), run(api, q, variant, True),
                              file=sys.stderr)
                        assert run(api, q, variant, True)[1] == expected
            output.writerow([model, count, opposite, original, signed])
    assert EXAMPLE in seen
    print("distinct question IDs", len(seen), file=sys.stderr)


if __name__ == "__main__":
    main()
