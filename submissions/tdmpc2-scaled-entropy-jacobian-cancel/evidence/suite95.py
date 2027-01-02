"""Report the upstream PR's own CPU checks, including failures on unmodified main."""
from pathlib import Path
import argparse
import csv
from hashlib import sha256
import os
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_td import load_source, require

TEST = "8f327fac66ffa7b4cb24e510169b7bd5be540047a38051041d0cada987ebd1f8"
NAMES = (
    "test_scaled_entropy_matches_original_squashed_policy_objective",
    "test_scaled_entropy_retains_policy_mean_and_variance_gradients",
    "test_unscaled_entropy_and_action_mask_remain_unchanged",
)


class Results:
    def __init__(self):
        self.inputs, self.outcomes = {}, {}

    def pytest_collection_modifyitems(self, items):
        for item in items:
            p = item.callspec.params
            self.inputs[item.nodeid] = [NAMES.index(item.originalname), p["dtype"].itemsize * 8,
                                        int(p.get("time_batch", True)), p["action_dim"],
                                        int(p["multitask"])]

    def pytest_runtest_logreport(self, report):
        if report.when == "call":
            require(not report.skipped, "skipped")
            self.outcomes[report.nodeid] = int(report.passed)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "test", "out"):
        ap.add_argument(name, type=Path)
    ap.add_argument("--proposal", type=Path)
    arg = ap.parse_args()
    os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    import pytest
    require(sha256(arg.test.read_bytes()).hexdigest() == TEST, "test revision")
    load_source(arg.source.resolve(), arg.proposal)
    result = Results()
    status = pytest.main(["-q", "-p", "no:cacheprovider", "--noconftest",
                          "--tb=short", "-c", os.devnull, str(arg.test.resolve())],
                         plugins=[result])
    require(status in (0, 1) and len(result.outcomes) == len(result.inputs) == 32, "test execution")
    with arg.out.open("x", newline="") as out:
        wr = csv.writer(out, lineterminator="\n")
        wr.writerow("test bits time_batch dim multi passed".split())
        wr.writerows(sorted([*v, result.outcomes[k]] for k, v in result.inputs.items()))
    print("pytest status", int(status), "passed", sum(result.outcomes.values()), "of 32")
    return int(status)


if __name__ == "__main__":
    sys.exit(main())
