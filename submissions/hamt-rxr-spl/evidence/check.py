"""SPL controls and an optional RxR annotation check. Local files only."""
import csv
import gzip
import hashlib
import json
import sys
from itertools import combinations
from pathlib import Path

# Synthetic shortest distances. Every pair is linked by its own edge.
NODES = "ABC"
DIST = {p: dict(zip(NODES, ds)) for p, ds in
        zip(NODES, [(0, 4, 6), (4, 0, 4), (6, 4, 0)])}
# (reference, actual, recorded local SPL). Last column: observed, not simulated.
TRIALS = [("AC", "ABC", 0.75), ("ABC", "ABC", 1.0), ("ABC", "AC", 1.0),
          ("ABC", "AB", 0.0), ("ABC", "ABABC", 0.5)]
DIGEST = {
    "seen_guide": "69f0e5c91183a1f39849b26366c9ca4b2983c6f78a7ca06ca0ecce9eabe167ab",
    "seen_follower": "f025d5a24ef5484b15771b1064c8835daed16860160271ea779b200442074c37",
    "unseen_guide": "6019223c1192a837fe8192eeab48c69249fe8bb0d2649db783a084c9448dca00",
    "unseen_follower": "eb93373e3bf975e6d1dbd4f959f4da58bf6e44575cd81291ff8258186ee67afd",
}


def length(path):
    return sum(DIST[u][v] for u, v in zip(path, path[1:]))


def controls():
    # Independent calculation. Does not load or execute the HAMT code.
    out = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
    out.writerow("reference actual D R P error success standard by_reference recorded".split())
    for ref, path, observed in TRIALS:
        d = DIST[ref[0]][ref[-1]]
        r, p = length(ref), length(path)
        error = DIST[path[-1]][ref[-1]]
        s = int(error < 3)
        standard = s * d / max(d, p)
        by_ref = s * r / max(r, p, 0.01)
        if abs(observed - by_ref) > 1e-10:
            raise ValueError("Recorded score differs from expectation")
        out.writerow((ref, path, d, r, p, error, s, standard, by_ref, observed))


def replay(batch_class):
    """Optional: pass the original R2RBatch class in an existing HAMT environment."""
    batch = batch_class.__new__(batch_class)
    batch.shortest_distances = {"toy": DIST}
    batch.gt_trajs = {}
    predictions = []
    for i, (ref, path, _) in enumerate(TRIALS):
        batch.gt_trajs[str(i)] = ("toy", list(ref))
        predictions.append(dict(instr_id=str(i), trajectory=[(v, 0, 0) for v in path]))
    for size in (2, len(TRIALS)):
        summary, parts = batch.eval_metrics(predictions[:size])
        expected = [trial[2] for trial in TRIALS[:size]]
        assert len(parts["spl"]) == size
        assert all(abs(u - v) < 1e-10 for u, v in zip(parts["spl"], expected))
        assert abs(summary["spl"] - 100 * sum(expected) / size) < 1e-10
        print([float(s) for s in parts["spl"]], float(summary["spl"]))


def rows(directory, part):
    name = "rxr_val_" + part + ".jsonl.gz"
    raw = (directory / name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGEST[part]:
        sys.exit("Unexpected file version: " + name)
    for line in gzip.decompress(raw).splitlines():
        yield json.loads(line)


def inspect_split(directory, split):
    guides = {}
    for item in rows(directory, split + "_guide"):
        key = item["instruction_id"]
        assert key not in guides and item["split"] == "val_" + split
        guides[key] = item["scan"], item["path_id"], item["path"]

    visited, far = set(), set()
    matches = []
    for follower in rows(directory, split + "_follower"):
        key = follower["instruction_id"]
        assert key not in visited
        visited.add(key)
        scene, path_id, guide = guides[key]
        path = follower["path"]
        metrics = follower["metrics"]
        # Evidence that two vertices in this scene are at least one meter apart.
        if metrics["ne"] >= 1:
            far.add((scene, frozenset((guide[-1], path[-1]))))
        if path == guide:
            assert metrics["ne"] == 0 and metrics["sr"] == metrics["ndtw"] == 1
            matches.append((scene, path_id, path, metrics["spl"]))
    assert visited == set(guides)
    below = [x for x in matches if x[3] < 1 - 1e-6]
    assert len(below) == sum(x[3] < 1 - 1e-3 for x in matches)
    witnessed = sum(any((scene, frozenset(pair)) in far
                        for pair in combinations(path, 2))
                    for scene, _, path, _ in below)
    unique = lambda items: len({(x[0], x[1]) for x in items})
    return (split, len(visited), len(matches), len(below), witnessed,
            unique(matches), unique(below))


if __name__ == "__main__":
    if len(sys.argv) == 1:
        controls()
    elif len(sys.argv) == 2:
        print("split pairs exact below_one witness_1m distinct_exact distinct_below")
        for name in ("seen", "unseen"):
            print(*inspect_split(Path(sys.argv[1]), name))
    else:
        sys.exit("Usage: python3 check.py [directory_with_four_RxR_files]")
