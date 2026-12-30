"""Recover EvaLearn group weights from the vector charts. No benchmark questions or model calls."""
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from statistics import mean
import sys
import tarfile

from pypdf import PdfReader

SOURCE = {
    "v1": "79d2c2be8b16c2b37533c864ef442f4cb3d7edbd9ab9b37ebcdcf5d1f04c7116",
    "v3": "0f4fea991e128805035726f320b1b64ab058b21078ef56d6aa9e22e2b96c1ec0",
}
N = (13, 17, 102, 17, 17, 16)  # Table 1 in the line-chart legend order
GROUPS = ("Classification", "Extraction", "Logical Reasoning", "Mathematical Reasoning",
          "Sequential Reasoning", "Summarization")
RGB = [(31, 119, 180), (255, 127, 14), (44, 160, 44),
       (214, 39, 40), (148, 103, 189), (140, 86, 75)]
PANELS = ("Claude-3.7-Sonnet", "Claude-3.7-Sonnet-Thinking", "DeepSeek-R1", "DeepSeek-V3",
          "Doubao-1.5-Pro", "Doubao-1.5-Thinking-Pro", "GPT-4o", "OpenAI-o3 mini",
          "Qwen2.5-32b-Instruct")
HEATMAP = (4, 3, 2, 0, 1, 6, 8, 5, 7)  # displayed columns as indices into PANELS
TOL = 1e-7  # probability scale, not percent
ROUNDED = 0.0005 + TOL  # class lines of Figs 14 and 15 are drawn to 0.001


def archive(version, file):
    data = Path(file).read_bytes()
    if sha256(data).hexdigest() != SOURCE[version]:
        raise ValueError("Unexpected archive for " + version)
    with tarfile.open(fileobj=BytesIO(data)) as bundle:
        return {f.name: bundle.extractfile(f).read() for f in bundle
                if f.isfile() and f.name.endswith(".pdf")}


def ordered(text, labels):
    pos = 0
    for label in labels:
        pos = text.index(label, pos) + len(label)


def colors(stream):
    return [tuple(round(float(n)*255) for n in m) for m in
            re.findall(r"([\d.]+)\s+([\d.]+)\s+([\d.]+) RG", stream)]


def curves(page):
    text = " ".join(page.extract_text().split())
    ordered(text, (*PANELS, *GROUPS, "Average"))
    assert text.count("0% 20% 40% 60% 80% 100%") == 3
    data = page.get_contents().get_data().decode("latin1")
    assert colors(data)[-6:] == RGB  # legend
    clips = re.findall(r"([-\d.]+) ([-\d.]+) ([-\d.]+) ([-\d.]+) re W n(.*?)\nQ",
                       data, flags=re.S)
    assert len(clips) == 180
    for panel in range(9):
        blocks = clips[20*panel:20*panel+20]
        assert len({b[:4] for b in blocks}) == 1
        x0, y0, width, height = map(float, blocks[0][:4])
        lines = []
        for j, (_, _, _, _, draw) in enumerate(blocks):
            xy = [(float(x), float(y)) for x, y in re.findall(r"([-\d.]+) ([-\d.]+) [ml]\n", draw)]
            x = [(v-x0)/width for v, _ in xy]
            y = [(v-y0)/height for _, v in xy]
            if j < 7:
                assert len(x) == 2 and all(abs(v-j/6) < TOL for v in x)
            elif j < 13:
                assert len(y) == 2 and all(abs(v-(j-7)/5) < TOL for v in y)
            else:
                assert len(y) == 7 and all(abs(v-i/6) < TOL for i, v in enumerate(x))
                assert all(-TOL <= v <= 1+TOL for v in y)
                if j < 19:
                    assert colors(draw)[0] == RGB[j-13]
                else:
                    assert "0 G" in draw and "] 0 d" in draw  # dashed black Average
                lines.append(y)
        yield list(zip(*lines))


def weighted(items, ns=N):
    return sum(v*n for n, v in zip(ns, items)) / sum(ns)


def slope(values):
    return 100*sum((i-3)*v for i, v in enumerate(values))/28


def numbers(page):
    return [float(v) for v in re.findall(r"-?\d\.\d\d", page.extract_text())]


def bars(pages):
    counts = Counter()
    for p in pages:
        text = " ".join(p.extract_text().split())
        assert "Cla Ex Sum LR MR SR" in text and "Average" in text
        row = numbers(p)
        assert len(row) == 7
        # Half of the last printed unit for each operand and for the average.
        weights = (13, 17, 16, 102, 17, 17)
        counts["bars"] += 1
        counts["consistent_equal"] += int(abs(mean(row[:6])-row[6]) <= .01000001)
        counts["consistent_sequence"] += int(abs(weighted(row, weights)-row[6]) <= .01000001)
    assert counts["bars"] == 9
    return dict(counts)


def evaluate(page, mode):
    pos = list(curves(page(f"figures/RQ2_position_curve/{mode}/Combined_Position_Accuracy_Grid.pdf")))
    warm = list(curves(page(f"figures/RQ1_acc_pw_k/{mode}/3x3_accuracy_grid.pdf")))
    hm = page(f"figures/RQ2_k/{mode}/k_heatmap.pdf")
    ordered(" ".join(hm.extract_text().split()), [PANELS[i] for i in HEATMAP] + list(GROUPS))
    heat = numbers(hm)
    assert len(heat) == 63
    counts = Counter()
    exceptions = []
    slopes_missed = []
    detail = {}
    for k, (positions, tails) in enumerate(zip(pos, warm)):
        sums = []
        for j, (p, t) in enumerate(zip(positions, tails)):
            counts["position_points"] += 1
            counts["position_equal"] += int(abs(mean(p[:6])-p[6]) < TOL)
            counts["position_sequence"] += int(abs(weighted(p)-p[6]) < TOL)
            counts["warm_equal_interval"] += int(abs(mean(t[:6])-t[6]) <= ROUNDED)
            counts["warm_sequence_interval"] += int(abs(weighted(t)-t[6]) <= ROUNDED)
            # Test all integer numerators for each K and category independently.
            numerators = []
            for g, n in enumerate(N):
                denom = n*(7-j)
                possible = [a for a in range(denom+1) if abs(a/denom-t[g]) <= ROUNDED]
                if len(possible) != 1:
                    raise ValueError((mode, k, j, g, possible))
                numerators.append(possible[0])
                counts["unique_group_tails"] += 1
            sums.append(numerators)
            counts["warm_sequence_reconstructed"] += int(
                abs(sum(numerators)/(sum(N)*(7-j))-t[6]) < TOL)
        sums.append([0]*6)
        hits = [[a-b for a, b in zip(left, right)] for left, right in zip(sums, sums[1:])]
        for j, p in enumerate(positions):
            for g, n in enumerate(N):
                x = hits[j][g]
                assert 0 <= x <= n
                counts["group_positions_checked"] += 1
                if abs(x/n-p[g]) >= TOL:
                    alternatives = [(m, d) for d in range(1, n+1) for m in range(d+1)
                                    if abs(m/d-p[g]) < TOL]
                    exceptions.append(dict(model=PANELS[k], group=GROUPS[g], position=j+1,
                                           from_warm=[x, n], plotted=round(p[g], 8),
                                           compatible_smaller_or_equal=alternatives))
        for g in range(7):
            v = slope([p[g] for p in positions])
            printed = heat[9*g + HEATMAP.index(k)]
            counts["slopes_checked"] += 1
            if abs(v-printed) > .00501:
                slopes_missed.append([PANELS[k], g, round(v, 6), printed])
        if mode == "feedback" and PANELS[k] == "GPT-4o":
            detail = {
                "SR_reconstructed_hits": [a[4] for a in hits],
                "SR_K0_hits": sums[0][4], "SR_K1_hits": sums[1][4],
                "SR_position_slope": round(slope([p[4] for p in positions]), 6),
                "SR_tail_implied_slope": round(slope([a[4]/17 for a in hits]), 6),
                "K0_all_hits": sum(sums[0]),
                "K0_warm_average": round(tails[0][6], 8),
                "mean_of_position_averages": round(mean(p[6] for p in positions), 8),
            }
    return dict(counts=dict(counts), differences=exceptions, slope_differences=slopes_missed,
                example=detail)


def main(v1, v3):
    old = {sha256(d).digest() for d in archive("v1", v1).values()}
    files = archive("v3", v3)
    used = set()

    def page(path):
        used.add(path)
        return PdfReader(BytesIO(files[path])).pages[0]

    result = {}
    for mode in ("feedback", "demonstration"):
        result[mode] = evaluate(page, mode)
        for folder in ("RQ2_p_first", "RQ1_n_consec"):
            paths = sorted(n for n in files if n.startswith(f"figures/{folder}/{mode}/"))
            result[mode][folder] = bars([page(n) for n in paths])
    result["figures_read"] = len(used)
    result["identical_v1_files"] = sum(sha256(files[n]).digest() in old for n in used)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Do not disable assertions")
    main(*sys.argv[1:])
