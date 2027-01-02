"""Execute both upstream classes and the one-site ablation, including grouped inputs."""
import argparse
import csv
from math import sqrt
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wanda_source import check, copy_code, read_class


def cases():
    a, b, c = [[2, 1]], [[0, sqrt(5)]], [[1, 2]]
    yield [[a], [a]]
    yield [[a], [b]]
    yield [[b], [a]]
    yield [[a, b]]
    yield [[a, b], [c]]
    yield [[a], [b, c]]
    yield [[a + b, c + a], [b + c]]
    yield [[a, b, c], [b, c], [a]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    import torch
    torch.manual_seed(0)
    with tempfile.TemporaryDirectory() as tmp, args.out.open("x", newline="") as stream:
        root = Path(tmp)
        classes = []
        for v in (0, 1):
            location = root / str(v)
            print("implementation", v, copy_code(args.source, location, v))
            classes.append(read_class(location, "ablate", "AblateGPT"))
            if not v:
                wrapped = read_class(location, "layerwrapper", "WrappedGPT")
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow("case batch size tokens n impl x0 x1 h00 h01 h11 removed".split())
        for case, batches in enumerate(cases(), 1):
            layer = torch.nn.Linear(2, 1, bias=False)
            layer.weight.data.fill_(1)
            orig, fixed = [make(layer) for make in classes]
            ref = wrapped(layer)
            for i, batch in enumerate(batches, 1):
                x = torch.tensor(batch, dtype=torch.float32)
                for obj in (orig, ref, fixed):
                    obj.add_batch(x, layer(x))
                check(torch.equal(orig.H, fixed.H), "H changed")
                check(torch.equal(ref.scaler_row, fixed.scaler_row), "equal control")
                for version, obj in enumerate((orig, fixed, ref)):
                    if version < 2:
                        mask = obj.get_wanda_mask(0.5, 0, 0)
                        removed = mask[0].nonzero().item()
                        hess = [obj.H[j, k].item() for j, k in ((0, 0), (0, 1), (1, 1))]
                    else:
                        removed = int(obj.scaler_row.argmin())
                        hess = [""] * 3
                    writer.writerow([case, i, len(x), x.shape[1], obj.nsamples, version,
                                     *obj.scaler_row.tolist(), *hess, removed])
    print("tested 8 input schedules, both accumulators and equal control")


if __name__ == "__main__":
    main()
