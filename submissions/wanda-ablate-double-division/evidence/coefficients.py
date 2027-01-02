"""Reveal per-example coefficients with a 128-by-128 identity input on CPU."""
import argparse
import csv
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wanda_source import check, copy_code, read_class


def measure(source, out):
    import torch
    torch.manual_seed(0)
    n = 128
    x = torch.eye(n, dtype=torch.float32).reshape(n, 1, n)
    schedules = [[1]*n, [2]*64, [1, 3, 4, 8, 16, 32, 64], [n]]
    layer = torch.nn.Linear(n, 1, bias=False)
    layer.weight.data.fill_(1)
    with tempfile.TemporaryDirectory() as folder, out.open("x", newline="") as fp:
        root = Path(folder)
        classes = []
        for v in (0, 1):
            tmp = root / str(v)
            print("implementation", v, copy_code(source, tmp, v))
            classes.append(read_class(tmp, "ablate", "AblateGPT"))
        classes.append(read_class(root / "0", "layerwrapper", "WrappedGPT"))
        writer = csv.writer(fp, lineterminator="\n")
        writer.writerow("schedule position batch size end original equal ordinary half_diag".split())
        with torch.no_grad():
            for group, chunks in enumerate(schedules):
                rows = []
                for make in classes:
                    m = make(layer)
                    end = 0
                    positions = []
                    for batch, count in enumerate(chunks, 1):
                        z = x[end:end + count].clone()
                        m.add_batch(z, layer(z))
                        end += count
                        positions.extend([(batch, count, end)]*count)
                    check(m.nsamples == end == n, "sample count")
                    rows.append(m.scaler_row.clone())
                    if len(rows) == 1:
                        h = m.H.clone()
                        check(torch.equal(h, h.diagonal().diag()), "expected diagonal")
                    elif len(rows) == 2:
                        check(torch.equal(h, m.H), "changed H")
                check(torch.equal(rows[1], rows[2]), "ordinary Wanda control")
                for i, pos in enumerate(positions):
                    writer.writerow([group, i+1, *pos, *(a[i].item() for a in rows),
                                     h[i, i].item()/2])
                print("schedule", group, "first/last", rows[0][0].item()/rows[0][-1].item())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    measure(args.source, args.out)
