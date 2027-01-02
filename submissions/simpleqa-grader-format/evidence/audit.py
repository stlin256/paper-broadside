#!/usr/bin/env python3
"""Runtime check of SimpleQA's grader-response parser at a pinned commit.

Downloads openai/simple-evals/simpleqa_eval.py at commit
652c89d0ca9df547706735883097e9537d40dc47, verifies its SHA-256, loads the
original module with lightweight stubs for its unrelated imports, and calls the
real SimpleQAEval.grade_sample and SimpleQAEval.__call__ methods with a fake
grader that returns controlled strings. No model or API call is made.

Only the Python standard library is required.
"""

from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import sys
import tempfile
import types
import urllib.request
from pathlib import Path

COMMIT = "652c89d0ca9df547706735883097e9537d40dc47"
URL = f"https://raw.githubusercontent.com/openai/simple-evals/{COMMIT}/simpleqa_eval.py"
SHA256 = "d61a8f97132b29f6fe5d264dd9d619407ea14421525827fabd4cc21162e35c29"

CASES = [
    ("A", "A", "A"),
    ("B", "B", "B"),
    ("C", "C", "C"),
    ("CORRECT", "C", "A"),
    ("INCORRECT", "C", "B"),
    ("NOT ATTEMPTED", "A", "C"),
    ("Answer: B", "A", "B"),
    ("correct", "C", "A"),
]


class FakeGrader:
    def __init__(self, response):
        self.response = response

    def _pack_message(self, content, role):
        return {"content": content, "role": role}

    def __call__(self, messages):
        return types.SimpleNamespace(response_text=self.response)


def load_original(path: Path):
    """Load original simpleqa_eval.py with stubs for unrelated imports."""
    pkg = types.ModuleType("simpleqa_under_test")
    pkg.__path__ = [str(path.parent)]
    sys.modules[pkg.__name__] = pkg

    stub_pandas = types.ModuleType("pandas")
    sys.modules["pandas"] = stub_pandas

    class Template:
        def render(self, **kwargs):
            return "rendered"

    class JinjaEnv:
        def from_string(self, _text):
            return Template()

    common = types.ModuleType("simpleqa_under_test.common")
    common.HTML_JINJA = "placeholder"
    common.jinja_env = JinjaEnv()

    def map_with_progress(fn, examples):
        return [fn(example) for example in examples]

    def aggregate_results(results):
        return [result.metrics for result in results]

    common.map_with_progress = map_with_progress
    common.aggregate_results = aggregate_results
    sys.modules[common.__name__] = common

    class Eval:
        pass

    class SamplerBase:
        pass

    class EvalResult:
        pass

    class SingleEvalResult:
        def __init__(self, html=None, score=None, convo=None, metrics=None):
            self.html = html
            self.score = score
            self.convo = convo
            self.metrics = metrics

    st_types = types.ModuleType("simpleqa_under_test.types")
    st_types.Eval = Eval
    st_types.SamplerBase = SamplerBase
    st_types.EvalResult = EvalResult
    st_types.SingleEvalResult = SingleEvalResult
    sys.modules[st_types.__name__] = st_types

    spec = importlib.util.spec_from_file_location(
        "simpleqa_under_test.simpleqa_eval", path
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def main() -> None:
    with urllib.request.urlopen(URL, timeout=60) as response:
        source_bytes = response.read()
    actual_sha = hashlib.sha256(source_bytes).hexdigest()
    if actual_sha != SHA256:
        raise SystemExit(f"SHA-256 mismatch: {actual_sha} != {SHA256}")
    source = source_bytes.decode("utf-8")
    lines = source.splitlines()

    with tempfile.TemporaryDirectory(prefix="simpleqa-audit-") as tmp:
        path = Path(tmp) / "simpleqa_eval.py"
        path.write_bytes(source_bytes)
        mod = load_original(path)

    prompt = mod.GRADER_TEMPLATE
    prompt_checks = {
        "word_instruction_present": "Simply reply with either CORRECT, INCORRECT, NOT ATTEMPTED." in prompt,
        "letter_instruction_present": 'Just return the letters "A", "B", or "C", with no text around it.' in prompt,
        "letters_A_B_C_present": "A: CORRECT" in prompt and "B: INCORRECT" in prompt and "C: NOT_ATTEMPTED" in prompt,
    }

    grade_cases = {}
    for response_text, expected_observed, expected_label in CASES:
        ev = mod.SimpleQAEval.__new__(mod.SimpleQAEval)
        ev.grader_model = FakeGrader(response_text)
        observed = ev.grade_sample("Q?", "gold", "prediction")
        grade_cases[response_text] = {
            "grade_sample_return": observed,
            "expected_return_if_obeying_letter_format": expected_label,
            "matches_expected_letter": observed == expected_label,
            "expected_observed_from_regex": expected_observed,
        }
        if observed != expected_observed:
            raise SystemExit(f"Unexpected parser output for {response_text!r}: {observed}")

    # Exercise the original __call__ path and its A/B/C -> metrics mapping.
    call_cases = {}
    for response_text in ("CORRECT", "INCORRECT", "NOT ATTEMPTED", "A", "B", "C"):
        ev = mod.SimpleQAEval.__new__(mod.SimpleQAEval)
        ev.examples = [{"problem": "Q?", "answer": "gold"}]
        ev.grader_model = FakeGrader(response_text)

        class FakeSampler:
            def _pack_message(self, content, role):
                return {"content": content, "role": role}

            def __call__(self, messages):
                return types.SimpleNamespace(
                    response_text="model answer",
                    actual_queried_message_list=messages,
                )

        with contextlib.redirect_stdout(io.StringIO()):
            metrics = ev(FakeSampler())
        call_cases[response_text] = metrics[0]

    line_checks = {
        "line_125_126_regex_and_default": [
            lines[124].strip(),
            lines[125].strip(),
        ],
        "line_139_141_mapping": [
            lines[138].strip(),
            lines[139].strip(),
            lines[140].strip(),
        ],
    }
    if not (
        line_checks["line_125_126_regex_and_default"]
        == [
            'match = re.search(r"(A|B|C)", grading_response)',
            'return match.group(0) if match else "C"  # Default to "NOT_ATTEMPTED" if no match',
        ]
        and line_checks["line_139_141_mapping"]
        == [
            "is_correct = grade_letter == \"A\"",
            "is_incorrect = grade_letter == \"B\"",
            "is_not_attempted = grade_letter == \"C\"",
        ]
    ):
        raise SystemExit("Pinned line assertions changed; inspect source")

    out = {
        "commit": COMMIT,
        "url": URL,
        "sha256": actual_sha,
        "prompt_checks": prompt_checks,
        "grade_sample_cases": grade_cases,
        "call_metrics_cases": call_cases,
        "line_checks": line_checks,
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))

    expected_call = {
        "A": {"is_correct": True, "is_incorrect": False, "is_not_attempted": False},
        "B": {"is_correct": False, "is_incorrect": True, "is_not_attempted": False},
        "C": {"is_correct": False, "is_incorrect": False, "is_not_attempted": True},
        "CORRECT": {"is_correct": False, "is_incorrect": False, "is_not_attempted": True},
        "INCORRECT": {"is_correct": False, "is_incorrect": False, "is_not_attempted": True},
        "NOT ATTEMPTED": {"is_correct": True, "is_incorrect": False, "is_not_attempted": False},
    }
    if not (
        all(prompt_checks.values())
        and all(v["matches_expected_letter"] for k, v in grade_cases.items() if k in ("A", "B", "C"))
        and not any(v["matches_expected_letter"] for k, v in grade_cases.items() if k not in ("A", "B", "C"))
        and call_cases == expected_call
    ):
        raise SystemExit("Unexpected result; see JSON above")


if __name__ == "__main__":
    main()
