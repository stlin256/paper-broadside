#!/usr/bin/env python3
"""Standard-library witness for the EvalPlus tolerance-state leak.

The script fetches one pinned upstream file, verifies its SHA-256, extracts the
real upstream functions with AST, and executes unsafe_execute with only small
local stand-ins for its runtime dependencies. It does not save upstream text.
"""
import ast
import contextlib
import hashlib
import io
import os
import tempfile
import urllib.request
from typing import Any, Dict, List, Optional, Tuple, Union

SOURCE_URL = "https://raw.githubusercontent.com/evalplus/evalplus/26d6d00bb1fd0fa37f39c99d5290da67891d1c5e/evalplus/eval/__init__.py"
EXPECTED_SHA256 = "3c833c39b842e33f251c83db4347e0a95191909f23b390c12d73ab29a28a4daf"


class Cell:
    def __init__(self, value):
        self.value = value


class NumpyStub:
    class ndarray:
        pass

    @staticmethod
    def allclose(actual, expected, rtol, atol):
        if isinstance(actual, (list, tuple)) and isinstance(expected, (list, tuple)):
            return len(actual) == len(expected) and all(
                NumpyStub.allclose(a, e, rtol=rtol, atol=atol)
                for a, e in zip(actual, expected)
            )
        return abs(actual - expected) <= atol + rtol * abs(expected)


@contextlib.contextmanager
def create_tempdir():
    with tempfile.TemporaryDirectory() as dirname:
        old = os.getcwd()
        os.chdir(dirname)
        try:
            yield dirname
        finally:
            os.chdir(old)


@contextlib.contextmanager
def swallow_io():
    stream = io.StringIO()
    with contextlib.redirect_stdout(stream), contextlib.redirect_stderr(stream):
        yield


@contextlib.contextmanager
def time_limit(_seconds):
    yield


def reliability_guard(maximum_memory_bytes=None):
    del maximum_memory_bytes


def query_maximum_memory_bytes():
    return None


def load_upstream_functions(source_text):
    tree = ast.parse(source_text, filename="__init__.py")
    wanted = {"is_floats", "unsafe_execute"}
    nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in wanted]
    assert {node.name for node in nodes} == wanted
    module = ast.Module(body=nodes, type_ignores=[])
    ast.fix_missing_locations(module)
    globals_dict = {
        "__builtins__": __builtins__,
        "Any": Any, "Dict": Dict, "List": List, "Optional": Optional,
        "Tuple": Tuple, "Union": Union,
        "np": NumpyStub,
        "create_tempdir": create_tempdir,
        "reliability_guard": reliability_guard,
        "swallow_io": swallow_io,
        "time_limit": time_limit,
        "query_maximum_memory_bytes": query_maximum_memory_bytes,
        "_SUCCESS": 0,
        "_FAILED": 1,
        "MBPP_OUTPUT_SET_EQ_TASKS": set(),
        "MBPP_OUTPUT_NOT_NONE_TASKS": set(),
        "_surface_Area": lambda *args: 0,
        "_digit_distance_nums": lambda *args: 0,
        "_poly": lambda *args: 0,
    }
    exec(compile(module, "<pinned-evalplus>", "exec"), globals_dict)
    return globals_dict["unsafe_execute"], {n.name: n.lineno for n in nodes}


def run_case(unsafe_execute, pairs, fast_check=False, error=50):
    inputs = [pair[0] for pair in pairs]
    expected = [pair[1] for pair in pairs]
    details = [False] * len(pairs)
    stat = Cell(3)
    progress = Cell(0)
    code = f"def f(x):\n    return 0.5 if x == 0 else {1_000_000_000 + error}\n"
    unsafe_execute(
        "generic",
        "f",
        code,
        inputs,
        expected,
        [1.0] * len(pairs),
        0,
        fast_check,
        stat,
        details,
        progress,
    )
    return {"details": details[:progress.value], "stat": stat.value, "progress": progress.value}


def main():
    with urllib.request.urlopen(SOURCE_URL, timeout=30) as response:
        source_bytes = response.read()
        status = response.status
    digest = hashlib.sha256(source_bytes).hexdigest()
    assert status == 200, status
    assert digest == EXPECTED_SHA256, (digest, EXPECTED_SHA256)
    unsafe_execute, lines = load_upstream_functions(source_bytes.decode("utf-8"))
    source_tree = ast.parse(source_bytes.decode("utf-8"))
    unsafe_node = next(n for n in source_tree.body if isinstance(n, ast.FunctionDef) and n.name == "unsafe_execute")
    leak_line = next(
        n.lineno
        for n in ast.walk(unsafe_node)
        if isinstance(n, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "atol" for t in n.targets)
    )

    pair_float = ((0,), 0.5)
    pair_int = ((1,), 1_000_000_000)

    single_int_control = run_case(unsafe_execute, [pair_int], fast_check=False)
    float_first = run_case(unsafe_execute, [pair_float, pair_int], fast_check=False)
    int_first = run_case(unsafe_execute, [pair_int, pair_float], fast_check=False)
    float_first_fast = run_case(unsafe_execute, [pair_float, pair_int], fast_check=True)
    int_first_fast = run_case(unsafe_execute, [pair_int, pair_float], fast_check=True)

    assert single_int_control["details"] == [False]
    assert float_first["details"] == [True, True] and float_first["stat"] == 0
    assert int_first["details"] == [False, True]
    assert float_first_fast["details"] == [True, True] and float_first_fast["stat"] == 0
    assert int_first_fast["details"] == [False] and int_first_fast["stat"] == 1

    print("HTTP_STATUS", status)
    print("SOURCE_SHA256", digest)
    print("FUNCTION_LINES", lines)
    print("ATOL_REBIND_LINE", leak_line)
    print("FLOAT_ARMS_ATOL", 1e-6)
    print("INTEGER_ERROR", 50)
    print("RTOL_SLACK", 1e-7 * 1_000_000_000)
    print("SINGLE_INT_CONTROL", single_int_control)
    print("FLOAT_FIRST_ORDER", float_first)
    print("INT_FIRST_ORDER", int_first)
    print("FLOAT_FIRST_FAST_CHECK", float_first_fast)
    print("INT_FIRST_FAST_CHECK", int_first_fast)
    for error in (100, 101):
        for fast in (False, True):
            first = run_case(unsafe_execute, [pair_float, pair_int], fast, error)
            reverse = run_case(unsafe_execute, [pair_int, pair_float], fast, error)
            assert first["details"] == [True, error == 100]
            assert reverse["details"] == ([False] if fast else [False, True])
            assert first["stat"] == int(fast and error == 101)
            assert reverse["stat"] == int(fast)
            print("BOUNDARY", error, "fast_check", fast, "float_first", first, "integer_first", reverse)
    print("Only executed inputs are listed. With fast_check off, stat=0 means completion, not all passed.")


if __name__ == "__main__":
    main()
