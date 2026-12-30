"""Prepare the two ALOHA-AgileX clean sets. Requires NumPy and h5py.

Run python prepare.py PATH to download from the pinned Hugging Face revision,
or append --offline VERTICAL.zip HORIZONTAL.zip objects.zip embodiments.zip.
Keep SHA256SUMS beside this file. No executable pickle data is loaded.
"""
import argparse
import hashlib
import io
import json
import pickletools
import tempfile
import time
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import h5py
import numpy as np

REV = "3dc3b798668feb99ac61cc9086d84cbcc3d79186"
URL = "https://huggingface.co/datasets/TianxingChen/RoboTwin2.0/resolve/" + REV + "/"
TASKS = ("shake_bottle", "shake_bottle_horizontally")
PACK = "aloha-agilex_clean_50"
NAMES = [f"dataset/{t}/{PACK}.zip" for t in TASKS] + ["objects.zip", "embodiments.zip"]
SIZES = (427689943, 483114791, 3737778549, 219847741)
# Half-open byte ranges covering the required asset members and central directories.
SPANS = {
    "objects.zip": [(3729, 2618861), (3736521413, SIZES[2])],
    "embodiments.zip": [(6504, 39970), (152290350, 152303593), (156445416, 156466336),
                         (188269870, 188626160), (195828995, 196142007),
                         (199434461, 200215723), (219784882, SIZES[3])],
}
HASHES = {k: h for h, k in (line.split() for line in
          Path(__file__).with_name("SHA256SUMS").read_text().splitlines())}


def download(name, size, path):
    def chunk(interval):
        a, b = interval
        req = urllib.request.Request(URL + name, headers={"Range": f"bytes={a}-{b-1}"})
        for attempt in range(4):
            try:
                with urllib.request.urlopen(req, timeout=120) as res:
                    if res.headers.get("Content-Range") != f"bytes {a}-{b-1}/{size}":
                        raise OSError("HTTP range not honored. Try --offline with local ZIPs.")
                    data = res.read(b - a + 1)
                    if len(data) != b - a:
                        raise OSError("Incomplete range")
                break
            except OSError:
                if attempt == 3:
                    raise
                time.sleep(2 ** attempt)
        with path.open("r+b") as f:
            f.seek(a)
            f.write(data)

    step = 16_000_000
    spans = SPANS.get(name, [(s, min(size, s + step)) for s in range(0, size, step)])
    path.touch()
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(chunk, spans))


def checked(digest, key):
    if digest != HASHES[key]:
        raise ValueError("SHA-256 mismatch for " + key)


def plans(raw, arm, count):
    # The pinned files encode each position/velocity pair as two consecutive
    # C-order little-endian float32 BINBYTES blocks. Only inspect opcodes.
    ops = list(pickletools.genops(raw))
    words = [v for op, v, _ in ops if "UNICODE" in op.name]
    if not {"f4", "<"} <= set(words) or words.index("position") >= words.index("velocity"):
        raise ValueError("Unexpected plan encoding")
    side, arrays = None, []
    for k, (op, v, _) in enumerate(ops):
        if op.name == "SHORT_BINUNICODE" and v in ("left_joint_path", "right_joint_path"):
            side = v.split("_")[0]
        if op.name != "BINBYTES":
            continue
        if side != arm or ops[k - 1][0].name != "NEWFALSE":
            raise ValueError("Unexpected arm or array order")
        j = next(j for j in range(k - 1, max(1, k - 32), -1) if ops[j][0].name == "TUPLE2")
        shape = (ops[j - 2][1], ops[j - 1][1])
        a = np.frombuffer(v, dtype="<f4").reshape(shape)
        if shape[1] != 6 or not np.isfinite(a).all():
            raise ValueError("Invalid plan block")
        arrays.append(a)
    if len(arrays) != 2 * count or any(a.shape != b.shape for a, b in zip(arrays[::2], arrays[1::2])):
        raise ValueError("Unexpected plan lengths")
    return {f"{'qv'[j % 2]}{j // 2}": a for j, a in enumerate(arrays)}


def check_targets(blocks, arm, action):
    # Each segment records the previous target, steps 0,15,... and the last target.
    state = np.array(([0.] * 6 + [1.]) * 2)
    sampled = []
    start = 0 if arm == "left" else 7
    for i in [0, 1, None, *range(2, len(blocks) // 2)]:
        if i is None:
            x = np.tile(state, (300, 1))
            x[:, start + 6] = np.pad(np.linspace(1., 0., 200), (0, 100), mode="edge")
        else:
            q = blocks[f"q{i}"]
            x = np.tile(state, (len(q), 1))
            x[:, start:start + 6] = q
        sampled.extend([state, *x[::15], x[-1]])
        state = x[-1]
    if not np.array_equal(sampled, action):
        raise ValueError("Plan disagrees with the published joint targets")


def episodes(read, task, out):
    for folder in ("plans", "joints"):
        (out / folder).mkdir(parents=True)
    seeds = list(map(int, read(PACK + "/seed.txt").split()))
    scene = json.loads(read(PACK + "/scene_info.json"))
    if len(seeds) != 50:
        raise ValueError("Expected 50 clean episodes")
    for i, seed in enumerate(seeds):
        meta = scene[f"episode_{i}"]["info"]
        arm = meta["{a}"]
        bottle_id = int(meta["{A}"].split("base")[-1])
        raw = read(f"{PACK}/_traj_data/episode{i}.pkl")
        blocks = plans(raw, arm, 10 + TASKS.index(task))
        with h5py.File(io.BytesIO(read(f"{PACK}/data/episode{i}.hdf5")), "r") as d:
            action = d["joint_action/vector"][:]
            left = d["endpose/left_endpose"][:]
            right = d["endpose/right_endpose"][:]
        check_targets(blocks, arm, action)
        if left.shape != right.shape or left.shape != (len(action), 7):
            raise ValueError("Unexpected endpose shape")
        np.savez(out / "plans" / f"episode{i}.npz", **blocks, arm=arm, seed=seed, bottle_id=bottle_id)
        np.savez(out / "joints" / f"episode{i}.npz", action=action, left=left, right=right)


def prepare(i, src, root):
    name = NAMES[i]
    if src.stat().st_size != SIZES[i]:
        raise ValueError("Wrong archive size for " + name)
    if i < 2:
        h = hashlib.sha256()
        with src.open("rb") as f:
            for part in iter(lambda: f.read(1 << 20), b""):
                h.update(part)
        checked(h.hexdigest(), name)
    with zipfile.ZipFile(src) as z:
        def read(member):
            data = z.read(member)
            checked(hashlib.sha256(data).hexdigest(), name + "!" + member)
            return data

        if i < 2:
            episodes(read, TASKS[i], root / TASKS[i])
            return
        for key in HASHES:
            if key.startswith(name + "!"):
                member = key.split("!", 1)[1]
                if Path(member).is_absolute() or ".." in Path(member).parts:
                    raise ValueError("Unexpected asset path")
                dst = root / "assets" / member
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(read(member))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--offline", type=Path, nargs=4,
                        metavar=("VERTICAL", "HORIZONTAL", "OBJECTS", "EMBODIMENTS"))
    args = parser.parse_args()
    args.path.mkdir(parents=True, exist_ok=True)
    for folder in (*TASKS, "assets"):
        if (args.path / folder).exists():
            raise FileExistsError(args.path / folder)
    with tempfile.TemporaryDirectory(dir=args.path) as tmp:
        root = Path(tmp)
        for i, name in enumerate(NAMES):
            print("Checking" if args.offline else "Downloading", name, flush=True)
            src = args.offline[i] if args.offline else root / "archive.zip"
            if not args.offline:
                download(name, SIZES[i], src)
            prepare(i, src, root)
            if not args.offline:
                src.unlink()
        for folder in (*TASKS, "assets"):
            (root / folder).rename(args.path / folder)
    print("Verified 100 clean episodes and 52 assets in", args.path)


if __name__ == "__main__":
    main()
