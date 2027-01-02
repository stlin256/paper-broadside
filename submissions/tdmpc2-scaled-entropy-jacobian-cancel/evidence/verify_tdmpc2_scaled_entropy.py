"""Validate TD-MPC2 evidence with Python 3.10+ and the standard library only."""
from fractions import Fraction
from pathlib import Path
from hashlib import sha256
from itertools import product
from statistics import mean, median, stdev
import csv
import math
import re
import struct

HERE = Path(__file__).resolve().parent


def need(ok, tag):
    if not ok:
        raise ValueError(str(tag))


def close(x, y, tol=1e-10):
    need(math.isfinite(x) and math.isfinite(y) and abs(x-y) <= tol * max(1., abs(y)),
         (x, y, tol))


def manifest(name):
    result = {}
    for line in (HERE / name).read_text(encoding="utf-8").splitlines():
        h, key = line.split("  ", 1)
        need(re.fullmatch("[0-9a-f]{64}", h) and key not in result, key)
        result[key] = h
    return result


def integrity():
    hashes = manifest("outputs.sha256")
    checked = {p.name for p in HERE.iterdir() if p.is_file() and p.name != "outputs.sha256"}
    need(set(hashes) == checked, "inventory")
    for k, v in hashes.items():
        need(sha256((HERE / k).read_bytes()).hexdigest() == v, k)


def numeric(name, columns, keys):
    names = columns.split()
    result = {}
    with (HERE / name).open(encoding="utf-8", newline="") as f:
        rows = csv.reader(f)
        need(next(rows) == names, name)
        for values in rows:
            need(len(values) == len(names), (name, len(values)))
            key = tuple(int(t) for t in values[:keys])
            numbers = list(map(float, values[keys:]))
            need(all(map(math.isfinite, numbers)) and key not in result, (name, key))
            result[key] = numbers
    return result


def single(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


C = 0.9189385175704956
DELTA = 1e-8
TASKS = (1, 2, 3)
SEEDS = range(1, 6)
STEPS = range(0, 50001, 10000)
RUNS = set(product(TASKS, SEEDS, (0, 1))) | {(1, 1, 2)}


def prescribed():
    yield 6, 0., 0., 0.
    yield 6, 2., 0., 0.
    for multiple in (0, -.5, -2., -.99, -1.01, 1e5):
        j = -C - multiple * DELTA / 6
        yield 6, math.atanh(math.sqrt(1 + 1e-6 - math.exp(j))), 0., 0.
    yield 6, .5, -.2, .75
    yield 1, -1., -1., .5
    yield 2, 1., .25, -1.
    yield 38, 1.5, .5, 0.


def ratios():
    # q = L / 1e-8. Keep its arithmetic exact and independent of device rounding.
    for q, expected in [(0, 0), (Fraction(-1, 2), -1), (-2, 2),
                        (Fraction(-99, 100), -99), (Fraction(-101, 100), 101)]:
        need(Fraction(q) / (q + 1) == expected, q)
    for n in (10, 1000, 1000000):
        for sign in (-1, 1):
            q = -1 + Fraction(sign, n)
            need(q / (q + 1) == 1 - sign*n, "one-sided limits")
    # Numerator does not vanish at q = -1 when G = -6C.
    need(-36*C != 0 and Fraction(-1) + 1 == 0, "pole")
    # In this six-dimensional example, FP32 G and J close to -5.5 are on
    # the same binary grid. Subtraction cannot produce the real pole there.
    gap = 2.0**-21
    g = single(-6*C)
    need(-8 < g < -4 and g % gap == 0 and gap > single(DELTA), "spacing")
    need(single(g + DELTA) == g and single(g-gap) != g, "rounding")
    print("binary32, in (-8, -4) adjacent gap", gap)
    mu = list(prescribed())[2][1]
    a = math.tanh(mu)
    b = 2*a*(1-a*a)/(1-a*a+1e-6)
    print("L=0: S=0, finite d_mu=%.9g. Pole at L=-1e-8 for G=-6C." % (36*C*b/DELTA))


def differences():
    # Reconstruct an exact target in 90-digit arithmetic. Perturb just one mean.
    from decimal import Decimal as D, localcontext
    with localcontext() as ctx:
        ctx.prec = 90
        c, delta, jitter = D(str(C)), D("1e-8"), D("1e-6")
        g = -6*c
        for label in ("0", "-0.5", "-2", "-0.99", "-1.01"):
            target = D(label)*delta
            j = (g - target)/6
            a = (1+jitter-j.exp()).sqrt()
            mu = ((1+a)/(1-a)).ln()/2

            def score(u):
                t = (2*u).exp()
                y = (t-1)/(t+1)
                lp = g - (5*j + (1-y*y+jitter).ln())
                return -lp * (6*g/(lp+delta))

            b = 2*a*(1-a*a)/(1-a*a+jitter)
            derivative = -6*g*delta*b/(target+delta)**2
            need(abs(score(mu) + 6*g*target/(target+delta)) < D("1e-65"), "target")
            for step in (D("1e-21"), D("1e-23")):
                central = (score(mu+step)-score(mu-step))/(2*step)
                need(abs(central/derivative-1) < D("1e-20"), "finite difference")
            print("90-digit construction, L/delta", label, "S, numerical derivative",
                  float(score(mu)), float(central))


def probes():
    rows = numeric("probes.csv", "case device bits version d mu logstd noise action G L S d_mu d_logstd", 4)
    need(set(rows) == set(product(range(1, 13), (0, 1), (32, 64), range(4))), "probe grid")
    for i, values in enumerate(prescribed(), 1):
        d, m, ls, eps = values
        for dev, bits, v in product((0, 1), (32, 64), range(4)):
            dim, mu, t, z, a, g, lp, s, dm, dl = rows[i, dev, bits, v]
            tol = 1e-10 if bits == 64 else 8e-6
            need((d, eps) == (dim, z), i)
            close(mu, m, tol)
            close(t, ls, tol)
            noise = z*math.exp(t)
            close(a, math.tanh(mu + noise), tol)
            close(g, d*(-z*z/2 - t - C), tol)
            j = d * math.log(max(0, 1 - a*a) + 1e-6)
            close(lp, g - j, tol)
            b = 2*a*(1-a*a)/(1-a*a+1e-6)
            if v == 0:
                # Use observed L in this ill-conditioned ratio. L itself is checked above.
                ratio = lp / (lp + DELTA)
                k = -d*g*DELTA/(lp + DELTA)**2
                close(s, -d*g*ratio, tol)
                # In case 8, two large FP32 terms cancel in the backward pass.
                grad_tol = (0.004 if i == 8 else 5e-5) if bits == 32 else 1e-9
                close(dm, k*b, grad_tol)
                close(dl, d*ratio + k*(b*noise-1), grad_tol)
            else:
                legacy_c = math.log(2*math.pi)/2 if v == 3 else C
                close(s, -d*(g+d*C-legacy_c)+j, tol)
                close(dm, -b, tol)
                close(dl, d - b*noise, tol)
            need(rows[i, dev, bits, 0][:7] == rows[i, dev, bits, v][:7], "non-target change")
            if v == 2:
                for x, y in zip(rows[i, dev, bits, 1][7:], (s, dm, dl)):
                    close(x, y, tol)
    # The finite controls below are about a single draw, not a policy entropy.
    close(rows[2, 0, 64, 0][7], 33.0817866, 1e-8)
    close(-6*rows[2, 0, 64, 0][6], -62.317902, 1e-7)
    close(rows[4, 0, 64, 0][7], -33.0818, 2e-5)
    close(rows[5, 0, 64, 0][7], 66.1636, 2e-5)
    for dev in (0, 1):
        for bits in (64, 32):
            r = rows[3, dev, bits, 0]
            print("device", dev, "bits", bits, "target zero, actual L, S, d_mu", *r[6:9])
    print("probes", len(rows), "checked")


def suite():
    keys = {(test, bits, time, dim, multi) for test, bits, (dim, multi)
            in product(range(3), (32, 64), ((1, 0), (3, 0), (6, 0), (3, 1)))
            for time in ((0, 1) if test == 0 else (1,))}
    for v in (0, 1):
        rows = numeric(f"test{v}.csv", "test bits time_batch dim multi passed", 5)
        need(set(rows) == keys, "suite grid")
        for key, (result,) in rows.items():
            need(result == int(bool(v) or key[0] == 2), key)
        print("PR95 suite, variant", v, "passed", int(sum(x[0] for x in rows.values())), "/ 32")


def returns():
    eps = numeric("episodes.csv", "task seed version step updates ep length reward", 6)
    checkpoints = numeric("points.csv", "task seed version step updates mean", 5)
    pairs = numeric("pairs.csv", "task seed step base proposal delta", 3)
    summary = numeric("summary.csv", "task step seeds base proposal mean_delta median_delta "
                      "sd_delta lo hi positive", 2)
    sensitivity = numeric("omit_one.csv", "task omit base proposal delta", 2)
    need(len(sensitivity) == 15, "leave-one-out checks")
    need((len(eps), len(checkpoints), len(pairs), len(summary)) == (930, 186, 90, 18), "counts")
    result = {}
    for key, s in product(RUNS, STEPS):
        point = (*key, s, max(0, s - 1))
        acc = 0.0
        for i in SEEDS:
            length, reward = eps[(*point, i)]
            need(length == 500 and 0 <= reward <= 1000, "episode")
            need(reward == single(reward), "reward precision")
            if s == 0 or key[-1] == 2:
                need(eps[(*point, i)] == eps[(*key[:2], 0, *point[3:], i)], "paired control")
            acc = single(acc + reward)
        expected = single(acc / 5)
        need(checkpoints[point] == [expected], (point, "mean"))
        result[(*key, s)] = expected
    for task, s in product(TASKS, STEPS):
        base, other, deltas = [], [], []
        for k in SEEDS:
            x, y = (result[task, k, v, s] for v in (0, 1))
            need(pairs[task, k, s] == [x, y, y-x], "pair")
            base.append(x)
            other.append(y)
            deltas.append(y-x)
        stats = [5, mean(base), mean(other), mean(deltas), median(deltas), stdev(deltas),
                 min(deltas), max(deltas), sum(d > 0 for d in deltas)]
        for x, y in zip(summary[task, s], stats, strict=True):
            close(x, y)
        if s == 50000:
            subset = []
            for k in SEEDS:
                for j, data in enumerate([base, other, deltas]):
                    target = (sum(data)-data[k-1])/4
                    close(sensitivity[task, k][j], target)
                subset.append(sensitivity[task, k][2])
            print("omit one at a time", task, min(subset), max(subset))
            print("task", task, "endpoints", *(round(x, 5) for x in stats),
                  "deltas", *(round(x, 5) for x in deltas))
    for v in (0, 1):
        items = [eps[3, k, v, 50000, 49999, t][1] for k in SEEDS for t in SEEDS]
        need(len(items) == 25 and all(x.is_integer() for x in items), "reacher endpoints")
        print("reacher-easy version", v, "zero endpoints /25", items.count(0),
              "median across 25 episodes", median(items))
    a, b = [[eps[3, 1, v, 50000, 49999, t][1] for t in SEEDS] for v in (0, 1)]
    print("reacher-easy seed 1 end", a, b, "contributions to mean change",
          [(y-x)/5 for x, y in zip(a, b)])
    print("episode rows", len(eps), "including 30 in a separate A/A repeat")


def states():
    digests = manifest("states.sha256")
    names = ["model-" + str(x) for x in STEPS] + ["warm-2501", "eval-resets",
                                                 "final-after-extra-step"]
    need(len(digests) == len(names)*len(RUNS), "hash count")
    for task, k, v in RUNS:
        for tag in names:
            a = digests[f"{task}-{k}-0/{tag}"]
            b = digests[f"{task}-{k}-{v}/{tag}"]
            control = tag in ("model-0", "warm-2501", "eval-resets")
            need((a == b) == (v != 1 or control), (task, k, v, tag))
    for task in TASKS:
        for tag in ("model-0", "warm-2501"):
            need(len({digests[f"{task}-{k}-0/{tag}"] for k in SEEDS}) == 5, "seed diversity")
    print("initial, warm-up and evaluation-reset digests agree across each pair")


def resets():
    headers = "task seed step ep ordinal dim " + " ".join(f"x{i}" for i in range(24))
    data = numeric("resets.csv", headers, 4)
    need(len(data) == 525, "reset table size")
    digests = manifest("states.sha256")
    total = 0
    for task, seed in product(TASKS, SEEDS):
        ordinary, shifted = sha256(), sha256()
        width = (17, 24, 6)[task-1]
        distances = []
        for t, step in enumerate(STEPS):
            for ep in range(0 if step else 1, 6):
                rank, n, *x = data.pop((task, seed, step, ep))
                need(n == width and rank == 25*t+ep-1, "reset sequence")
                need(len(x) == 24 and not any(x[width:]), "reset padding")
                obs = struct.pack(f"<{width}f", *x[:width])
                if ep:
                    ordinary.update(obs)
                    total += 1
                if not step or ep < 5:
                    shifted.update(obs)
                if ep and task == 3 and step == 50000:
                    distances.append(math.hypot(*struct.unpack("<6f", obs)[2:4]))
        if distances:
            print("reacher-easy seed", seed, "final initial distances", *distances)
        for j, k, v in RUNS:
            if (j, k) == (task, seed):
                expected = digests[f"{task}-{seed}-{v}/eval-resets"]
                need(ordinary.hexdigest() == expected != shifted.hexdigest(), "reset digest")
    need(not data and total == 450, "initial observations")
    print("450 initial observations, 15 matching reset streams, none match after one omission")


def actor():
    data = {}
    for task in TASKS:
        rows = numeric(f"actor{task}.csv", "task seed version end updates draws min_abs_L min_abs_den "
                       "zeros le_1em6 le_1em4 le_1em2 min_S max_S avg_S avg_H max_grad clip_count bad", 4)
        need(all(k[0] == task for k in rows), "wrong task")
        data.update(rows)
    need(len(data) == 3100, "actor rows")
    for key, end in product(RUNS, range(500, 50001, 500)):
        row = data[(*key, end)]
        n, count, lp, den, z, c6, c4, c2, lo, hi, s, h, gn, clips, bad = row
        need(n == 500 and count == n * 64 * 4 and bad == 0, "draw counts or nonfinite data")
        need(0 <= z <= c6 <= c4 <= c2 <= count and 0 <= clips <= n, "threshold counts")
        need(all(x.is_integer() for x in (z, c6, c4, c2, clips)), "integer counts")
        need(lp >= 0 and den >= 0 and abs(lp-den) <= DELTA * 2.1, "denominator")
        need((z > 0) == (lp == 0) and (gn > 20) == (clips > 0), "trigger")
        for t, c in ((1e-6, c6), (1e-4, c4), (1e-2, c2)):
            need((den <= single(t)) == (c > 0), "min vs count")
        need(gn >= 0 and lo <= s <= hi, "actor range")
        if key[-1] == 2:
            need(row == data[(1, 1, 0, end)], "repeat gradients")
    for v in (0, 1):
        rows = [r for k, r in data.items() if k[2] == v]
        sums = [int(sum(r[i] for r in rows)) for i in (0, 1, 4, 5, 6, 7, 13, 14)]
        need(sums[:2] == [750000, 192000000], "sample total")
        print("version", v, "updates, draws, zeros, near counts, clips, bad:", sums,
              "min |L|, |L+delta|", *(min(x[i] for x in rows) for i in (2, 3)),
              "max preclip norm", max(x[12] for x in rows))

    repeat_trials(data)


def repeat_trials(initial):
    points = numeric("points.csv", "task seed version step updates mean", 5)
    pairs = numeric("pairs.csv", "task seed step base proposal delta", 3)
    original = numeric("episodes.csv", "task seed version step updates ep length reward", 6)
    eps = numeric("repeat_episodes.csv", "repeat version step updates ep length reward", 5)
    p = numeric("repeat_points.csv", "repeat version step updates mean", 4)
    seg = numeric("repeat_actor.csv", "repeat version end updates draws min_abs_L min_abs_den "
                  "zeros le_1em6 le_1em4 le_1em2 min_S max_S avg_S avg_H max_grad clip_count bad", 3)
    digests = manifest("repeat_states.sha256")
    first = manifest("states.sha256")
    names = ["model-" + str(x) for x in STEPS] + ["warm-2501", "eval-resets",
                                                 "final-after-extra-step"]
    need((len(eps), len(p), len(seg), len(digests)) == (180, 36, 600, 54), "repeat data")
    outcomes = {(0, v): points[3, 3, v, 50000, 49999][0] for v in range(2)}
    signatures = {}
    for rep, v in product((1, 2, 3), range(2)):
        same = [digests[f"{rep}-{v}/{k}"] == first[f"3-3-{v}/{k}"] for k in names]
        need(same[0] and same[6] and same[7], "starting conditions")
        trajectory = []
        different = []
        for t in STEPS:
            s = max(0, t-1)
            acc = 0.0
            for e in range(1, 6):
                row = eps[rep, v, t, s, e]
                need(row[0] == 500 and row[1].is_integer() and 0 <= row[1] <= 1000,
                     "repeat reward")
                acc += row[1]
                if row != original[3, 3, v, t, s, e]:
                    different.append(t)
            need(p[rep, v, t, s] == [single(acc/5)], "repeat mean")
            trajectory.append(single(acc/5))
        outcomes[rep, v] = trajectory[-1]
        need(0 not in different, "starting evaluations")
        differ = []
        for end in range(500, 50001, 500):
            row = seg[rep, v, end]
            n, count, lp, den, z, c6, c4, c2, lo, hi, s, h, gn, clips, bad = row
            need(n == 500 and count == 128000 and bad == 0, "repeat samples")
            need(0 <= z <= c6 <= c4 <= c2 <= count and 0 <= clips <= n, "threshold counts")
            need(all(x.is_integer() for x in (z, c6, c4, c2, clips)), "integer counts")
            need(lp >= 0 and den >= 0 and abs(lp-den) <= DELTA * 2.1, "denominator")
            need((z > 0) == (lp == 0) and (gn > 20) == (clips > 0), "trigger")
            need(gn >= 0 and lo <= s <= hi, "actor range")
            for t, c in ((1e-6, c6), (1e-4, c4), (1e-2, c2)):
                need((den <= single(t)) == (c > 0), "min vs count")
            if row != initial[3, 3, v, end]:
                differ.append(end)
        signatures[rep, v] = [
            {k[2:]: x for k, x in tab.items() if k[:2] == (rep, v)}
            for tab in (p, eps, seg)
        ] + [[digests[f"{rep}-{v}/{k}"] for k in names]]
        print("repeat", rep, v, "same hashes", sum(same), "first different end, eval",
              min(differ, default=-1), min(different, default=-1), trajectory)
    for v in (0, 1):
        print("matching additional runs (points, episodes, actor, states), variant", v,
              [signatures[1, v] == signatures[r, v] for r in (2, 3)])
    rest = sum(pairs[3, s, 50000][2] for s in SEEDS if s != 3)
    for rep in range(4):
        d = outcomes[rep, 1] - outcomes[rep, 0]
        print("repeat", rep, "pair and sensitivity", d, (rest+d)/5)
    all_d = [outcomes[j, 1]-outcomes[i, 0] for i,j in product(range(4), repeat=2)]
    print("range across all combinations", min(all_d), max(all_d))
    near = numeric("nearest.csv", "repeat update pos draws ties dim G L den S below raw grad move", 2)
    changes = numeric("alternatives.csv", "repeat update mode grad dgrad cos_grad move dmove cos_move", 3)
    need(len(near) == 1000 and len(changes) == 3000, "trace rows")
    for group in (near, changes):
        need({k[0] for k in group} == {1, 3}, "diagnostic repeats")
        print("single-step records agree",
              {k[1:]: x for k, x in group.items() if k[0] == 1} ==
              {k[1:]: x for k, x in group.items() if k[0] == 3})
    for rep in (1, 3):
        print("replay", rep)
        late(seg[rep, 0, 40000], {(k,): x for (r, k), x in near.items() if r == rep},
             {(k, m): x for (r, k, m), x in changes.items() if r == rep})


def late(ref, near, changes):
    segment = range(39501, 40001)
    need(set(near) == set(product(segment)), "trace bounds")
    need(set(changes) == set(product(segment, (1, 2, 3))), "alternatives")
    for (k,), row in near.items():
        pos, n, ties, d, g, lp, den, scaled, below, raw, norm, move = row
        need(n == 256 and d == 2 and 0 <= pos < n and 1 <= ties <= n, "position")
        need(all(x.is_integer() for x in (pos, ties, below)), "integer observation")
        divisor = single(lp + single(DELTA))
        need(abs(divisor) == den and den > 0, "denominator at each update")
        need(0 <= below <= n and (den <= single(1e-4)) == (below > 0), "small count")
        close(single(-lp * single(d*g/divisor)), scaled, 4e-7)
        need(min(raw, norm, move) > 0, "nonzero")
        close(raw/norm, 1., 5e-6)
        for mode in (1, 2, 3):
            x = changes[k, mode]
            for base, (length, change, cosine) in [(norm, x[:3]), (move, x[3:])]:
                need(length > 0 and change >= 0 and abs(cosine) < 1 + 1e-10, "lengths")
                size = max(base, length)
                close((change/size)**2,
                      (base/size)**2 + (length/size)**2 - 2*cosine*base*length/size**2)
    minimum = min(segment, key=lambda k: near[k,][6])
    maximum = max(segment, key=lambda k: near[k,][9])
    need(ref[3] == near[minimum,][6], "minimum")
    need(ref[12] == near[maximum,][9], "maximum")
    need(sum(x[8] for x in near.values()) == ref[6], "small values")
    print("minimum denominator and maximum gradient at", minimum, maximum)
    for k in sorted({minimum, maximum}):
        print("baseline", k, *near[k,])
        for mode in (1, 2, 3):
            print("comparison", k, mode, *changes[k, mode])
    for mode in (1, 2, 3):
        print("mode", mode, "median relative changes, gradient and displacement",
              *(median(changes[k, mode][j]/near[k,][b] for k in segment)
                for j, b in ((1, 10), (4, 11))))


def seeding():
    # Separate learner and Gym seeding, and compare the learner with/without observers.
    rows = numeric("action_seed.csv", "run space_seed observed step reward", 4)
    rewards = []
    for i in range(5):
        group = (i, int(i >= 2), int(i >= 3))
        rewards.append([rows[(*group, t)][0] for t in (0, 3500)])
    need(len(rows) == 10 and len({x for x, y in rewards}) == 1, "pilot start")
    need(rewards[2] == rewards[3] == rewards[4], "pilot observation control")
    print("pilot seed 99, 3500 endpoint by run", [v for _, v in rewards])


def matched_gradients():
    gradients = numeric("gradients.csv", "task update draws raw norm0 norm1 entropy0 entropy1 "
                        "change ratio cosine clip", 2)
    need(len(gradients) == 1500, "gradients")
    for task in TASKS:
        ratios, angles, norms = [], [], []
        clips = 0
        actors = numeric(f"actor{task}.csv", "task seed version end updates draws min_abs_L "
                         "min_abs_den zeros le_1em6 le_1em4 le_1em2 min_S max_S avg_S avg_H "
                         "max_grad clip_count bad", 4)
        for u in range(1, 501):
            n, raw, a, b, e0, e1, diff, f, cos, clip = gradients[task, u]
            need(n == 256 and a > 0 and b > 0 and min(raw, e0, e1, diff) >= 0,
                 "matched input")
            need(abs(a - raw) <= 5e-6 * max(a, 1e-8), "gradient norm")
            need(abs(e1 - e0) <= diff + 1e-12 and diff <= e1 + e0 + 1e-12,
                 "entropy gradient norms")
            need((raw > 20) == bool(clip) and clip in (0, 1), "clipping")
            close(f, diff/a)
            close(cos, (a*a + b*b - diff*diff)/(2*a*b))
            need(-1.000000001 <= cos <= 1.000000001, "cosine")
            ratios.append(f)
            angles.append(cos)
            norms.append(raw)
            clips += clip
        first = actors[task, 1, 0, 500]
        need(first[12] == max(norms) and first[13] == clips, "first update segment")
        print("task", task, "first 500, relative change min median max",
              min(ratios), median(ratios), max(ratios), "min cosine", min(angles))


def direct():
    separate = numeric("gradients.csv", "task update draws raw norm0 norm1 entropy0 entropy1 "
                       "change ratio cosine clip", 2)
    actual = numeric("direct.csv", "task update draws norm0 norm1 change ratio cosine clip0 clip1", 2)
    need(set(separate) == set(actual) and len(actual) == 1500, "same updates")
    for task in TASKS:
        ratios, cosines, magnitudes, changes, errors = [], [], [], [], []
        for index in range(1, 501):
            n, a, b, dx, fraction, cosine, c0, c1 = actual[task, index]
            nn, raw, x, y, e0, e1, change, ratio, angle, clip = separate[task, index]
            need(a == x and n == nn == 256 and min(a, b) > 0, "matched main gradient")
            need(clip == c0 == int(a > 20) and c1 == int(b > 20), "direct clipping")
            need(abs(a-b)-1e-14 <= dx <= a+b+1e-14, "triangle")
            close(fraction, dx/a)
            close(cosine, (a*a+b*b-dx*dx)/(2*a*b))
            need(abs(cosine) <= 1.000000001, "angle")
            need((cosine < 0) == (angle < 0), "same direction classification")
            magnitudes.append(a)
            changes.append(dx)
            errors.append([abs(fraction-ratio), abs(cosine-angle)])
            ratios.append(fraction)
            cosines.append(cosine)
        print("task", task, "gradients at fixed state, medians: base, difference, ratio, cosine",
              median(magnitudes), median(changes), median(ratios), median(cosines))
        print("negative dot products", sum(x < 0 for x in cosines), "larger changes",
              sum(x > 1 for x in ratios), "max differences from additive calculation",
              *map(max, zip(*errors)))
        ranked = sorted(zip(magnitudes, range(1, 501), cosines))
        need(ranked[249][0] < ranked[250][0], "distinct halves")
        print("negative dots by main gradient length (lower and upper 250)",
              *[sum(z < 0 for _, _, z in group) for group in (ranked[:250], ranked[250:])])


if __name__ == "__main__":
    integrity()
    ratios()
    differences()
    probes()
    suite()
    seeding()
    matched_gradients()
    direct()
    states()
    resets()
    returns()
    actor()
    print("PASS")
