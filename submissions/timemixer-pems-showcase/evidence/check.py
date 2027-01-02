"""Read only pinned public inputs. Python 3.10+ standard library, no network.

python3 -I -B check.py iclr.pdf --out fresh_directory
Optional: append --source v1.tar.gz and/or --data directory_with_4_npz_files.
No checkpoint, external program, PDF scripting, pickle or code from the paper.
"""

import argparse
import array
import ast
import csv
import hashlib
import math
from pathlib import Path
import re
import statistics
import sys
import tarfile
import zipfile
import zlib


PUBLISHED = "fd2a9c6d4d589ee8ce35490252704f82522983cecff6dc314ad0d66d04c268b3"
PREPRINT = "a599b338e44af70d8e9c87be3c5417bde7864b2c92074e1346703f3e2b641e3d"
SOURCE = "897ada271324b746530dc5a2647bacc22cc63f77e3c6882bf103faa25e1f343c"
EDITIONS = {PUBLISHED: ("ICLR2024", [304, 305, 317, 318]),
            PREPRINT: ("arXiv_v1", [1147, 1148, 1149, 1150])}
DATASETS = ["PEMS03", "PEMS04", "PEMS07", "PEMS08"]
MODELS = ["TimeMixer", "SCINet", "TimesNet", "Crossformer",
          "Autoformer", "Scaleformer", "MTSMixer", "TSMixer"]
TOL = 0.001  # local y coordinates, not flow units or PDF page points


def verify(path, accepted, cap):
    if path.stat().st_size > cap:
        raise ValueError("Input too large: " + path.name)
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    if h.hexdigest() not in accepted:
        raise ValueError("Unexpected SHA-256: " + path.name)
    return h.hexdigest()


def content(pdf, obj, form=True):
    """Inflate one known, direct-length stream. All inputs are hash-pinned."""
    item = re.search(rb"(?m)^" + str(obj).encode() + rb" 0 obj\s*", pdf)
    assert item
    meta = pdf[item.end():item.end()+1900]
    start = re.search(rb"stream\r?\n", meta)
    assert start
    header = meta[:start.start()]
    assert b"endobj" not in header and b"/FlateDecode" in header
    assert not form or b"/Form" in header
    n = int(re.search(rb"/Length\s*(\d+)", header)[1])
    assert 0 < n < 3_000_000
    off = item.end() + start.end()
    reader = zlib.decompressobj()
    buf = reader.decompress(pdf[off:off+n], 3_500_000)
    assert reader.eof and not reader.unused_data
    return buf


def panels(buf):
    # Match the two legend colours, not the quality of any fit.
    pattern = (r"([\d.]+ [\d.]+ [\d.]+ [\d.]+) re W n 2 w 2 J 1 j /Cs1 CS "
               r"(0.1215686 0.4666667 0.7058824|1 0.4980392 0.05490196) SC q "
               r"([0-9. \-]+?) cm ([0-9. ml\-]+?) S")
    groups = {}
    for rect, color, mat, path in re.findall(pattern, " ".join(buf.decode("latin1").split())):
        xy = [(float(x), float(y)) for x, y in re.findall(r"([\d.]+) ([\d.]+) [ml]", path)]
        if len(xy) < 50:  # skip short legend strokes
            continue
        assert len(xy) == 108 and path.count(" m") == 1 and path.count(" l") == 107
        dx = (xy[-1][0] - xy[0][0]) / 107
        assert dx > 0 and all(abs((x - xy[0][0]) / dx - i) < 0.001 for i, (x, _) in enumerate(xy))
        # GroundTruth and Prediction must share the exact clip and transform.
        group = groups.setdefault((rect, mat), {})
        key = "blue" if color.startswith("0.") else "orange"
        assert key not in group
        group[key] = xy
    assert len(groups) == 8
    # Map the printed captions (a)-(h) spatially, top row first.
    ordered = sorted(groups, key=lambda k: -float(k[0].split()[1]))
    for j in (0, 4):
        band = ordered[j:j+4]
        ys = [float(k[0].split()[1]) for k in band]
        assert max(ys) - min(ys) < 8
        for key in sorted(band, key=lambda k: float(k[0].split()[0])):
            b, o = groups[key]["blue"], groups[key]["orange"]
            assert max(abs(x[0] - y[0]) for x, y in zip(b, o)) < 0.001
            assert max(abs(x[1] - y[1]) for x, y in zip(b[:96], o[:96])) < 0.001
            yield [y for _, y in b], [y for _, y in o]


def centered(y):
    # The two edges are padded WITHIN the 12 future observations.
    assert len(y) == 12
    return [(y[max(0, h-1)] + y[h] + y[min(h+1, 11)]) / 3 for h in range(12)]


def primary(fig, dataset, lines):
    rows = []
    for k, (blue, orange) in enumerate(lines):
        obs = orange[96:]
        target = centered(blue[96:])
        err = [abs(x - y) for x, y in zip(obs, target)]
        # Alternative alignment includes the current observation. Not causal.
        trailing = [sum(blue[i-2:i+1]) / 3 for i in range(96, 108)]
        row = dict(figure=fig, dataset=dataset, panel=chr(97+k), model=MODELS[k],
                   points=12, tol_local=TOL, centered_hits=sum(d <= TOL for d in err),
                   trailing_hits=sum(abs(x-y) <= TOL for x, y in zip(obs, trailing)),
                   min_abs_local=min(err), max_abs_local=max(err))
        row.update({f"abs_h{i:02d}": d for i, d in enumerate(err, 1)})
        rows.append(row)
        if fig == 15 and k == 0:
            print("15(a) local blue h1..3", blue[96:99], "orange h1..2", obs[:2])
    return rows


def check_source(path, streams):
    verify(path, {SOURCE}, 9_000_000)
    with tarfile.open(path, "r:*") as archive:
        def read(name):
            m = archive.getmember(name)
            assert m.isfile() and m.size < 1_000_000
            return archive.extractfile(m).read()

        tex = read("iclr2024_conference.tex").decode()
        for name, buf in zip(DATASETS, streams):
            f = "fig/show_case_" + name.lower() + "_new.pdf"
            line = next(i for i, s in enumerate(tex.splitlines(), 1)
                        if "includegraphics" in s and "{" + f + "}" in s)
            assert content(read(f), 3, form=False) == buf
            print("Same inflated stream:", f, "TeX line", line, hashlib.sha256(buf).hexdigest())


# Optional context. The PDF result above does not depend on traffic data.
FLOW = {
    "PEMS03": (26208, 358, 1, "34859517425eded66a0014db63de54b95d0428c38890741a1710ed4d3b043de8"),
    "PEMS04": (16992, 307, 3, "95a3c9b720fffdb85f0330d09bfab41b0b3cad0ca86c0d7d5f3accacb4ac999a"),
    "PEMS07": (28224, 883, 1, "a07887e610aa986276209bc9384d14ed7858fdcad1ded67f53dca19eb828600b"),
    "PEMS08": (17856, 170, 3, "e1d03ce74e9fb79149e6e7c37c680214822c4a285baa2f42278cacabcd25c075"),
}


def load_flow(folder, dataset):
    n, m, c, digest = FLOW[dataset]
    path = folder / (dataset + ".npz")
    verify(path, {digest}, 50_000_000)
    with zipfile.ZipFile(path) as z, z.open("data.npy") as f:
        assert f.read(8) == b"\x93NUMPY\x01\x00"
        size = int.from_bytes(f.read(2), "little")
        assert 0 < size < 1024
        meta = ast.literal_eval(f.read(size).decode("ascii").strip())
        assert meta == dict(descr="<f8", fortran_order=False, shape=(n, m, c))
        x = array.array("d")
        assert x.itemsize == 8
        count = n * m * c
        for i in range(0, count, 1 << 17):
            x.frombytes(f.read(8 * min(1 << 17, count - i)))
        assert len(x) == count and not f.read(1)
        if sys.byteorder != "little":
            x.byteswap()
    return n, m, x[::c] if c > 1 else x


def context(folder, dataset, lines):
    n, m, x = load_flow(folder, dataset)
    start = 4*n//5
    sample = x[start*m+m-1:(start+108)*m:m]  # first test window, final sensor
    y = sample[96:]
    assert len(y) == 12 and min(y) > 0
    rows = []
    for model, (blue, orange) in zip(MODELS, lines):
        # Fix the axis from the 96 historical pairs only. Check the held-out blue labels.
        slope, offset = statistics.linear_regression(blue[:96], sample[:96])
        assert slope > 0
        diff = [abs(slope*u + offset - v) for u, v in zip(blue, sample)]
        assert max(diff) < 0.0001
        pred = [slope*u + offset for u in orange[96:]]
        if dataset == "PEMS04" and model in ("TimeMixer", "SCINet"):
            print(dataset, model, "flow h1..3", list(y[:3]), "plot h1..2", pred[:2])
        err = [abs(u-v) for u, v in zip(pred, y)]
        ape = [100*d/v for d, v in zip(err, y)]
        rows.append(dict(dataset=dataset, model=model, sensor_zero_based=m-1,
                         history_start_zero_based=start, max_history_err=max(diff[:96]),
                         max_blue_holdout_err=max(diff[96:]), mae=sum(err)/12,
                         rmse=math.sqrt(sum(d*d for d in err)/12), mape_pct=sum(ape)/12,
                         max_ape_pct=max(ape), above_500_pct=sum(v > 500 for v in ape)))
    for row in rows:
        for stat in ("mae", "rmse", "mape_pct"):
            row["rank_" + stat] = 1 + sum(z[stat] < row[stat] for z in rows)

    # Counterfactual ONLY. Replace every forecast by a function of the labels.
    # Test stride 12, drop incomplete batches of 32. All sensors, including zeros.
    windows = ((n - start - 96 - 12 + 1) // 12 // 32) * 32
    total = 0.0
    for w in range(windows):
        base = (start + 96 + 12*w) * m
        for h in range(12):
            a, b, c = (base + s*m for s in (max(0, h-1), h, min(11, h+1)))
            total += sum(abs((x[a+j]+x[b+j]+x[c+j])/3 - x[b+j]) for j in range(m))
    assert math.isfinite(total)
    count = windows * 12 * m
    sim = dict(dataset=dataset, test_windows=windows, sensors=m, all_points=count,
               hypothetical_label_mean3_mae=total/count)
    return rows, sim


def write_csv(folder, name, rows):
    with (folder / name).open("x", encoding="utf-8", newline="") as out:
        w = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        for row in rows:
            w.writerow({k: f"{x:.9f}" if isinstance(x, float) else x for k, x in row.items()})


def main():
    if not __debug__:
        raise ValueError("Use Python without -O so the input checks are enabled.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--source", type=Path, help="arXiv:2405.14616v1 source tarball")
    parser.add_argument("--data", type=Path, help="folder with the four PEMS*.npz files")
    parser.add_argument("--out", type=Path, help="new directory for CSV output")
    args = parser.parse_args()
    edition, objects = EDITIONS[verify(args.pdf, EDITIONS, 8_000_000)]
    print(edition, objects)
    pdf = args.pdf.read_bytes()
    streams = [content(pdf, obj) for obj in objects]
    plots = [list(panels(buf)) for buf in streams]
    results = []
    for i, (name, lines) in enumerate(zip(DATASETS, plots), 14):
        results.extend(primary(i, name, lines))
    for is_tm in (True, False):
        z = [r for r in results if (r["model"] == "TimeMixer") == is_tm]
        print("TimeMixer" if is_tm else "Other panels", len(z)*12, "points, centered hits",
              sum(r["centered_hits"] for r in z), "trailing hits", sum(r["trailing_hits"] for r in z),
              "min/max residual", min(r["min_abs_local"] for r in z), max(r["max_abs_local"] for r in z))
    if args.out:
        args.out.mkdir()
        write_csv(args.out, "panels.csv", results)
    if args.source:
        check_source(args.source, streams)
    if args.data:
        scores, sims = [], []
        for name, lines in zip(DATASETS, plots):
            rows, sim = context(args.data, name, lines)
            scores.extend(rows)
            sims.append(sim)
            print(sim)
        print("Plot only: max APE (%)", max(r["max_ape_pct"] for r in scores),
              "count above 500%", sum(r["above_500_pct"] for r in scores))
        if args.out:
            write_csv(args.out, "windows.csv", scores)
            write_csv(args.out, "sensitivity.csv", sims)


if __name__ == "__main__":
    main()
