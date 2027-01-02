"""Run the ICLR archive and GitHub classes on identical synthetic inputs."""
import argparse
import csv
from hashlib import sha256
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wanda_source import check, copy_code, read_class

ZIP = "14868d688c1db5a0d17c964d7152dba73e169856c8793502d340e680de5c8cd5"
SRC = "07c26dc2957e33b6e904cc2c1cba9385000bed3779c7ba00db7be3af052feac9"


def stage(source, archive, tmp, version):
    git = tmp / ("git" + str(version))
    old = tmp / ("iclr" + str(version))
    copy_code(source, git, version)
    (old / "lib").mkdir(parents=True)
    with ZipFile(archive) as z:
        text = z.read("code/lib/ablate.py")
    check(sha256(text).hexdigest() == SRC, "conference file")
    ref = (source / "lib/ablate.py").read_bytes().splitlines(keepends=True)
    lines = text.splitlines(keepends=True)
    check(lines[:43] == ref[:43], "same original accumulator")
    if version:
        # Apply the exact same local change as for the GitHub class.
        lines[:43] = (git / "lib/ablate.py").read_bytes().splitlines(keepends=True)[:43]
    (old / "lib/ablate.py").write_bytes(b"".join(lines))
    return [read_class(root, "ablate", "AblateGPT") for root in (old, git)]


def encode(mask):
    return sum(int(x) << i for i, x in enumerate(mask.flatten().tolist()))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    cli.add_argument("archive", type=Path)
    cli.add_argument("out", type=Path)
    args = cli.parse_args()
    check(sha256(args.archive.read_bytes()).hexdigest() == ZIP, "ICLR supplement")
    import torch
    torch.manual_seed(0)
    with TemporaryDirectory() as tmp, args.out.open("x", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow("example edition version format batch width mask zeros x0 x1".split())
        for version in range(2):
            for edition, make in enumerate(stage(args.source, args.archive, Path(tmp), version)):
                for case in range(3):
                    if case < 2:
                        a, b = torch.tensor([[[2., 1.]], [[0., 5**.5]]]).split(1)
                        batches = (a, b) if case == 0 else (torch.cat([a, b]),)
                    else:
                        a = torch.tensor([4., 0, 5, 0, 6, 0, 7, 0])
                        b = torch.tensor([0., 4.25, 0, 5.25, 0, 6.25, 0, 7.25])
                        batches = [x.sqrt().diag().unsqueeze(0) for x in [a, b]]
                    width = batches[0].shape[-1]
                    for fmt, (n, m) in enumerate(((0, 0), (4, 8), (2, 4))):
                        if fmt and case < 2:
                            continue
                        layer = torch.nn.Linear(width, 1, bias=False)
                        layer.weight.data.fill_(1.)
                        obj = make(layer)
                        for x in batches:
                            obj.add_batch(x, layer(x))
                        x0, x1 = obj.scaler_row[:2].tolist()
                        mask = obj.get_wanda_mask(.5, n, m) if edition else obj.get_wanda_mask(.5)
                        prefix = [argparse.Namespace(prune_method="ablate_wanda_seq")] if edition else []
                        obj.fasterprune(*prefix, .5, mask=mask, prune_n=n, prune_m=m,
                                        percdamp=.01, blocksize=128)
                        check(torch.isfinite(layer.weight).all(), "finite result")
                        writer.writerow([case, edition, version, fmt, len(batches), width,
                                         encode(mask), encode(layer.weight == 0), x0, x1])
    print("checked both editions, 20 outcomes")


if __name__ == "__main__":
    main()
