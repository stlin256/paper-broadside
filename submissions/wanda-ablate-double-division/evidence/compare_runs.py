"""Audit interruptions and extra repetitions without counting them as additional cells."""
from pathlib import Path
from hashlib import sha256
import argparse
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from collect_wanda import rows, hashes, check, write, by_matrix


def interruption(log, kind):
    # Keep only numeric diagnostics. Local console output can contain private paths.
    if kind == 2:
        check(log is None, "completed run")
        return 0, 0
    check(log is not None, "supply --failure with the trial ID and console log")
    text = Path(log).read_text(encoding="utf-8")
    if kind == 3:
        check('run_wanda.py", line 176' in text and "ValueError: cross entropy" in text,
              "score interruption")
        return 176, 0
    line, = re.findall(r'lib/ablate\.py", line (98|100), in fasterprune', text)
    order, = re.findall(r'leading minor of order ([0-9]+) is not positive-definite', text)
    check("linalg.cholesky" in text and int(order) > 0, "Cholesky interruption")
    return int(line), int(order)


def compare(base, out, attempts, cells, failures):
    out.mkdir(parents=True, exist_ok=False)
    ids = {int(x["cell"]): [int(x[k]) for k in ("model", "method", "format", "order")]
           for x in rows(cells)}
    logs = {int(key): f for key, f in failures}
    check(len(logs) == len(failures), "unique trial IDs")
    overlap, cross = [], []
    inventory, events, grams, blocks, results, book = [], [], [], [], [], []
    for number, (cell, variant, path) in enumerate(attempts):
        cell, variant, path = int(cell), int(variant), Path(path)
        m, r, s, q = ids[cell]
        ref = base / f"{m}-{r}-{s}-{variant}-{q}"
        check((ref / "complete").is_file() and not ref.samefile(path), "reference")
        complete = (path / "complete").is_file()
        observed = (path / "layers.csv").is_file()
        kind = 2 if complete else int(observed)
        if not complete and rows(path / "blocks.csv"):
            # A later replay stopped in evaluation. Keep all completed readings.
            kind = 3
        check(variant in (0, 1) and (not complete or observed), "attempt type")
        check((ref / "code/lib/ablate.py").read_bytes() ==
              (path / "code/lib/ablate.py").read_bytes(), "code")
        names = ["streams.sha256", "blocks.csv", "score.csv", "matrices.csv"]
        if observed:
            names += ["layers.csv", "grams.csv"]
        for side, folder in enumerate((path, ref)):
            for name in names:
                h = sha256((folder / name).read_bytes()).hexdigest()
                book.append(f"{h}  {number}/{side}/{name}")
        raw, other = [hashes(p / "streams.sha256") for p in (path, ref)]
        check(list(raw) == list(other)[:len(raw)], "event order")
        if complete:
            check(len(raw) == len(other), "complete streams")
        for i in range(128):
            check(raw[f"cal-{i}"] == other[f"cal-{i}"], "window")
        diff = 0
        for tag, value in raw.items():
            if value != other[tag]:
                diff += 1
                for side, digest in enumerate((value, other[tag])):
                    book.append(f"{digest}  {number}/{side}/diff/{tag}")
        num = len(rows(path / "matrices.csv"))
        depth = 32 if m in (1, 3) else 22
        if r != 4:
            for values in by_matrix((path, ref), (raw, other), r, depth, overlap=True):
                overlap.append([number, *values])
            if complete:
                peer = base / f"{m}-{r}-{s}-{1-variant}-{q}"
                check((peer / "complete").is_file(), "opposite rule")
                hs = hashes(peer / "streams.sha256")
                for tag in [f"cal-{j}" for j in range(128)] + ["test", "validation"]:
                    check(raw[tag] == hs[tag], "same data")
                for values in by_matrix((path, peer), (raw, hs), r, depth, overlap=True):
                    cross.append([number, values[0], values[5], values[8]])
        if kind < 2:
            for name in ("score.csv", "blocks.csv"):
                check((ref / name).read_bytes().startswith((path / name).read_bytes()), name)
        ne = ng = nl = nh = 0
        if observed:
            for name, keys, dest in (("layers", "layer call", events), ("grams", "id", grams)):
                x, y = [rows(root / (name + ".csv")) for root in (path, ref)]
                check(len(x) <= len(y), "record count")
                if name == "layers":
                    nl = len(x)
                else:
                    nh = len(x)
                for a, b in zip(x, y):
                    columns = keys.split()
                    check(all(a[k] == b[k] for k in columns), "same event")
                    if a == b:
                        continue
                    if name == "layers":
                        ne += 1
                    else:
                        ng += 1
                    dest.append([number, *[a[k] for k in columns],
                                 *[row[k] or -1 for row in (a, b) for k in row if k not in columns]])
        for name, dest in (("blocks", blocks), ("score", results)):
            x = rows(path / (name + ".csv"))
            if kind != 3:
                check(bool(x) == complete, "completed scores only")
            elif name == "score":
                check(len(x) < 2, "partial replay")
            else:
                peer = rows(ref / "blocks.csv")
                check(0 < len(x) < len(peer), "partial block count")
                for a, b in zip(x, peer):
                    check(all(a[t] == b[t] for t in ("split", "block", "targets")), "prefix")
            dest.extend([number, *row.values()] for row in x)
        line, minor = interruption(logs.pop(number, None), kind)
        inventory.append([number, cell, variant, kind, num, nl, nh, len(raw), diff, ne, ng,
                          line, minor])
        print("attempt", *inventory[-1])
    check(not logs, "unknown trial ID")
    for row in grams:
        # Preserve binary values with 17 significant digits and a common exponent format.
        for col in (4, 7):
            val = float(row[col])
            row[col] = format(val, ".16e")
            check(float(row[col]) == val, "round trip")
    write(out, "overlap", "trial matrix rows cols z0 z1 xor m0 m1 mask_xor "
          "error0 error1 same_H same_scale same_output", overlap)
    write(out, "cross_repeats", "trial matrix xor mask_xor", cross)
    write(out, "attempts", "trial cell version kind matrices layers grams streams diff "
          "layer_diff gram_diff failed_line minor", inventory)
    write(out, "layers_changed", "trial layer call peak bad peer_peak peer_bad", events)
    write(out, "grams_changed", "trial matrix inputs entries diag0 peer_inputs peer_entries "
          "peer_diag0", grams)
    write(out, "repeat_blocks", "trial split block targets ce ce32", blocks)
    write(out, "repeat_scores", "trial split tokens blocks ignored ppl params zeros", results)
    (out / "attempts.sha256").write_text("\n".join(book)+"\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("base", type=Path)
    cli.add_argument("out", type=Path)
    cli.add_argument("--cells", type=Path, default=HERE / "cells.csv")
    cli.add_argument("--attempt", nargs=3, action="append", required=True,
                     metavar=("CELL", "VERSION", "FOLDER"))
    cli.add_argument("--failure", nargs=2, action="append", default=[],
                     metavar=("TRIAL", "CONSOLE"))
    opts = cli.parse_args()
    compare(opts.base, opts.out, opts.attempt, opts.cells, opts.failure)
