"""Export the post hoc factor swap separately from the original short comparison."""
import argparse
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tables import digest, errors, history, reference, save


def export(data, original, runs, logs, out):
    out.mkdir(parents=True, exist_ok=False)
    summary, curves, hashes, variables = [], [], {}, []
    for station, factor in ((1, 5), (2, 3)):
        expected = reference(data, station, 24)
        assert expected.shape == (2848, 24, 7)
        for seed in range(5):
            pair = []
            for arm in (0, 1):
                key = (station, factor, seed, arm)
                label = f"{station}-{seed}-{arm}"
                home = runs / label
                previous = json.loads((original / label / "run.json").read_bytes())
                desc = json.loads((home / "run.json").read_bytes())
                assert [desc[k] for k in ("dataset", "factor", "seed", "arm")] == list(key)
                for k in ("dataset", "seed", "arm", "initial", "first_batch", "true",
                          "attn", "gpu", "torch", "python", "numpy", "pandas"):
                    assert desc[k] == previous[k], (key, k)
                run, = (home / "results").iterdir()
                assert f"_atprob_fc{factor}_" in run.name
                model, = (home / "checkpoints").glob("*/checkpoint.pth")
                log = logs / f"train-{label}.txt"
                best, trace = history(log, key, 267, 8569, 2857)
                curves.extend(trace)
                metrics, windows, variables_one, _, checked = errors(run, expected)
                variables.extend([*key, k+1, *v] for k, v in enumerate(variables_one))
                assert all(desc[k] == v for k, v in checked.items())
                reported, = re.findall(r"^mse:([0-9.e+-]+), mae:([0-9.e+-]+)$",
                                       log.read_text(), re.M)
                assert tuple(map(float, reported)) == metrics
                for k in ("attn", "initial", "first_batch", "true", "pred", "metrics",
                          "cpu_rng_final", "gpu_rng_final"):
                    if k in desc:
                        hashes[label + "/" + k] = desc[k]
                hashes[label + "/checkpoint"] = digest(model)
                summary.append((*key, len(trace), best, len(trace)*267, len(windows), *metrics))
                pair.append(windows)
            save(out, f"factor-{station}-{seed}.csv", "seed window mse0 mae0 mse1 mae1",
                 ([seed, index, *a, *b] for index, (a, b) in enumerate(zip(*pair, strict=True))))
    save(out, "factor-variables.csv", "station factor seed arm variable mse mae", variables)
    save(out, "factor-seeds.csv", "station factor seed arm epochs selected steps windows mse mae", summary)
    save(out, "factor-history.csv", "station factor seed arm epoch batches train val test", curves)
    with (out / "factor-sha256.txt").open("x", encoding="ascii") as f:
        for key, val in sorted(hashes.items()):
            assert re.fullmatch(r"[0-9a-f]{64}", val)
            f.write(f"{val}  {key}\n")
    print("factor swap", len(summary), "training runs", len(curves), "epochs", 267*len(curves),
          "updates", 2*5*2848, "paired windows")


if __name__ == "__main__":
    assert __debug__
    parser = argparse.ArgumentParser(description=__doc__)
    for label in ("data", "original", "runs", "logs", "out"):
        parser.add_argument(label, type=Path)
    export(**vars(parser.parse_args()))
