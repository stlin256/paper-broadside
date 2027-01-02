"""Standalone zero-dependency verification of Arena-Hard-Auto style-control offset.

Checks the mathematical discrepancy between:
  - Paper (arXiv:2406.11939v2, Appendix A.2): asks "What would the preference be
    if everyone has the same style?" using normalized style differences in a
    Bradley-Terry logistic regression.
  - Code (lmarena/arena-hard-auto @ 48e797c1eea94d4307f4fe2af00cc2e21cbfd10f,
    show_result.py:149-174, 201-212 and utils/math_utils.py:66-80, 246-280):
    mean-centers features Z_mc = (Z - mean(Z)) / std(Z) on one-sided
    (candidate=+1, fixed baseline=-1) rows before fitting unregularized BT loss
    and reporting sigmoid(beta_m - beta_b).

Usage (Python 3.9+, stdlib only, offline):
  python3 -I verify_arena_hard_style_control.py
  python3 -I verify_arena_hard_style_control.py --repo-path /path/to/arena-hard-auto

Default mode runs synthetic normal control, minimal counterexamples, and the
scaling-only invariance check without reading any external files. Passing
--repo-path also evaluates the bundled data/arena-hard-v2.0/ subset
(hard_prompt, gemini-2.5 and gpt-4.1 judges, baseline o3-mini-2025-01-31)
and an appended exact clone of the baseline.
"""

import argparse
import json
import math
import statistics
from pathlib import Path

LABEL_TO_SCORE = {
    "A>B": [1.0],
    "A>>B": [1.0] * 3,
    "A=B": [0.5],
    "A<<B": [0.0] * 3,
    "A<B": [0.0],
    "B>A": [0.0],
    "B>>A": [0.0] * 3,
    "B=A": [0.5],
    "B<<A": [1.0] * 3,
    "B<A": [1.0],
}

BASELINES = {
    "hard_prompt": "o3-mini-2025-01-31",
}


def sigmoid(x: float) -> float:
    if x >= 0:
        z = math.exp(-x)
        return 1.0 / (1.0 + z)
    z = math.exp(x)
    return z / (1.0 + z)


def solve_linear(A, b):
    """Gaussian elimination with partial pivoting."""
    n = len(b)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(M[r][col]))
        M[col], M[piv] = M[piv], M[col]
        d = M[col][col]
        if abs(d) < 1e-15:
            raise ValueError(f"Singular Hessian at column {col}")
        for j in range(col, n + 1):
            M[col][j] /= d
        for r in range(n):
            if r != col:
                f = M[r][col]
                for j in range(col, n + 1):
                    M[r][j] -= f * M[col][j]
    return [M[i][n] for i in range(n)]


def fit_bt_style(model_indices, style_rows, outcomes, num_models, max_iter=60, tol=1e-12):
    """Exact Newton MLE of unregularized Bradley-Terry with style features.

    Fixing beta_baseline = 0 is exact because every row compares one candidate
    model (+1) against the same fixed baseline (-1).
    """
    S = len(style_rows[0]) if style_rows else 0
    P = num_models + S
    w = [0.0] * P
    N = len(outcomes)

    def nll(wv):
        s = 0.0
        for i in range(N):
            z = wv[model_indices[i]]
            sr = style_rows[i]
            for j in range(S):
                z += wv[num_models + j] * sr[j]
            y = outcomes[i]
            if z > 0:
                s += z + math.log1p(math.exp(-z)) - y * z
            else:
                s += math.log1p(math.exp(z)) - y * z
        return s

    for _ in range(max_iter):
        g = [0.0] * P
        H = [[0.0] * P for _ in range(P)]
        for i in range(N):
            mi = model_indices[i]
            sr = style_rows[i]
            z = w[mi]
            for j in range(S):
                z += w[num_models + j] * sr[j]
            p = sigmoid(z)
            diff = p - outcomes[i]
            wt = max(p * (1.0 - p), 1e-12)

            g[mi] += diff
            H[mi][mi] += wt
            for j in range(S):
                sj = sr[j]
                idx = num_models + j
                g[idx] += diff * sj
                H[mi][idx] += wt * sj
                H[idx][mi] += wt * sj
                for k in range(j, S):
                    val = wt * sj * sr[k]
                    H[idx][num_models + k] += val
                    if k != j:
                        H[num_models + k][idx] += val

        if max(abs(x) for x in g) < tol:
            break
        for j in range(P):
            H[j][j] += 1e-12
        step = solve_linear(H, g)
        cur = nll(w)
        alpha = 1.0
        while alpha > 1e-8:
            wn = [w[j] - alpha * step[j] for j in range(P)]
            if nll(wn) <= cur + 1e-12:
                w = wn
                break
            alpha *= 0.5
        if max(abs(alpha * s) for s in step) < tol:
            break

    return w[:num_models], w[num_models:]


def normalize_features(raw_rows, mode="mean_center"):
    """mode: 'mean_center' ((Z-mu)/sigma), 'scale_only' (Z/sigma), or 'raw' (Z)."""
    S = len(raw_rows[0])
    means = [statistics.mean(r[j] for r in raw_rows) for j in range(S)]
    stds = [statistics.stdev(r[j] for r in raw_rows) for j in range(S)]
    out = []
    for r in raw_rows:
        if mode == "mean_center":
            out.append([(r[j] - means[j]) / stds[j] for j in range(S)])
        elif mode == "scale_only":
            out.append([r[j] / stds[j] for j in range(S)])
        elif mode == "raw":
            out.append(list(r))
        else:
            raise ValueError(f"Unknown mode: {mode}")
    return out, means, stds


def run_synthetic():
    print("=" * 72)
    print("PART 1: SYNTHETIC NORMAL CONTROL & MINIMAL COUNTEREXAMPLES")
    print("=" * 72)
    gamma_true = 3.0

    def make_dataset(models_spec):
        names = [m[0] for m in models_spec]
        m_idx, raw_rows, ys = [], [], []
        for idx, (_, beta, ds) in enumerate(models_spec):
            for d in ds:
                m_idx.append(idx)
                raw_rows.append([d])
                ys.append(sigmoid(beta + gamma_true * d))
        return names, m_idx, raw_rows, ys

    def report(label, spec):
        names, m_idx, raw_rows, ys = make_dataset(spec)
        z_mc, means, stds = normalize_features(raw_rows, "mean_center")
        z_eq, _, _ = normalize_features(raw_rows, "scale_only")
        z_raw, _, _ = normalize_features(raw_rows, "raw")
        beta_mc, g_mc = fit_bt_style(m_idx, z_mc, ys, len(names))
        beta_eq, g_eq = fit_bt_style(m_idx, z_eq, ys, len(names))
        beta_raw, g_raw = fit_bt_style(m_idx, z_raw, ys, len(names))
        max_scale_diff = max(abs(beta_eq[i] - beta_raw[i]) for i in range(len(names)))
        shift_cf = g_mc[0] * means[0] / stds[0]

        print(f"\n[{label}]")
        print(
            f"  pool mean(d)={means[0]:+.6f}, std(d)={stds[0]:.6f}, "
            f"gamma_raw={g_raw[0]:.6f}, gamma_mc={g_mc[0]:.6f}"
        )
        print(f"  closed-form shift gamma_mc * mean(d) / std(d) = {shift_cf:+.6f}")
        print(f"  scaling-only check max |beta_scale_only - beta_raw| = {max_scale_diff:.2e}")
        for i, name in enumerate(names):
            wr_mc = 100.0 * sigmoid(beta_mc[i])
            wr_eq = 100.0 * sigmoid(beta_eq[i])
            dlogit = beta_mc[i] - beta_eq[i]
            print(
                f"  {name:14s}: equal-style={wr_eq:6.2f}%  mean-centered={wr_mc:6.2f}%  "
                f"diff={wr_mc - wr_eq:+6.2f} pp  dlogit={dlogit:+.6f}"
            )
        pw_diff = (beta_mc[0] - beta_mc[1]) - (beta_eq[0] - beta_eq[1])
        print(f"  pairwise logit diff ({names[0]} - {names[1]}) change: {pw_diff:+.2e}")

    report(
        "CONTROL (balanced pool, mean(d) = 0)",
        [
            ("clone", 0.0, [0.0, 0.0]),
            ("short_strong", 0.2, [-0.5, -0.3]),
            ("long_weak", -0.2, [0.3, 0.5]),
        ],
    )
    report(
        "COUNTEREXAMPLE A (verbose pool, mean(d) = +0.28)",
        [
            ("clone", 0.0, [0.0, 0.0]),
            ("short_strong", 0.2, [-0.5, -0.3]),
            ("long_weak", -0.2, [0.3, 0.5]),
            ("verbose_extra", 0.0, [0.7, 0.7, 0.7, 0.7]),
        ],
    )
    report(
        "COUNTEREXAMPLE B (concise pool, mean(d) = -0.28)",
        [
            ("clone", 0.0, [0.0, 0.0]),
            ("short_strong", 0.2, [-0.5, -0.3]),
            ("long_weak", -0.2, [0.3, 0.5]),
            ("concise_extra", 0.0, [-0.7, -0.7, -0.7, -0.7]),
        ],
    )


def load_real_dataset(base_data: Path, benchmark: str, judge: str, category: str):
    meta = {}
    ans_dir = base_data / benchmark / "model_answer"
    for fn in sorted(ans_dir.glob("*.jsonl")):
        with open(fn, encoding="utf-8") as f:
            for line in f:
                row = json.loads(line)
                meta.setdefault(row["model"], {})[row["uid"]] = row["metadata"]

    def feat_vec(md):
        return [
            float(v) if isinstance(v, int) else float(sum(v.values()))
            for _, v in md.items()
        ]

    baseline = BASELINES[category]
    j_dir = base_data / benchmark / "model_judgment" / judge
    model_names, model_indices, raw_rows, outcomes = [], [], [], []
    null_count = 0

    for fn in sorted(j_dir.glob("*.jsonl")):
        with open(fn, encoding="utf-8") as f:
            for line in f:
                row = json.loads(line)
                if row["category"] != category:
                    continue
                games = row["games"]
                if (
                    games[0] is None
                    or games[1] is None
                    or games[0]["score"] is None
                    or games[1]["score"] is None
                ):
                    null_count += 1
                    continue
                model = row["model"]
                uid = row["uid"]
                if model not in model_names:
                    model_names.append(model)
                mi = model_names.index(model)

                mv = feat_vec(meta[model][uid])
                bv = feat_vec(meta[baseline][uid])
                len_feat = (mv[0] - bv[0]) / (mv[0] + bv[0])
                m_md = [mv[j] / (mv[0] + 1.0) for j in range(1, len(mv))]
                b_md = [bv[j] / (bv[0] + 1.0) for j in range(1, len(bv))]
                md_feats = [
                    (m_md[j] - b_md[j]) / (m_md[j] + b_md[j] + 1.0)
                    for j in range(len(m_md))
                ]
                fvec = [len_feat] + md_feats

                scores = LABEL_TO_SCORE[games[1]["score"]] + [
                    1.0 - s for s in LABEL_TO_SCORE[games[0]["score"]]
                ]
                for s in scores:
                    model_indices.append(mi)
                    raw_rows.append(fvec)
                    outcomes.append(s)

    return model_names, model_indices, raw_rows, outcomes, null_count


def run_real(repo_path: Path):
    base_data = repo_path / "data"
    print("\n" + "=" * 72)
    print("PART 2: BUNDLED ARENA-HARD-v2.0 DATA (hard_prompt)")
    print("=" * 72)
    for judge in ("gemini-2.5", "gpt-4.1"):
        names, m_idx, raw_rows, ys, nulls = load_real_dataset(
            base_data, "arena-hard-v2.0", judge, "hard_prompt"
        )
        z_mc, means, stds = normalize_features(raw_rows, "mean_center")
        z_eq, _, _ = normalize_features(raw_rows, "scale_only")
        z_raw, _, _ = normalize_features(raw_rows, "raw")
        beta_mc, g_mc = fit_bt_style(m_idx, z_mc, ys, len(names))
        beta_eq, _ = fit_bt_style(m_idx, z_eq, ys, len(names))
        beta_raw, _ = fit_bt_style(m_idx, z_raw, ys, len(names))
        max_scale_diff = max(abs(beta_eq[i] - beta_raw[i]) for i in range(len(names)))
        shift_cf = sum(g_mc[j] * means[j] / stds[j] for j in range(len(means)))

        print(
            f"\n[judge={judge} | baseline=o3-mini-2025-01-31 | "
            f"battles={len(ys)} | nulls_in_category={nulls}]"
        )
        print(
            "  means [len, hdr, list, bold]: "
            + ", ".join(f"{m:+.5f}" for m in means)
        )
        print(
            "  stds  [len, hdr, list, bold]: "
            + ", ".join(f"{s:.5f}" for s in stds)
        )
        print(
            "  gamma_mc                    : "
            + ", ".join(f"{g:+.5f}" for g in g_mc)
        )
        print(f"  closed-form global logit shift = {shift_cf:+.6f}")
        print(f"  scaling-only check max |beta_scale_only - beta_raw| = {max_scale_diff:.2e}")
        for i, name in enumerate(names):
            wr_mc = 100.0 * sigmoid(beta_mc[i])
            wr_eq = 100.0 * sigmoid(beta_eq[i])
            dlogit = beta_mc[i] - beta_eq[i]
            print(
                f"  {name:20s}: equal-style={wr_eq:6.2f}%  mean-centered={wr_mc:6.2f}%  "
                f"diff={wr_mc - wr_eq:+6.2f} pp  dlogit={dlogit:+.6f}"
            )
        pw_diff = (beta_mc[0] - beta_mc[1]) - (beta_eq[0] - beta_eq[1])
        print(f"  pairwise logit diff ({names[0]} - {names[1]}) change: {pw_diff:+.2e}")

        # Exact baseline-clone injection check on gemini-2.5
        if judge == "gemini-2.5":
            clone_idx = len(names)
            c_names = names + ["baseline_clone"]
            c_m_idx = m_idx + [clone_idx, clone_idx]
            c_raw = raw_rows + [[0.0] * 4, [0.0] * 4]
            c_ys = ys + [0.5, 0.5]
            cz_mc, cmeans, cstds = normalize_features(c_raw, "mean_center")
            cz_eq, _, _ = normalize_features(c_raw, "scale_only")
            cb_mc, cg_mc = fit_bt_style(c_m_idx, cz_mc, c_ys, len(c_names))
            cb_eq, _ = fit_bt_style(c_m_idx, cz_eq, c_ys, len(c_names))
            c_shift = sum(cg_mc[j] * cmeans[j] / cstds[j] for j in range(len(cmeans)))
            print(
                f"  [+exact baseline_clone (Z=0, y=0.5)] "
                f"equal-style={100.0 * sigmoid(cb_eq[-1]):.4f}%  "
                f"mean-centered={100.0 * sigmoid(cb_mc[-1]):.4f}%  "
                f"dlogit={cb_mc[-1] - cb_eq[-1]:+.6f}  "
                f"closed-form={c_shift:+.6f}"
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repo-path",
        type=Path,
        default=None,
        help="Optional local path to lmarena/arena-hard-auto checkout (for bundled v2.0 check).",
    )
    args = parser.parse_args()
    run_synthetic()
    if args.repo_path is not None:
        run_real(args.repo_path)


if __name__ == "__main__":
    main()
