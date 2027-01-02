"""Persistent worker: imports the original eval.grader from the pinned ToRA commit and answers
one {pred, gt} pair per stdin line with {"ok": true, "r": bool(math_equal(pred, gt))}."""
import json
import sys

sys.path.insert(0, sys.argv[1])
from eval.grader import math_equal_process  # noqa: E402

for line in sys.stdin:
    try:
        p = json.loads(line)
        r = math_equal_process([None, p["pred"], p["gt"]])
        res = {"ok": True, "r": bool(r)}
    except BaseException as e:  # reported to the driver, never printed to stdout
        res = {"ok": False, "err": repr(e)}
    sys.stdout.write(json.dumps(res) + "\n")
    sys.stdout.flush()
