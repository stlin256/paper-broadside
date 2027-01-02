#!/usr/bin/env python3
"""Standard-library AST witness for the fixed Ego3D-Bench evaluator."""
import argparse
import ast
import contextlib
import hashlib
import io
import json
import pathlib
import urllib.request

EXPECTED_SHA256 = "d83db4c26bf42ff91183f4fc2a648e8d92747d3744e3582f9060ba9fef7e33d4"


BASE = "https://raw.githubusercontent.com/vbdi/Ego3D-Bench/1c6342d91feda6f734f393d88dd9291acf4be632/"
PROMPT_SHA256 = "7b7ebcfae7c3445ed10e2b86e32e4151714fe59d7bb9d9f43e9c99932b2f36bf"


def read_source(path, relative):
    if path:
        return pathlib.Path(path).read_bytes()
    with urllib.request.urlopen(BASE + relative, timeout=30) as response:
        return response.read()


def load_upstream(path):
    data = read_source(path, "utils/eval.py")
    path = "utils/eval.py"
    digest = hashlib.sha256(data).hexdigest()
    if digest != EXPECTED_SHA256:
        raise SystemExit(f"SHA-256 mismatch: {digest}")
    tree = ast.parse(data.decode("utf-8"), filename=path)
    functions = {
        node.name: node
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    needed = {"extract_number_from_answer_tag_mult_choice", "eval_multi_choice", "eval_logs"}
    missing = needed - functions.keys()
    if missing:
        raise SystemExit(f"missing functions: {sorted(missing)}")
    module = ast.Module(body=[functions[name] for name in needed], type_ignores=[])
    ast.fix_missing_locations(module)
    namespace = {"json": json}
    exec(compile(module, path, "exec"), namespace)
    return data, tree, namespace, functions


def comparison_test(function_node):
    for node in ast.walk(function_node):
        if isinstance(node, ast.If) and node.lineno == 45:
            return node.test
    raise SystemExit("comparison expression not found at expected line")


def evaluate_comparison(namespace, expression, prediction, ground_truth):
    expr = ast.Expression(body=expression)
    ast.fix_missing_locations(expr)
    namespace["data"] = {"Processed_Pred": prediction, "GT": ground_truth}
    return bool(eval(compile(expr, "<upstream-comparison>", "eval"), namespace))


def run_eval(namespace, function, rows):
    log = "".join(json.dumps(row) + "\n" for row in rows)
    namespace["open"] = lambda name, mode: io.StringIO(log)
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        function("synthetic.jsonl")
    return output.getvalue().strip()


def trace_record(raw, namespace, options, response):
    if hashlib.sha256(raw).hexdigest() != PROMPT_SHA256:
        raise SystemExit("Unexpected prompt source")
    tree = ast.parse(raw)
    statements = {n.lineno: n for n in ast.walk(tree) if isinstance(n, ast.stmt)}
    row_node, = [n for n in ast.walk(tree) if isinstance(n, ast.Dict) and n.lineno == 123]
    category = "Ego_Centric_Motion_Reasoning"
    env = {"sample": {"category": category, "answer": "A", "options": options},
           "category": category, "question": "", "response": response}
    # Execute prompt, response cleanup and category dispatch without inference.
    parts = [statements[i] for i in (68, 70, 74, 119, 120, 136)]
    exec(compile(ast.Module(body=parts, type_ignores=[]), "qwen", "exec"), env)
    row = eval(compile(ast.Expression(row_node), "qwen", "eval"), env)
    assert "yes or no" in row["Question"] and env["multi_choice"]
    stdout = run_eval(namespace, lambda name: namespace["eval_logs"](name, env["multi_choice"]), [row])
    return {"category": category, "options": options, "options_nonempty": bool(options),
            "prompt_format": "yes or no", "Question_Type": row["Question_Type"],
            "GT": row["GT"], "GT_lower": row["GT"].lower(),
            "Processed_Pred": row["Processed_Pred"], "multi_choice": env["multi_choice"],
            "eval_logs_stdout": stdout}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream")
    parser.add_argument("--prompt")
    args = parser.parse_args()
    data, tree, namespace, functions = load_upstream(args.upstream)
    extract = namespace["extract_number_from_answer_tag_mult_choice"]
    evaluate = namespace["eval_multi_choice"]
    expression = comparison_test(functions["eval_multi_choice"])

    boundary_inputs = {
        "tagged_A": "<answer>A</answer>",
        "tagged_yes": "<answer>yes</answer>",
        "plain_B": "B",
        "missing_closing_tag": "<answer>A",
        "missing_opening_tag": "A</answer>",
        "empty": "",
    }
    extracted = {name: extract(value) for name, value in boundary_inputs.items()}
    comparisons = {
        "normal_tagged_A_against_A": evaluate_comparison(
            namespace, expression, boundary_inputs["tagged_A"], "A"
        ),
        "compliant_yes_no_against_A": evaluate_comparison(
            namespace, expression, boundary_inputs["tagged_yes"], "A"
        ),
        "plain_B_against_b": evaluate_comparison(
            namespace, expression, boundary_inputs["plain_B"], "b"
        ),
    }
    rows = [
        {"Processed_Pred": boundary_inputs["tagged_A"], "GT": "A"},
        {"Processed_Pred": boundary_inputs["tagged_yes"], "GT": "A"},
        {"Processed_Pred": boundary_inputs["plain_B"], "GT": "B"},
        {"Processed_Pred": boundary_inputs["missing_closing_tag"], "GT": "A"},
    ]
    nonempty_stdout = run_eval(namespace, evaluate, rows)
    empty_file_exception = None
    try:
        run_eval(namespace, evaluate, [])
    except ZeroDivisionError:
        empty_file_exception = "ZeroDivisionError"

    options = ["A. yes", "B. no"]
    prompt_data = read_source(args.prompt, "models/qwen2.5_vl.py")
    yes = trace_record(prompt_data, namespace, options, boundary_inputs["tagged_yes"])
    letter = trace_record(prompt_data, namespace, options, boundary_inputs["tagged_A"])
    empty = trace_record(prompt_data, namespace, [], boundary_inputs["tagged_yes"])
    assert yes["Question_Type"] == letter["Question_Type"] == "multi_choice"
    assert yes["Processed_Pred"] == "yes" and yes["eval_logs_stdout"].endswith(":0.0")
    assert letter["Processed_Pred"] == "A" and letter["eval_logs_stdout"].endswith(":1.0")
    assert empty["Question_Type"] == "exact_number" and empty["multi_choice"]

    result = {
        "prompt_sha256": PROMPT_SHA256,
        "synthetic_records": [yes, letter, empty],
        "upstream_file": "utils/eval.py",
        "upstream_sha256": hashlib.sha256(data).hexdigest(),
        "ast_nodes_executed": [
            "extract_number_from_answer_tag_mult_choice",
            "eval_multi_choice",
            "eval_multi_choice line 45 comparison expression",
            "eval_logs", "Qwen lines 68, 70-79, 119-120, 123-129, 136-139",
        ],
        "boundary_extractions": extracted,
        "comparison_results": comparisons,
        "eval_multi_choice_four_rows_stdout": nonempty_stdout,
        "empty_file_exception": empty_file_exception,
        "assertions": {
            "normal_tagged_A_is_correct": comparisons["normal_tagged_A_against_A"] is True,
            "yes_no_is_rejected_against_A": comparisons["compliant_yes_no_against_A"] is False,
            "plain_B_is_correct_against_lowercase_b": comparisons["plain_B_against_b"] is True,
            "four_row_accuracy_is_two_of_four": nonempty_stdout.endswith("0.5"),
            "empty_file_hits_zero_division": empty_file_exception == "ZeroDivisionError",
        },
    }
    if not all(result["assertions"].values()):
        raise SystemExit(json.dumps(result, ensure_ascii=False))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
