"""Combine only the six additional runs on reacher-easy, seed 3."""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from collect_td import rows, write, format_actor


def merge(base, out):
    out.mkdir(parents=True, exist_ok=False)
    files, digests = {}, []
    for rep in (1, 2, 3):
        for version in (0, 1):
            name = f"{rep}-{version}"
            folder = base / name
            if not (folder / "complete").exists():
                raise ValueError("incomplete " + name)
            more = (rep in (1, 3) and version == 0)
            for label, size in (("actor", 100), ("points", 6), ("episodes", 30),
                                ("nearest", 500), ("alternatives", 1500)):
                f = folder / (label + ".csv")
                if not more and label in ("nearest", "alternatives"):
                    if f.exists():
                        raise ValueError("unexpected branch")
                    continue
                header, *data = rows(f)
                include = [rep, version] if label in ("actor", "points", "episodes") else [rep]
                prefix = ["repeat", "version"][:len(include)]
                key = ("repeat_" if len(include) == 2 else "") + label
                table = files.setdefault(key, [prefix + header])
                if len(data) != size or table[0] != prefix + header:
                    raise ValueError(label)
                for row in data:
                    if label == "actor":
                        format_actor(header, row)
                    if label == "points":
                        row[-1] = format(float(row[-1]), ".16e")
                    table.append(include + row)
            for item in (folder / "stream.sha256").read_text().splitlines():
                digest, tag = item.split()
                digests.append(f"{digest}  {name}/{tag}")
    for key, table in files.items():
        write(out, key, table)
    (out / "repeat_states.sha256").write_text("\n".join(digests) + "\n", encoding="ascii")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repeats", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    merge(args.repeats, args.out)
