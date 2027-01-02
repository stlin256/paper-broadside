"""Inspect a fixed Minari HDF5 snapshot without importing MiniGrid or audit.py."""
import csv
import hashlib
import sys
from collections import Counter
from pathlib import Path

import h5py
import numpy as np

SHA256 = "21ee9d7c2a412d5bcb5dd62adb8d0505bf41b67659c519b21c37bfad09a5fcc3"
COLORS = ("red", "green", "blue", "purple", "yellow", "grey")
DOOR, OPEN, EAST_X = 4, 0, 14


def main(path):
    with path.open("rb") as fh:
        assert hashlib.file_digest(fh, "sha256").hexdigest() == SHA256
    stats = {name: Counter() for name in COLORS}
    seeds = set()
    with h5py.File(path, "r") as data:
        assert len(data) == 1000
        for i in range(len(data)):
            ep = data[f"episode_{i}"]
            seeds.add(int(ep.attrs["seed"]))
            frames = ep["observations/image"][:]
            texts = ep["observations/mission"].asstr()[:]
            rewards, ends = ep["rewards"][:], ep["terminations"][:]
            assert frames.shape == (len(rewards) + 1, 22, 22, 3)
            assert len(texts) == len(frames) and np.all(texts == texts[0])
            assert not ep["truncations"][:].any()
            assert ends[-1] and not ends[:-1].any()
            assert np.array_equal(ends, rewards > 0)
            # Predict solely from an open door at x=14. Exclude the reset frame.
            east = frames[1:, EAST_X, :, :]
            pred = ((east[:, :, 0] == DOOR) & (east[:, :, 2] == OPEN)).any(axis=1)
            # Audit the target independently from the starting image and text.
            start = frames[0]
            x, y = np.where(start[:, :, 0] == DOOR)
            assert len(x) == 4 and len(set(start[x, y, 1])) == 4
            assert (x == EAST_X).sum() == 1
            goal = texts[0].split()[2]
            assert texts[0] == f"open the {goal} door"
            match = start[x, y, 1] == COLORS.index(goal)
            stats[goal].update(
                episodes=1,
                target_east=int(x[match].item() == EAST_X),
                steps=len(rewards),
                terminal_pred_open=int(pred[-1]),
                nonterminal_pred_open=int(pred[:-1].sum()),
                mismatches=int((pred != ends).sum()),
            )
    print("distinct seeds", len(seeds), "overlap with 0..499", len(seeds & set(range(500))),
          file=sys.stderr)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    keys = list(stats[COLORS[0]])
    writer.writerow(["mission_color", *keys])
    for color, counts in stats.items():
        writer.writerow([color, *[counts[k] for k in keys]])


if __name__ == "__main__":
    main(Path(sys.argv[1]))
