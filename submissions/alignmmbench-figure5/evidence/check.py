"""Compare AlignMMBench ACL Figure 5 with Table 3. No network, no model calls.
Usage with pypdf==6.21.4 and Python 3.12:
  python check.py paper.pdf [v2.pdf]
  https://aclanthology.org/2025.acl-long.327.pdf
  https://arxiv.org/pdf/2406.09295v2 (optional)
The PDF content stream is specific to the above ACL version. Approximate scores
represent plotted values only. No claim about the underlying experiment.
"""
from hashlib import sha256
from pathlib import Path
from pypdf import PdfReader, __version__ as pypdf_version
from pypdf.generic import ContentStream
import json
import math
import sys

TASKS = "Description Recognition Counting OCR Meme Knowledge Reasoning Chart Problem Comparison Writing Coherence Incoherence".split()
SHORT = "Des. Rec. Cou. OCR. Mem. Kno. Rea. Cha. Pro. Com. Wri. Coh. Inc.".split()
# Each tuple identifies one Figure 5 legend, its ACL Table 3 label, then its v2 label.
LABELS = [
    ("GPT4o", "GPT-4o", "GPT-4o"),
    ("CogVLM2", "CogVLM2", "CogVLM2"),
    ("InterVL-Chat-V1.5", "InternVL-Chat", "InternVL-V1.5"),
    ("MiniCPM-V2.5", "MiniCPM", "MiniCPM-V2.5"),
    ("Qwen-VL-Chat", "Qwen-VL-Chat", "Qwen-VL-Chat"),
    ("Xcomposer2V", "InternLM-XC2-VL", "XComposer2V"),
    ("DeepSeek-VL", "DeepSeek-VL", "DeepSeek-VL"),
    ("Monkey-Chat", "Monkey-Chat", "Monkey-Chat"),
    ("Yi-VL", "Yi-VL", "Yi-VL"),
    ("Phi-3-vision", "Phi-3-Vision", "Phi-3-Vision"),
]


def read_plot(reader):
    page = reader.pages[13]
    chart = page["/Resources"]["/XObject"]["/Im17"]["/Resources"]["/XObject"]["/Im5"]
    ops = ContentStream(chart, reader).operations
    paths, legends, ticks, axes = {}, {}, {}, {}
    for i, (args, op) in enumerate(ops):
        if op == b"TJ":
            text = "".join(z for z in args[0] if isinstance(z, str))
            if text in TASKS:
                # Each axis is a stroked line just before its label.
                assert [o for _, o in ops[i-16:i-13]] == [b"m", b"l", b"S"]
                axes[text] = (tuple(ops[i-16][0]), tuple(ops[i-15][0]))
            elif text in ("3.5", "5.0", "6.5") and text not in ticks:
                # Last cubic Bezier endpoint on each labelled circular gridline.
                assert ops[i-15][1] == b"c" and ops[i-14][1] == b"S"
                ticks[text] = tuple(ops[i-15][0][-2:])
        if op != b"RG":
            continue
        rgb = tuple(round(v*255) for v in args)
        if ops[i+16][1] == b"S":
            # Closed lines actually stroked. Do not count the translucent fills twice.
            points = ops[i+2:i+16]
            assert [k for _, k in points] == [b"m"] + [b"l"] * 13
            assert points[0][0] == points[-1][0] and rgb not in paths
            paths[rgb] = [tuple(pt) for pt, _ in points[:-1]]
        if ops[i+5][1] == b"S" and ops[i+16][1] == b"TJ":
            assert [o for _, o in ops[i+2:i+5]] == [b"m", b"l", b"l"]
            assert rgb not in legends
            legends[rgb] = "".join(z for z in ops[i+16][0][0] if isinstance(z, str))
    assert paths.keys() == legends.keys() and len(paths) == 10
    assert list(legends.values()) == [legend for legend, _, _ in LABELS]
    assert list(axes) == TASKS and len(ticks) == 3
    center = axes[TASKS[0]][0]
    x, y = center
    rings = [ticks[t][1] - y for t in ("3.5", "5.0", "6.5")]
    assert all(abs(v[0]-x) < 1e-5 for v in ticks.values())
    assert all(abs(a-b) < 1e-5 for a, b in zip(rings, [48.6, 97.2, 145.8]))
    units = (rings[2]-rings[0])/3
    origin = 3.5-rings[0]/units
    raw = {}
    max_perp, max_round = 0, 0
    for rgb, vertices in paths.items():
        scores = []
        for j, (vx, vy) in enumerate(vertices):
            c, end = axes[TASKS[j]]
            assert c == center
            r = math.dist(c, end)
            ux, uy = (end[0]-x)/r, (end[1]-y)/r
            # Clockwise from the top. Each vertex should be on its labelled axis.
            angle = math.tau*j/13
            assert math.dist((ux,uy), (math.sin(angle),math.cos(angle))) < 1e-6
            radius = (vx-x)*ux+(vy-y)*uy
            assert 0 < radius < r
            max_perp = max(max_perp, abs((vx-x)*uy-(vy-y)*ux))
            score = origin+radius/units
            max_round = max(max_round, abs(score-round(score,2)))
            scores.append(round(score, 2))
        raw[legends[rgb]] = scores
    assert max_perp < 1e-5 and max_round < 1e-6
    return {acl: raw[label] for label, acl, _ in LABELS}, dict(
        center=center, rings=[round(r,6) for r in rings], units_per_point=round(units,6),
        max_perp_pdf_units=round(max_perp,10), max_residual_to_two_decimals=round(max_round,10),
        legend_RGB={label:rgb for rgb,label in legends.items()}, axes=list(axes))


def read_table(reader):
    lines = reader.pages[7].extract_text().splitlines()
    assert " ".join(SHORT) in lines[2]
    assert lines[19].startswith("GPT-4o without image")
    data, mean = {}, {}
    for line in lines[3:19]:  # 16 models with images. Skip size, Ref., Avg and Align.
        row = line.split()
        assert len(row)==18
        data[row[0]] = list(map(float,row[4:17]))
        mean[row[0]] = float(row[3])
    assert len(data)==16
    return data, mean


def read_v2(reader, old):
    table = old.pages[8].extract_text().splitlines()
    assert " ".join(SHORT) == table[6]
    original = {}
    for line in table[7:17]:
        row = line.split()
        assert len(row) == 17
        original[row[0]] = list(map(float, row[4:]))
    new_chart = reader.pages[13]["/Resources"]["/XObject"]["/Im17"]["/Resources"]["/XObject"]["/Im5"]
    old_chart = old.pages[16]["/Resources"]["/XObject"]["/Im4"]
    new_stream, old_stream = new_chart.get_data(), old_chart.get_data()
    comparison = dict(identical_decoded_vector_streams=new_stream == old_stream,
        acl_bytes=len(new_stream), v2_bytes=len(old_stream),
        acl_sha256=sha256(new_stream).hexdigest(), v2_sha256=sha256(old_stream).hexdigest())
    return {acl:original[old_name] for _,acl,old_name in LABELS}, comparison


def leaders(rows):
    by_task = {}
    for i,k in enumerate(TASKS):
        scores = {name:r[i] for name,r in rows.items()}
        by_task[k] = [name for name,v in scores.items() if v==max(scores.values())]
    counts = {m:sum(m in first for first in by_task.values()) for m in rows}
    summary = {}
    for key in ("GPT-4o","CogVLM2"):
        ranks = [1+sum(row[j]>v for row in rows.values()) for j,v in enumerate(rows[key])]
        summary[key] = dict(rank_by_task=ranks, first=ranks.count(1), second=ranks.count(2))
    return dict(n_models=len(rows), first_counts=counts, details=summary)


def compare(plot, table):
    deltas = [(m,TASKS[j],p,table[m][j]) for m,row in plot.items()
              for j,p in enumerate(row) if p!=table[m][j]]
    return dict(n=130, different=len(deltas),
        different_by_model={m:sum(k==m for k,_,_,_ in deltas) for m in plot},
        different_over_0p01=sum(round(abs(a-b),2)>0.01 for _,_,a,b in deltas),
        different_at_least_0p1=sum(round(abs(a-b),2)>=0.1 for _,_,a,b in deltas),
        different_at_least_0p5=sum(round(abs(a-b),2)>=0.5 for _,_,a,b in deltas),
        examples=sorted(deltas,key=lambda x:-abs(x[2]-x[3]))[:5])


def main():
    if not __debug__:
        raise ValueError("Run without -O")
    path = Path(sys.argv[1])
    digest = sha256(path.read_bytes()).hexdigest()
    assert digest=="2705a7f976bf0ba8a174b6ef584cdb9ab714bc2f15c117dd28767346924478eb"
    reader = PdfReader(path)
    plot, checks = read_plot(reader)
    table, mean = read_table(reader)
    out = dict(pypdf=pypdf_version, acl_sha256=digest, geometry=checks, figure5=leaders(plot),
         acl_same_ten=leaders({k:table[k] for k in plot}), acl_full=leaders(table),
         figure5_vs_table3=compare(plot,table),
         overall_rank={m:1+sum(s>mean[m] for s in mean.values()) for m in mean})
    if len(sys.argv)>2:
        other = Path(sys.argv[2]).read_bytes()
        ver = sha256(other).hexdigest()
        assert ver == "38a645e6b8786ab8f4a282afed548e1c5005f5444615be8f8974363a37edec79"
        old, comparison = read_v2(reader, PdfReader(sys.argv[2]))
        out.update(v2_sha256=ver, v2=leaders(old), figure5_vs_v2=compare(plot,old),
                   v2_figure4_vs_acl_figure5=comparison)
    out["counting_scores"] = {m:dict(figure=plot[m][2], table3=table[m][2])
                             for m in ("GPT-4o", "CogVLM2")}
    out["coherence_table3"] = {m:table[m][11] for m in ("GPT-4o", "Claude")}
    # Verify all task leaders are unique. Compare the same ten labels on both sides.
    out["same_ten"] = {}
    out["winner_changes_same_ten"] = []
    for i, task in enumerate(TASKS):
        row = {}
        for side, scores in [("figure",plot),("table",table)]:
            order = sorted(plot, key=lambda m:-scores[m][i])
            first, second = order[:2]
            assert scores[first][i] > scores[second][i]
            row[side] = [first, scores[first][i], second, scores[second][i]]
        if row["figure"][0] != row["table"][0]:
            out["winner_changes_same_ten"].append(task)
        out["same_ten"][task] = row
    out["focus_scores"] = {m:{"figure":plot[m], "table":table[m]}
                            for m in ("GPT-4o","CogVLM2")}
    out["focus_two_differences"] = sum(p!=t for m in out["focus_scores"]
                                       for p,t in zip(plot[m],table[m]))
    assert out["figure5_vs_table3"]["different"] == 123
    assert out["winner_changes_same_ten"] == ["Counting","OCR","Coherence","Incoherence"]
    assert out["same_ten"]["Description"]["figure"][0] == "GPT-4o"
    print(json.dumps(out,ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
