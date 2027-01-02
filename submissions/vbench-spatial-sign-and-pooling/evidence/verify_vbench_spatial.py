"""Check supplied numbers offline with the standard library. No VBench implementation included."""
from collections import Counter, defaultdict
import csv
from fractions import Fraction
import hashlib
from itertools import combinations, product
import json
import math
from pathlib import Path
import re
import statistics as st
import sys

ROOT = Path(__file__).resolve().parent
EPS = 1e-8
MODELS = (1, 2, 3, 4)
MATCHES = list(combinations(MODELS, 2))


def hashes(path):
    items = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        sha, key = line.split("  ", 1)
        assert re.fullmatch("[0-9a-f]{64}", sha) and key not in items
        items[key] = sha
    return items


def read(root, pattern, header, ints):
    names = sorted(root.glob(pattern + ".csv"))
    assert names
    for path in names:
        with path.open(encoding="ascii", newline="") as f:
            reader = csv.reader(f)
            assert next(reader) == header.split()
            for line in reader:
                assert len(line) == len(header.split())
                row = (*map(int, line[:ints]), *map(float, line[ints:]))
                assert all(map(math.isfinite, row))
                yield row


def close(a, b):
    assert abs(float(a)-float(b)) < 1e-12, (a, b)


def controls(root):
    checked = []
    for i, d, raw, pair, strict, opposite in read(
            root, "controls", "id direction original paired signed opposite", 2):
        assert i == len(checked)+1
        if i <= 8:
            assert d == (i+1)//2
        else:
            assert d == 1
        checked.append(tuple(round(x*10) for x in (raw, pair, strict, opposite)))
        for a, b in zip(checked[-1], [raw, pair, strict, opposite]):
            close(a, b*10)
    normal, inverted = (10,10,10,0), (10,10,0,10)
    none, one_class = (0,0,0,0), (10,0,0,0)
    assert checked == [normal, inverted]*4 + [one_class, none, none, (9,9,0,9),
        (9,9,9,0), normal, none, none, one_class, normal, (10,10,10,10)]
    weights = list(read(root, "weight", "input semantic total", 0))
    assert len(weights) == 3
    for k, (x, term, score) in enumerate(weights):
        close(x, k/2)
        close(term, x/9)
        close(score, x/45)
    prompts = {}
    for p, d, pair, *results, mirror in read(
            root, "prompts", "prompt direction pair ok0 ok2 flip0 flip2 same0 same2 mirror", 10):
        assert results == [1,1,1,0,1,0] and p not in prompts
        prompts[p] = d, pair, mirror
    assert set(prompts) == set(range(1, 85))
    assert Counter(i[0] for i in prompts.values()) == {1:27, 2:23, 3:17, 4:17}
    assert len({i[1] for i in prompts.values()}) == 67
    for p, (d, pair, mirror) in prompts.items():
        if d in (3, 4):
            assert prompts[mirror] == (7-d, pair, p)
        else:
            assert not mirror
    return prompts


def independent(rectangles, requested):
    # Different derivation. Compare squared offsets of doubled centers. A pair with
    # intersection I and union U contributes min(1, U/(10 I)) on the qualifying axis.
    maximum = [0, 0, 0, 0]
    for a, b in combinations(rectangles, 2):
        if a[0] > b[0]:
            a, b = b, a
        offsets = [a[k]+a[k+2]-b[k]-b[k+2] for k in (1, 2)]
        axis = (requested-1)//2
        if offsets[axis]**2 <= offsets[1-axis]**2:
            continue
        common = math.prod(max(0, min(a[k+2], b[k+2])-max(a[k], b[k])) for k in (1, 2))
        combined = sum((r[3]-r[1])*(r[4]-r[2]) for r in (a, b))-common
        assert combined > 0
        value = 1 if 10*common <= combined else Fraction(combined, 10*common)
        maximum[0] = max(maximum[0], value)
        if a[0] < b[0]:
            maximum[1] = max(maximum[1], value)
            polarity = -1 if requested in (1, 3) else 1
            index = 2 if polarity*offsets[axis] > 0 else 3
            maximum[index] = max(maximum[index], value)
    assert maximum[1] == max(maximum[2:])
    return maximum


def by_multiplicity(frames):
    # Post-hoc diagnostic. Restrict to one detection for each target to separate order
    # from competition with other boxes. The detector can be wrong in all three sets.
    totals = {}
    for count in (0, 1, 2):
        subset = [(raw, paired, signed, reverse)
                  for _, a, b, raw, paired, signed, reverse in frames if min(2, a*b) == count]
        if not count:
            assert all(not p and not s and not r for _, p, s, r in subset)
        if count == 1:
            assert all(x == p == s+r and min(s, r) == 0 for x, p, s, r in subset)
        totals[count] = {
            "n": len(subset), "positive": sum(x > 0 for x, _, _, _ in subset),
            "lost": sum(x > 0 and s == 0 for x, _, s, _ in subset),
            "reverse_only": sum(r > 0 and s == 0 for _, _, s, r in subset),
            "full_reversal": sum(x == r == 1 and s == 0 for x, _, s, r in subset),
            "both": sum(s > 0 and r > 0 for _, _, s, r in subset),
            "correct_only": sum(s > 0 and r == 0 for _, _, s, r in subset),
            "raw_sum": math.fsum(x for x, _, _, _ in subset),
            "signed_sum": math.fsum(s for _, _, s, _ in subset),
            "reverse_sum": math.fsum(r for _, _, _, r in subset)}
    assert sum(c["n"] for c in totals.values()) == len(frames)
    return totals


def summarize(frames, video_count):
    counts = Counter()
    affected = set()
    deltas = set()
    positive_videos, strict_videos, observed = set(), set(), set()
    for key, a, b, x, y, z, rev in frames:
        assert 0 <= z <= y <= x <= 1
        observed.add(key)
        if x > 0:
            positive_videos.add(key)
        if z > 0:
            strict_videos.add(key)
        counts["positive"] += int(x > 0)
        counts["full_score"] += int(x == 1)
        counts["full_score_to_zero"] += int(x == 1 and z == 0)
        counts["full_reversal_only"] += int(x == y == 1 and z == 0)
        counts["full_without_both"] += int(x == 1 and not a*b)
        counts["with_both_labels"] += int(a*b > 0)
        counts["both_directions"] += int(min(z, rev) > 0)
        counts["original_zero"] += int(x == 0)
        counts["strict_positive"] += int(z > 0)
        counts["class_lower"] += int(x-y > EPS)
        counts["sign_lower"] += int(y-z > EPS)
        counts["both_stages_lower"] += int(x-y > EPS and y-z > EPS)
        counts["lost_missing_label"] += int(x > 0 and a*b == 0)
        counts["lost_both_labels_axis"] += int(x > 0 and a*b > 0 and y == 0)
        counts["lost_reverse"] += int(y > 0 and z == 0)
        counts["lower"] += int(x-z > EPS)
        counts["lost"] += int(x > 0 and z == 0)
        counts["partial"] += int(x-z > EPS and z > 0)
        if x-z > EPS:
            affected.add(key)
        if x > 0 and z == 0:
            deltas.add(key)
    assert counts["lost"] == sum(v for k,v in counts.items() if k.startswith("lost_"))
    assert counts["lower"] == counts["lost"] + counts["partial"]
    assert counts["positive"] == counts["lost"] + counts["strict_positive"]
    averages = [st.fmean(row[k] for row in frames) for k in (3, 4, 5)]
    assert len(observed) == video_count
    assert strict_videos <= positive_videos and positive_videos-strict_videos <= deltas <= affected
    strata = by_multiplicity(frames)
    for key in ("positive", "lost"):
        assert counts[key] == sum(row[key] for row in strata.values())
    assert counts["lost_missing_label"] == strata[0]["lost"]
    assert counts["lost_reverse"] == sum(row["reverse_only"] for row in strata.values())
    assert counts["both_directions"] == strata[2]["both"]
    close(averages[0], math.fsum(r["raw_sum"] for r in strata.values()) / len(frames))
    close(averages[2], math.fsum(r["signed_sum"] for r in strata.values()) / len(frames))
    return dict(frames=len(frames), videos=video_count, videos_lower=len(affected),
                by_pair_count=strata,
                videos_positive=len(positive_videos), videos_strict_positive=len(strict_videos),
                videos_all_lost=len(positive_videos-strict_videos),
                videos_lost_one=len(deltas), scores=averages,
                pct_positive_lost=100*counts["lost"]/counts["positive"] if counts["positive"] else None,
                **counts)


def examples(root, prompts, main=None):
    """Read two post-selected CPU clips. Neither is an addition to the sample size."""
    target = {(p,v,t) for p,v in ((1,3),(31,0)) for t in range(16)}
    objects = defaultdict(list)
    for row, *item in read(root, "example-targets", "id rank label x0 y0 x1 y1", 7):
        objects[row].append(tuple(item))
    counts = Counter(positions=0, boxes=0, different_counts=0, different_boxes=0, different_scores=0)
    selected = {}
    for i,p,v,t,total,*scores in read(root, "example-scores",
            "id prompt video slot total original paired signed opposite", 5):
        target.remove((p,v,t))
        assert i == 1+16*((p-1)*5+v)+t and total >= 0
        rects = objects.pop(i, [])
        ranks = [q[0] for q in rects]
        assert ranks == sorted(set(ranks)) and all(0 <= k < total for k in ranks)
        for _, c, left, top, right, bottom in rects:
            assert c in (1,2) and 0 <= left <= right <= 512 and 0 <= top <= bottom <= 512
        expected = independent([q[1:] for q in rects], prompts[p][0])
        for y,z in zip(scores, expected, strict=True):
            close(y,z)
        if main is not None:
            n, rect, original = main[1,p,v,t]
            counts["different_counts"] += int(n != total)
            counts["different_boxes"] += int(rect != rects)
            counts["different_scores"] += int(scores != original)
        counts["positions"] += 1
        counts["boxes"] += len(rects)
        selected[i] = scores
    assert not target and not objects and len(selected) == 32
    assert selected[55] == [1,0,0,0] and all(selected[i] == [1,1,0,1] for i in range(2401,2417))
    return dict(counts)


def repeated(entries):
    """Compare two sets of detections for the same decoded positions."""
    result = dict(positions=len(entries), different_records=0, different_total=0, different_targets=0,
                  different_ranks_or_labels=0, different_coordinates_given_same_keys=0,
                  max_shift_same_ranks_and_labels=0)
    for (n, a, _), (m, b, _) in entries:
        result["different_records"] += int(n != m or a != b)
        result["different_total"] += int(n != m)
        result["different_targets"] += int(a != b)
        keys_match = [q[:2] for q in a] == [q[:2] for q in b]
        result["different_ranks_or_labels"] += int(not keys_match)
        result["different_coordinates_given_same_keys"] += int(keys_match and a != b)
        if keys_match and a != b:
            gap = max(abs(u-v) for x,y in zip(a,b) for u,v in zip(x[2:],y[2:]))
            result["max_shift_same_ranks_and_labels"] = max(result["max_shift_same_ranks_and_labels"], gap)
    assert (result["different_ranks_or_labels"] + result["different_coordinates_given_same_keys"]
            == result["different_targets"])
    for i, key in enumerate(("original", "paired", "signed")):
        pairs = [(a[2][i], b[2][i]) for a, b in entries]
        delta = [v-u for u,v in pairs]
        result[key] = dict(exactly_different=sum(v != 0 for v in delta),
                           changed=sum(abs(v) > EPS for v in delta),
                           positive_status_changed=sum((u > 0) != (v > 0) for u,v in pairs),
                           mean_first=st.fmean(t[0] for t in pairs),
                           mean_second=st.fmean(t[1] for t in pairs),
                           mean_delta=st.fmean(delta), max_abs=max(map(abs, delta)))
    return result


def early_attempt(root, prompts, evidence):
    rect = defaultdict(list)
    observations = []
    for i, *box in read(root, "repeat-boxes-*", "id rank label x0 y0 x1 y1", 7):
        rect[i].append(tuple(box))
    for i, p, v, t, total, count, *values in read(
            root, "repeat", "id prompt video slot total targets original paired signed opposite", 6):
        assert 1 <= p <= 49 and 0 <= v < 5 and 0 <= t < 16
        assert i == 1 + len(observations) == 1 + 16*((p-1)*5+v)+t
        boxes = rect.pop(i, [])
        assert len(boxes) == count and total >= count
        ranks = [r[0] for r in boxes]
        assert ranks == sorted(set(ranks))
        for rank, label, x, y, a, b in boxes:
            assert 0 <= rank < total and label in (1, 2)
            assert 0 <= x <= a <= 512 and 0 <= y <= b <= 512
        independent_scores = independent([r[1:] for r in boxes], prompts[p][0])
        for r,u in zip(values, independent_scores, strict=True):
            close(r, u)
        observations.append(((total, boxes, values), evidence[1,p,v,t]))
    assert len(observations) == 3920 and not rect
    return repeated(observations)


def audit(root, prompts, groups):
    videos = {}
    sizes = {}
    for g, p, v, d, h, w, n, *outputs in read(root, "videos",
            "group prompt video direction height width n original paired signed positive lower lost", 7):
        assert g in groups and d == prompts[p][0] and (g, p, v) not in videos
        assert (h,w) == ([(512,512), (256,256), (256,256), (480,480), (480,480)][g-1])
        assert (g != 5 and n == 16) or (g == 5 and n >= 16)
        videos[g,p,v] = outputs
        sizes[g,p,v] = n
    assert set(videos) == {(m,p,v) for m in groups for p in range(1,85) for v in range(5)}
    by_id = defaultdict(list)
    for fid, rank, label, *box in read(root, "boxes-*", "id rank label x0 y0 x1 y1", 7):
        assert label in (1, 2)
        by_id[fid].append((rank, label, *box))
    nboxes = sum(map(len, by_id.values()))
    rows = defaultdict(list)
    scores = {}
    evidence = {}
    reported = defaultdict(list)
    ndirections = defaultdict(list)
    geom = {g: [0, 0, 0, 0, 0] for g in groups}
    call_counts = {g: [0, 0, 0, 0] for g in groups}
    group_sizes = [(512,512), (256,256), (256,256), (480,480), (480,480)]
    for fid, g, p, v, t, raw, total, a, b, *values in read(root, "frames-*",
            "id group prompt video slot source total a b original paired signed opposite", 9):
        key = g,p,v
        assert key in videos and len(rows[key]) == t and fid == len(scores)+1
        if g == 4:
            length = sizes[5,p,v]
            assert raw == ((t*length//16) + ((t+1)*length//16) - 1)//2
        else:
            assert raw == t
        boxes = by_id.pop(fid, [])
        ranks = [box[0] for box in boxes]
        assert ranks == sorted(set(ranks)) and all(0 <= k < total for k in ranks)
        assert sum(r[1] == 1 for r in boxes) == a and len(boxes) == a+b
        for rank, label, x0, y0, x1, y1 in boxes:
            h, w = group_sizes[g-1]
            assert 0 <= x0 <= x1 <= w and 0 <= y0 <= y1 <= h
        d = prompts[p][0]
        # The pair loop is inside the detection loop. After the later box enters,
        # this pair is revisited once per remaining item, including non-targets.
        q = call_counts[g]
        q[0] += 1
        for x, y in combinations(boxes, 2):
            times = total - max(x[0], y[0])
            q[1] += times
            if x[1] != y[1]:
                q[2] += times
                a_box, b_box = (x, y) if x[1] == 1 else (y, x)
                j = 2 + (d > 2)
                a_center = a_box[j]+a_box[j+2]
                b_center = b_box[j]+b_box[j+2]
                if (a_center < b_center if d % 2 else a_center > b_center):
                    q[3] += times
        rational = independent([r[1:] for r in boxes], d)
        for truth, actual in zip(rational, values, strict=True):
            close(truth, actual)
        first_pair = [next(r[1:] for r in boxes if r[1] == lab)
                      for lab in (1,2)] if a*b else []
        first = independent(first_pair, d)[2]
        assert first <= rational[2]
        stats = (1, int(a*b > 0), a*b, int(rational[2] > 0),
                 int(float(rational[2]-first) > EPS))
        geom[g] = [x+y for x,y in zip(geom[g], stats, strict=True)]
        scores[g,p,v,t] = values
        assert (g,p,v,raw) not in evidence
        evidence[g,p,v,raw] = total, boxes, values
        rows[key].append(values)
        line = (key, a, b, *values)
        reported[g].append(line)
        if g <= 4:
            ndirections[d].append(line)
    assert not by_id
    for key, v in videos.items():
        sample = rows[key]
        assert sizes[key] == len(sample)
        for col in range(3):
            close(st.fmean(r[col] for r in sample), v[col])
        assert v[3:] == [sum(r[0] > 0 for r in sample), sum(r[0]-r[2] > EPS for r in sample),
                         sum(r[0] > 0 and r[2] == 0 for r in sample)]
    main = [row for g in groups if g <= 4 for row in reported[g]]
    report = {str(g): summarize(reported[g], 420) for g in groups}
    report["combined"] = summarize(main, sum(g <= 4 for g in groups)*420)
    for d in sorted(ndirections):
        report["direction"+str(d)] = summarize(ndirections[d], len(ndirections[d])//16)
    report["boxes"] = nboxes
    if (root/"gate.csv").exists():
        report["one_call_site"] = dict(call_counts)
        for g, *counts in read(root, "gate", "group positions calls eligible_class eligible_direction", 5):
            assert counts == call_counts.pop(g)
        assert not call_counts
    report["geometry"] = {}
    for g, n, dual, pairs, nonzero, lower, err in read(root, "geometry",
            "group frames both pairs positive first_lower max_error", 6):
        assert geom.pop(g) == [n, dual, pairs, nonzero, lower] and 0 <= err < 1e-12
        report["geometry"][g] = dict(frames=n, both=dual, pairs=pairs, positive=nonzero,
                                      first_lower=lower, max_error=err)
    assert not geom
    if 4 in groups:
        overlaps = [((n, rect, y), evidence[5,p,v,t])
                    for (g,p,v,t), (n, rect, y) in evidence.items() if g == 4]
        assert len(overlaps) == 6720
        report["repeat_differences"] = sum(a != b for a,b in overlaps)
        report["gif_overlap"] = repeated(overlaps)
        assert report["repeat_differences"] == report["gif_overlap"]["different_records"]
        report["gif_length_counts"] = dict(Counter(n for k,n in sizes.items() if k[0] == 5))
    if 1 in groups:
        if (root/"repeat.csv").exists():
            report["lavie_overlap"] = early_attempt(root, prompts, evidence)
        if (root/"example-scores.csv").exists():
            report["cpu_examples"] = examples(root, prompts, evidence)
        one = evidence[1,31,0,15]
        assert prompts[31][0] == 2 and one[0] == 2
        assert one[1] == [(0,1,101,210,289,458), (1,2,431,40,511,480)]
        assert all(scores[1,31,0,t] == [1.,1.,0.,1.] for t in range(16))
        assert videos[1,31,0] == [1.,1.,0.,16.,16.,16.]
        assert hashes(root/"videos-sha256.txt")["1-31-0"] == "92149912266a9ec8e72ba2dfdd1e106c8f0744e9a3544cbc061fa7043a34bde4"
        assert evidence[1,8,3,14][2] == [1.,1.,0.,1.]
        assert evidence[1,1,3,6][2] == [1.,0.,0.,0.]
    return scores, videos, report


def inspect(root, scores):
    rgb = hashes(root / "sample-sha256.txt")
    media = hashes(root / "videos-sha256.txt")
    assert set(media) == {f"{m}-{p}-{v}" for m in MODELS for p in range(1,85) for v in range(5)}
    rows = {}
    for m,p,v,t,j in read(root, "inspection", "model prompt video slot rating", 5):
        marker = hashlib.sha256(f"v1/{m}/{p}".encode()).digest()
        assert (v,t) == divmod(int.from_bytes(marker[:8],"big") % 80,16)
        assert j in range(5) and (m,p) not in rows
        rows[m,p] = (j, scores[m,p,v,t])
        rgb.pop(f"{m}-{p}-{v}-{t}")
    assert not rgb and set(rows) == {(m,p) for m in MODELS for p in range(1,85)}
    result = {}
    for g in (0,*MODELS):
        sample = [row for (m,p), row in rows.items() if not g or m == g]
        good = [r for r in sample if r[0] != 4]
        stats = {"ratings": dict(Counter(r[0] for r in sample))}
        for arm in range(3):
            inc = []
            for yes, pred in ((True, True),(True, False),(False, True),(False, False)):
                inc.append(sum((j == 1) == yes and (s[arm] > 0) == pred for j,s in good))
            tp, fn, fp, tn = inc
            assert sum(inc) == len(good)
            unknown = len(sample)-len(good)
            stats[str(arm)] = dict(tp=tp, fn=fn, fp=fp, tn=tn, known=len(good),
                mismatch=fn+fp, total_bounds=[(fn+fp)/len(sample),(fn+fp+unknown)/len(sample)],
                positive_n=tp+fp, missed_among_matches=fn/(tp+fn) if tp+fn else None,
                inconsistent_among_positives=fp/(tp+fp) if tp+fp else None)
        result[g] = stats
    return result


def associations(a, b):
    def rank(x):
        return [1+sum(y < z for y in x)+(x.count(z)-1)/2 for z in x]
    if len(set(a)) == 1 or len(set(b)) == 1:
        return [None, None]
    return [st.correlation(a,b), st.correlation(rank(a),rank(b))]


def four_point_ranks():
    # Twice the centered midranks. Enumerate weak orders, including every tie pattern.
    patterns = set()
    for order in product(range(4), repeat=4):
        if len(set(order)) > 1:
            pattern = tuple(sum((x>y)-(x<y) for y in order) for x in order)
            assert sum(pattern) == 0
            patterns.add(pattern)
    squared = set()
    for a,b in product(patterns, repeat=2):
        dot = sum(x*y for x,y in zip(a,b))
        q = Fraction(dot*dot, sum(x*x for x in a)*sum(y*y for y in b))
        squared.add(q if dot > 0 else -q)
    assert len(patterns) == 74 and len(squared) == 59
    assert sorted(squared)[-2:] == [Fraction(9,10), Fraction(1)]
    return dict(nonconstant_orders=len(patterns), distinct_correlations=len(squared),
                largest_below_one=math.sqrt(.9))


def publication(root):
    # Percentages in hundredths of one percentage point in the spatial column of A5.
    printed_auto = [5230,5325,5611,3833]
    printed_human = [4981,5315,5466,4238]
    def fit(n, rates):
        # Number of half-points consistent with each printed value. No boundary ties here.
        return [[k for k in range(2*n+1) if abs(10000*k-2*n*r) < n] for r in rates]
    rates, counts = {}, {}
    for sub, m, prompts, groups, n, total, value in read(
            root, "human", "subset model prompts groups pairs twice_points rate", 6):
        assert sub in (0,1,2) and m in MODELS and (sub,m) not in rates
        assert prompts == (108,84,24)[sub] and 5*prompts == groups and 3*groups == n
        assert 0 <= total <= 2*n
        close(value,total/(2*n))
        rates[sub,m], counts[sub,m] = value,total
    human = [[rates[s,m] for m in MODELS] for s in (0,1,2)]
    for s, row in enumerate(human):
        close(sum(row),2)
        for m in MODELS:
            assert counts[0,m] == counts[1,m]+counts[2,m]
    assert fit(1620,printed_human) == [[counts[0,m]] for m in MODELS]
    auto = fit(1260,printed_auto)
    assert all(len(options) == 1 for options in auto)
    reconstructed = [a[0]/2520 for a in auto]
    corr = associations(reconstructed,human[0])
    assert round(corr[0],4) == 0.9759
    close(corr[1],1)
    half_size = fit(630,printed_auto)
    assert [[k[0]*2] for k in half_size] == auto and sum(k[0] for k in half_size) == 4*630
    details = dict(four_model_spearman=four_point_ranks(), metric_halves_630=half_size,
                   human=human, metric_halves_1260=auto, metric_halves_1620=fit(1620,printed_auto),
                   human_halves_1260=fit(1260,printed_human), human_halves_1620=fit(1620,printed_human),
                   printed_Pearson_Spearman=associations(printed_auto,printed_human),
                   inferred_auto_with_full_human=corr,
                   inferred_auto_with_direction_only=associations(reconstructed,human[1]))
    return human, details


def preferences(root, videos, human):
    actual, predicted, expected_by_pair = Counter(), Counter(), Counter()
    agreement, errors = Counter(), Counter()
    for mode, policy, i,j,h,x,y,z,n in read(root, "pair-counts",
            "sampling tie_rule first second human original paired signed count",9):
        assert (mode,policy) in ((0,0),(0,1),(1,0),(1,1)) and (i,j) in MATCHES
        assert n > 0 and all(v in (0,1,2) for v in (h,x,y,z))
        k = (mode,policy,i,j,h,x,y,z)
        assert not actual[k]
        actual[k] = n
        predicted[mode,policy,i,j,x,y,z] += n
    for mode,p,n,x,y,z,e,f,g in read(root, "agreement",
            "sampling prompt pairs match0 match1 match2 twice_error0 twice_error1 twice_error2",9):
        assert mode in (0,1) and p in range(1,85) and n == 30 and (mode,p) not in agreement
        assert all(0 <= a <= n and n-a <= b <= 2*(n-a) for a,b in zip((x,y,z),(e,f,g)))
        agreement[mode,p] = [x,y,z]
        errors[mode,p] = [e,f,g]
    report = {}
    for mode, policy in ((0,0),(0,1),(1,0),(1,1)):
        tol = EPS if policy == 0 else 0
        for i,j in MATCHES:
            for p in range(1,85):
                for v in range(5):
                    first = videos[i,p,v][:3]
                    second = videos[(5 if mode == 1 and j == 4 else j),p,v][:3]
                    labels = tuple(1 if abs(a-b)<=tol else (2 if a>b else 0)
                                   for a,b in zip(first,second))
                    expected_by_pair[mode,policy,i,j,*labels] += 1
        valid = [(k,n) for k,n in actual.items() if k[:2] == (mode,policy)]
        assert sum(n for k,n in valid) == 2520
        clear = [(k[4], k[5:], n) for k,n in valid if 1 not in k[4:]]
        common_n = sum(n for h,choices,n in clear)
        result = []
        for arm in range(3):
            matrix = [[0]*3 for _ in range(3)]
            vote, auto, pairs = Counter(), Counter(), Counter()
            group = defaultdict(Counter)
            newly_correct = newly_incorrect = changed = 0
            for (_,_,i,j,h,*values), n in valid:
                y = values[arm]
                matrix[h][y] += n
                newly_correct += n*int(values[0] != h == y)
                newly_incorrect += n*int(values[0] == h != y)
                changed += n*int(values[0] != y)
                pairs[i] += n
                pairs[j] += n
                for target,z in ((vote,h),(auto,y)):
                    target[i] += n*z
                    target[j] += n*(2-z)
                q = group[str(i)+str(j)]
                q["match"] += n*int(h == y)
                q["n"] += n
                q["twice_error"] += n*abs(h-y)
            assert all(pairs[m] == 1260 for m in MODELS)
            assert all(group[str(i)+str(j)]["n"] == 420 for i,j in MATCHES)
            for m in MODELS:
                close(vote[m]/2520, human[1][m-1])
            rates = [auto[m]/2520 for m in MODELS]
            match = sum(matrix[j][j] for j in range(3))
            error2 = sum(abs(i-j)*n for i,row in enumerate(matrix) for j,n in enumerate(row))
            subset = [matrix[0][0]+matrix[2][2],matrix[0][1]+matrix[2][1],matrix[0][2]+matrix[2][0]]
            assert sum(subset) == 2520-sum(matrix[1])
            if not policy:
                assert match == sum(agreement[mode,p][arm] for p in range(1,85))
                assert error2 == sum(errors[mode,p][arm] for p in range(1,85))
            if arm > 0:
                assert match == result[0]["match"] + newly_correct - newly_incorrect
            jointly_tied = matrix[1][1]
            tied_human = sum(matrix[1])
            assert match == jointly_tied + subset[0]
            common_match = sum(n for h,choices,n in clear if choices[arm] == h)
            assert common_match <= min(common_n, subset[0])
            assert common_n - common_match <= subset[2]
            result.append(dict(matrix=matrix, match=match, matches_fraction=match/2520,
                               matching_ties=jointly_tied, human_ties=tied_human,
                               always_tie_match=tied_human/2520,
                               always_tie_mae=(2520-tied_human)/5040,
                               changed=changed, newly_correct=newly_correct,
                               newly_incorrect=newly_incorrect, mae=error2/5040,
                               auto_rates=rates, correlations=associations(rates,human[1]),
                               all_decisive=[common_match, common_n],
                               decisive_human_agree_tie_reverse=subset,
                               decisive_credit=(subset[0]+subset[1]/2)/sum(subset),
                               by_pair=group))
        report[str(mode)+"-"+str(policy)] = result
    assert expected_by_pair == predicted
    return report


def prompt_sensitivity(root):
    # Count the directions of paired changes. Prompts and clips need not be independent.
    result = {}
    for mode, prompt, n, *values in read(root, "agreement",
            "sampling prompt pairs match0 match1 match2 twice_error0 twice_error1 twice_error2", 9):
        for col, label in [(0, "matches"), (3, "error")]:
            for stage in [1, 2]:
                k = f"{mode}-{label}-{stage}"
                c = result.setdefault(k, Counter())
                delta = values[col+stage]-values[col]
                c["higher" if delta > 0 else "lower" if delta < 0 else "same"] += 1
    assert all(sum(c.values()) == 84 for c in result.values())
    return result


def main():
    if not __debug__:
        raise SystemExit("Run without -O")
    if sys.argv[1:] not in ([], ["--json"]):
        raise SystemExit("Use --json or no arguments")
    path = ROOT/"SHA256SUMS.txt"
    if path.exists():
        manifest = hashes(path)
        assert set(manifest) == {f.name for f in ROOT.iterdir() if f.is_file() and f != path}
        assert {"repeat.csv", "repeat.py", "gate.csv", "gate.py"}.issubset(manifest)
        inputs = hashes(ROOT/"sources-sha256.txt")
        assert inputs["VBench/vbench/spatial_relationship.py"] == "26f09a111dac904d1a92ae5bd1c332a029cebd22610d62376a09d7d634950270"
        assert inputs["annotation/Spatial_Relationship.json"] == "e294f5cc076db9cde8de37d1b8c96b0e898a9bf0bb7d6b96068ab7632c2ceb8f"
        assert inputs["weights/grit_model/grit_b_densecap_objectdet.pth"] == "53b6e9b3fd948eac55b574c9b6f94ad0743dff46ba449df7ac2d33009ee92ef1"
        assert len(inputs) == 313
        for name,digest in manifest.items():
            file = ROOT/name
            assert file.parent == ROOT and file.is_file() and not file.is_symlink()
            assert hashlib.sha256(file.read_bytes()).hexdigest() == digest, name
    history = list(read(ROOT, "versions",
        "revision position_start position_end check_start check_end same_position same_check frames returns", 9))
    for j in range(1, 11):
        lines = (14, 71, 87, 104) if j < 8 else (25, 82, 98, 115)
        assert history[j-1] == (j, *lines, 1, 1, 0 if j <= 4 else 16, int(j > 1))
    assert len(history) == 10
    prompts = controls(ROOT)
    scores, videos, detail = audit(ROOT, prompts, (1,2,3,4,5))
    assert "cpu_examples" in detail
    human, table = publication(ROOT)
    pref = preferences(ROOT, videos, human)
    inspected = inspect(ROOT, scores)
    counts = prompt_sensitivity(ROOT)
    if sys.argv[1:] == ["--json"]:
        print(json.dumps(dict(scores=detail, publication=table, agreement=pref,
                              prompt_counts=counts, inspection=inspected),
                         allow_nan=False, indent=2))
        return
    print("19 controls and 84 prompts checked. Direction swap and same-label tests pass.")
    for k in ("1","2","3","4","combined","5"):
        a = detail[k]
        print(k, "frames", a["frames"], "scores %", [round(100*x,5) for x in a["scores"]],
              "lost/positive", a["lost"], "/", a["positive"], "lower", a["lower"],
              "affected videos", a["videos_lower"], "/", a["videos"])
        print(" lost by absent label / wrong axis among mixed pairs / opposite direction",
              a["lost_missing_label"],a["lost_both_labels_axis"],a["lost_reverse"])
    if "one_call_site" in detail:
        print("single intervention counts", detail["one_call_site"])
    print("CPU spot check", detail["cpu_examples"])
    for k in ("lavie_overlap", "gif_overlap"):
        if k in detail:
            print(k, detail[k])
    print("one target box per class", detail["combined"]["by_pair_count"][1])
    print("repeated GIF positions differing", detail["repeat_differences"])
    print("geometry", detail["geometry"])
    print("video scores falling to zero", detail["combined"]["videos_all_lost"],
          "/", detail["combined"]["videos_positive"])
    print("prompt changes versus original", counts)
    print("AI inspection only", inspected[0])
    print("A5 grid and association check", table)
    for key, results in pref.items():
        for i,r in enumerate(results):
            print(key, i, "agree",r["match"],"/ 2520", "gain",r["newly_correct"],
                  "loss",r["newly_incorrect"], "MAE",round(r["mae"],6),
                  "decisive preferences", r["decisive_human_agree_tie_reverse"],
                  "all decisive match/n", r["all_decisive"])
    print("OK. Offline checks cannot re-detect objects or re-read the human archive.")


if __name__ == "__main__":
    main()
