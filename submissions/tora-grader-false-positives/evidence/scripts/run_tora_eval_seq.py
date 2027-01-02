"""Sequential single-worker stand-in for the pebble ProcessPool used by ToRA's eval/evaluate.py.

Why: pebble's ProcessPool spawns cpu_count() workers, each importing numpy+sympy; on this
machine that exhausted the page file. This stand-in keeps evaluate.py byte-for-byte unchanged
and only swaps the concurrency layer: tasks run one at a time in ONE persistent worker process
that imports the original eval.grader; a task exceeding `timeout` seconds is killed, the worker
is restarted, and concurrent.futures.TimeoutError is raised exactly as evaluate.py expects
(it then records the sample as False, same as the original code path).

Usage: python -I run_tora_eval_seq.py <code_src_dir> <eval.evaluate args...>
"""
import json
import os
import queue
import subprocess
import sys
import threading
from concurrent.futures import TimeoutError as _TimeoutError

CODE_DIR = sys.argv[1]
WORKER_SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tora_worker.py")


class _Worker:
    def __init__(self):
        self.proc = subprocess.Popen(
            [sys.executable, "-I", WORKER_SCRIPT, CODE_DIR],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, encoding="utf-8", bufsize=1,
        )
        self.lines = queue.Queue()
        threading.Thread(target=self._pump, daemon=True).start()

    def _pump(self):
        for line in self.proc.stdout:
            self.lines.put(line)

    def call(self, param, timeout):
        self.proc.stdin.write(json.dumps({"pred": param[-2], "gt": param[-1]}) + "\n")
        self.proc.stdin.flush()
        try:
            line = self.lines.get(timeout=timeout)
        except queue.Empty:
            raise _TimeoutError(f"task exceeded {timeout}s")
        return json.loads(line)

    def kill(self):
        try:
            self.proc.kill()
        except Exception:
            pass


class _Future:
    def __init__(self, params, timeout):
        self.params, self.timeout = params, timeout

    def result(self):
        worker = _Worker()
        timeouts = 0
        try:
            for param in self.params:
                try:
                    res = worker.call(param, self.timeout)
                except _TimeoutError:
                    timeouts += 1
                    worker.kill()
                    worker = _Worker()
                    raise
                if not res.get("ok"):
                    raise RuntimeError(f"worker exception: {res.get('err')}")
                yield res["r"]
        finally:
            worker.kill()
            sys.stderr.write(f"[stand-in] timeouts={timeouts}\n")


class ProcessPool:
    def __init__(self, *args, **kwargs):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def map(self, fn, params, timeout=None):
        assert fn.__name__ == "math_equal_process", fn
        return _Future(list(params), timeout)


fake_pebble = type(sys)("pebble")
fake_pebble.ProcessPool = ProcessPool
sys.modules["pebble"] = fake_pebble

sys.path.insert(0, CODE_DIR)
sys.argv = ["eval.evaluate"] + sys.argv[2:]

if __name__ == "__main__":
    import runpy
    runpy.run_module("eval.evaluate", run_name="__main__", alter_sys=True)
