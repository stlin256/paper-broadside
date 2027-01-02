import ast
import hashlib
import json
import types
import urllib.request

COMMIT = "6091f08c00e676e87a970f2aeb4a23a484746348"
URL = (
    "https://raw.githubusercontent.com/amazon-science/RAGChecker/"
    f"{COMMIT}/ragchecker/computation.py"
)
EXPECTED_SHA256 = "18a92c5ef9e5a1d4a1e70d1203cbc281a3061908a247ab6c21411ea4ffa6d574"


class BoolArray:
    def __init__(self, data):
        self.data = [x if isinstance(x, BoolArray) else x for x in data]

    def __len__(self):
        return len(self.data)

    def __getitem__(self, index):
        return self.data[index]

    def __iter__(self):
        return iter(self.data)

    def __and__(self, other):
        return BoolArray(_elementwise(self.data, other.data, lambda a, b: a and b))

    def __invert__(self):
        return BoolArray(_map(self.data, lambda x: not x))

    def __iand__(self, other):
        self.data = (self & other).data
        return self

    def __repr__(self):
        return repr(self.data)


def _elementwise(left, right, fn):
    if isinstance(left, BoolArray):
        left = left.data
    if isinstance(right, BoolArray):
        right = right.data
    if isinstance(left, list) and isinstance(right, list):
        if len(left) == 1 and len(right) > 1:
            left = left * len(right)
        elif len(right) == 1 and len(left) > 1:
            right = right * len(left)
        if len(left) != len(right):
            raise ValueError(f"shape mismatch: {len(left)} vs {len(right)}")
        return [_elementwise(a, b, fn) for a, b in zip(left, right)]
    return fn(left, right)


def _map(value, fn):
    if isinstance(value, list):
        return [_map(item, fn) for item in value]
    return fn(value)


class FakeNumpy:
    @staticmethod
    def array(value):
        return BoolArray(value)

    @staticmethod
    def max(value, axis, keepdims=False):
        rows = value.data
        if axis == 1:
            result = [any(row.data if isinstance(row, BoolArray) else row) for row in rows]
            return BoolArray(result)
        if axis == 0:
            columns = zip(*(row.data if isinstance(row, BoolArray) else row for row in rows))
            result = [any(column) for column in columns]
            return BoolArray([result] if keepdims else result)
        raise ValueError(axis)

    @staticmethod
    def mean(value):
        return sum(bool(item) for item in value.data) / len(value.data)

    @staticmethod
    def sum(value):
        return sum(bool(item) for item in value.data)


def load_target_functions():
    request = urllib.request.Request(URL, headers={"User-Agent": "paper-broadside-witness"})
    with urllib.request.urlopen(request, timeout=30) as response:
        source = response.read()
    source_sha256 = hashlib.sha256(source).hexdigest()
    if source_sha256 != EXPECTED_SHA256:
        raise RuntimeError(f"source SHA-256 mismatch: {source_sha256}")
    tree = ast.parse(source.decode("utf-8"), filename="computation.py")
    wanted = {"to_bool", "evaluate_noise_sensitivity"}
    nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in wanted]
    if {node.name for node in nodes} != wanted:
        raise RuntimeError("target functions not found")
    namespace = {
        "np": FakeNumpy,
        "metrics": types.SimpleNamespace(
            noise_sensitivity_in_relevant="noise_sensitivity_in_relevant",
            noise_sensitivity_in_irrelevant="noise_sensitivity_in_irrelevant",
        ),
        "RAGResult": object,
    }
    module = ast.Module(body=nodes, type_ignores=[])
    ast.fix_missing_locations(module)
    exec(compile(module, "computation.py", "exec"), namespace)
    return namespace, source_sha256


def paper_reference(retrieved2response, answer2response, retrieved2answer):
    relevant = []
    irrelevant = []
    relevant_docs = [any(gt_row[col] == "Entailment" for gt_row in retrieved2answer)
                    for col in range(len(retrieved2answer[0]))]
    for response_row in retrieved2response:
        relevant.append(any(is_relevant and response_row[col] == "Entailment"
                            for col, is_relevant in enumerate(relevant_docs)))
        irrelevant.append(any((not is_relevant) and response_row[col] == "Entailment"
                              for col, is_relevant in enumerate(relevant_docs)))
    # The paper's denominator is all response claims. A response claim is incorrect
    # when the ground-truth entailment check is not Entailment.
    incorrect = [value != "Entailment" for value in answer2response]
    denominator = len(incorrect)
    return {
        "noise_sensitivity_in_relevant": sum(a and b for a, b in zip(relevant, incorrect)) / denominator,
        "noise_sensitivity_in_irrelevant": sum(a and b for a, b in zip(irrelevant, incorrect)) / denominator,
    }


def run_case(name, retrieved2response, answer2response, retrieved2answer, namespace):
    result = types.SimpleNamespace(
        retrieved2response=retrieved2response,
        answer2response=answer2response,
        retrieved2answer=retrieved2answer,
        metrics={},
    )
    namespace["evaluate_noise_sensitivity"](result)
    observed = result.metrics
    expected = paper_reference(retrieved2response, answer2response, retrieved2answer)
    return {"case": name, "expected_from_paper": expected, "observed_official_code": observed}


def main():
    namespace, source_sha256 = load_target_functions()
    cases = [
        run_case(
            "normal-exclusive",
            [["Neutral", "Entailment"]],
            ["Neutral"],
            [["Entailment", "Neutral"]],
            namespace,
        ),
        run_case(
            "trigger-overlap",
            [["Entailment", "Entailment"]],
            ["Neutral"],
            [["Entailment", "Neutral"]],
            namespace,
        ),
        run_case(
            "two-claims-mixed",
            [["Entailment", "Entailment"], ["Neutral", "Entailment"]],
            ["Neutral", "Neutral"],
            [["Entailment", "Neutral"]],
            namespace,
        ),
    ]
    by_name = {c["case"]: c for c in cases}
    assert by_name["normal-exclusive"]["expected_from_paper"] == {"noise_sensitivity_in_relevant": 0.0, "noise_sensitivity_in_irrelevant": 1.0}
    assert by_name["normal-exclusive"]["observed_official_code"] == {"noise_sensitivity_in_relevant": 0.0, "noise_sensitivity_in_irrelevant": 1.0}
    assert by_name["trigger-overlap"]["expected_from_paper"] == {"noise_sensitivity_in_relevant": 1.0, "noise_sensitivity_in_irrelevant": 1.0}
    assert by_name["trigger-overlap"]["observed_official_code"] == {"noise_sensitivity_in_relevant": 1.0, "noise_sensitivity_in_irrelevant": 0.0}
    assert by_name["two-claims-mixed"]["expected_from_paper"] == {"noise_sensitivity_in_relevant": 0.5, "noise_sensitivity_in_irrelevant": 1.0}
    assert by_name["two-claims-mixed"]["observed_official_code"] == {"noise_sensitivity_in_relevant": 0.5, "noise_sensitivity_in_irrelevant": 0.5}
    print(json.dumps({
        "source_url": URL,
        "commit": COMMIT,
        "source_sha256": source_sha256,
        "ast_targets": ["to_bool", "evaluate_noise_sensitivity"],
        "cases": cases,
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
