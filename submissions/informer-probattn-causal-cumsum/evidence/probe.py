"""Probe the pinned ProbAttention using one-dimensional constant values on CPU."""
import argparse
import csv
import math
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from train import stage

# (mask, force final index only, length, factor)
GRID = [(0, 1, 4, 5), (1, 1, 4, 5), (1, 0, 4, 5), (0, 0, 72, 3),
        (1, 0, 72, 3), (1, 0, 72, 5), (1, 0, 96, 5), (1, 0, 336, 5),
        (1, 0, 504, 5), (1, 0, 1056, 5)]


def evaluate(args):
    import torch
    torch.set_num_threads(1)
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        digest = stage(args.source.resolve(), root, args.arm)
        print("arm", args.arm, digest)
        sys.path.insert(0, str(root))
        from models.attn import ProbAttention
        assert Path(sys.modules["models.attn"].__file__).resolve() == root / "models/attn.py"
        with args.dest.open("x", encoding="ascii", newline="") as f, torch.no_grad():
            w = csv.writer(f, lineterminator="\n")
            for case, (masked, manual, size, factor) in enumerate(GRID, 1):
                block = ProbAttention(mask_flag=bool(masked), factor=factor).eval()
                q = torch.zeros(1, size, 1, 1)
                value = torch.ones_like(q)
                if manual:
                    indices = torch.tensor([[[size - 1]]])
                    v = value.transpose(1, 2)
                    ctx = block._get_initial_context(v, size)
                    scores = torch.zeros(1, 1, 1, size)
                    y, _ = block._update_context(ctx, v, scores, indices, size, None)
                else:
                    # Observe the actual selected IDs without inferring them from the output.
                    indices_seen = []
                    def on_return(code, offset, result):
                        indices_seen.append(result[1].clone())
                    mon = sys.monitoring
                    event = mon.events.PY_RETURN
                    target = block._prob_QK.__code__
                    mon.use_tool_id(4, "read top indices")
                    mon.register_callback(4, event, on_return)
                    mon.set_local_events(4, target, event)
                    try:
                        torch.manual_seed(0)
                        y, _ = block(q, q, value, None)
                    finally:
                        mon.set_local_events(4, target, 0)
                        mon.register_callback(4, event, None)
                        mon.free_tool_id(4)
                    indices, = indices_seen
                selected = set(indices.flatten().tolist())
                expected = 1 if manual else min(size, factor * math.ceil(math.log(size)))
                assert len(selected) == expected
                values = y.reshape(size).tolist()
                for i, number in enumerate(values):
                    w.writerow([case, masked, manual, size, factor, i, int(i in selected), number])
                print(case, "exact", expected, "fallback", size-expected, "range",
                      min(values), max(values))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("dest", type=Path)
    p.add_argument("--arm", type=int, choices=(0, 1))
    args = p.parse_args()
    assert __debug__
    if args.arm is not None:
        evaluate(args)
        return
    with tempfile.TemporaryDirectory() as temp:
        data = []
        for arm in (0, 1):
            path = Path(temp) / str(arm)
            subprocess.run([sys.executable, "-IB", str(Path(__file__).resolve()), str(args.source),
                            str(path), "--arm", str(arm)], check=True)
            data.append(list(csv.reader(path.read_text().splitlines())))
        with args.dest.open("x", encoding="ascii", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow("case mask manual length factor index selected sum mean".split())
            for left, right in zip(*data, strict=True):
                assert left[:-1] == right[:-1]
                w.writerow([*left, right[-1]])


if __name__ == "__main__":
    main()
