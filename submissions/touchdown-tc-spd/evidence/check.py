"""Touchdown v7 (arXiv:1811.12354), Tables 5, 7, 8 and Section 3.1.

Default: audit Table 8, both as printed and with two columns interchanged.
corridor: an independent five-node example with two success rules.
stop: shortest-hop distances on the fixed public development split.
No mode runs CIFF, a navigation model, or a network client.
"""

import csv
import hashlib
import json
import sys
from collections import defaultdict, deque
from decimal import Decimal
from itertools import product
from pathlib import Path

# Percentage and graph distance in the printed column order.
ROWS = (
    ("RConcat", "no_text", "24.48", "7.26"),
    ("RConcat", "no_image", "35.68", "0.22"),
    ("GA", "no_text", "25.7", "6.8"),
    ("GA", "no_image", "50.1", "0.1"),
)
N = 1391  # A separate, conditional check on integer counts.


def half_unit(number):
    return Decimal(1).scaleb(number.as_tuple().exponent) / 2


def audit():
    out = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
    out.writerow("order model variant tc_pct spd fail_min spd_max conflict hits_at_1391".split())
    for order in ("printed", "swapped"):
        for model, variant, a, b in ROWS:
            tc, spd = map(Decimal, (a, b) if order == "printed" else (b, a))
            top, bottom = tc + half_unit(tc), tc - half_unit(tc)
            failure_min = 1 - top / 100
            spd_max = spd + half_unit(spd)
            impossible = failure_min > spd_max
            counts = [str(k) for k in range(N + 1) if bottom * N <= k * 100 <= top * N]
            out.writerow((order, model, variant, tc, spd, failure_min, spd_max,
                          "yes" if impossible else "no", "|".join(counts) or "none"))


def corridor():
    # A-B-C-D-E. Start at A facing B, goal D. At a dead end, face back.
    print("neighbors trials successes failures one_away hop_sum")
    for neighbors in (True, False):
        trials = wins = adjacent = total = 0
        for size in range(7):
            for actions in product("FLR", repeat=size):
                pos, direction = 0, 1
                for action in actions:
                    if action == "F":
                        pos += direction
                        if pos in (0, 4):
                            direction = -direction
                    elif pos not in (0, 4):
                        direction = -direction
                d = abs(3 - pos)
                success = d == 0 or (neighbors and d == 1)
                if d < int(not success):
                    raise ValueError("Failed at exact goal")
                trials += 1
                wins += int(success)
                adjacent += int(d == 1)
                total += d
        print(neighbors, trials, wins, trials - wins, adjacent, total)


def checked_lines(file, size, digest):
    p = Path(file)
    if p.is_symlink() or not p.is_file() or p.stat().st_size != size:
        raise ValueError("Use the fixed public file without changes")
    data = p.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("File does not match the fixed version")
    return data.decode("utf-8").splitlines()


def hops(graph, start, goal):
    queue = deque([(start, 0)])
    seen = {start}
    while queue:
        node, steps = queue.popleft()
        if node == goal:
            return steps
        for nxt in graph[node]:
            if nxt not in seen:
                queue.append((nxt, steps + 1))
                seen.add(nxt)
    raise ValueError("No path")


def stop():
    # Source: https://github.com/lil-lab/touchdown/tree/2ad8ef2664d1aa8ff1a8eebf88b9e88b2cb1d1c6
    links = checked_lines("links.txt", 3052396,
                          "21726c16f8deccd8bc2b8b6288167916a15f785f3e2f6d541b29495ecda737dc")
    dev = checked_lines("dev.json", 4565483,
                        "e7d223e99ad2234cdb5059aafa876ccbdab5b0642c521014be459c8d0f0f2f6b")
    paths = [json.loads(line)["route_panoids"] for line in dev]
    if len(paths) != N:
        raise ValueError("Unexpected number of development examples")
    print("graph examples total_hops mean_hops distance_le_one")
    for both in (False, True):
        graph = defaultdict(set)
        for line in links:
            start, _, end = line.split(",")
            graph[start].add(end)
            if both:
                graph[end].add(start)
        distances = [hops(graph, p[0], p[-1]) for p in paths]
        print("undirected" if both else "as_listed", len(paths), sum(distances),
              f"{sum(distances) / len(paths):.9f}", sum(x <= 1 for x in distances))


if __name__ == "__main__":
    if not sys.argv[1:]:
        audit()
    elif sys.argv[1:] == ["corridor"]:
        corridor()
    elif sys.argv[1:] == ["stop"]:
        stop()
    else:
        sys.exit("Usage: python3 check.py [corridor|stop]")
