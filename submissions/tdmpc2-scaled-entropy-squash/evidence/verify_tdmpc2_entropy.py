#!/usr/bin/env python3
"""Verify TD-MPC2 WorldModel.pi scaled_entropy cancellation and pole behavior.

Usage:
  python verify_tdmpc2_entropy.py --repo-path /path/to/tdmpc2 --csv verify_results.csv
  python verify_tdmpc2_entropy.py --csv verify_results.csv   # standalone fallback

License: MITNC-1.0 (No Claude)
"""

from __future__ import annotations

import argparse
import csv
import math as pymath
import pathlib
import sys
import torch
import torch.nn.functional as F


EXPECTED_SNIPPETS = {
    168: "log_prob = math.gaussian_logprob(eps, log_std)",
    172: "scaled_log_prob = log_prob * size",
    176: "mean, action, log_prob = math.squash(mean, action, log_prob)",
    178: "entropy_scale = scaled_log_prob / (log_prob + 1e-8)",
    183: '"entropy": -log_prob,',
    184: '"scaled_entropy": -log_prob * entropy_scale,',
}


def load_tdmpc2_math(repo_path: str | None):
    """Import official tdmpc2/common/math.py when --repo-path is provided."""
    if repo_path:
        repo = pathlib.Path(repo_path).resolve()
        wm_path = repo / "tdmpc2" / "common" / "world_model.py"
        lines = wm_path.read_text(encoding="utf-8").splitlines()
        for lineno, snippet in EXPECTED_SNIPPETS.items():
            actual = lines[lineno - 1].strip()
            if snippet not in actual:
                raise AssertionError(
                    f"world_model.py:{lineno} mismatch: expected {snippet!r}, got {actual!r}"
                )
        sys.path.insert(0, str(repo / "tdmpc2"))
        from common import math as td_math  # type: ignore

        return td_math.gaussian_logprob, td_math.squash, "official_repo_math_py"

    # Standalone copy of tdmpc2/common/math.py L16-29 @ 332f19e4
    def gaussian_logprob(eps, log_std):
        residual = -0.5 * eps.pow(2) - log_std
        log_prob = residual - 0.9189385175704956
        return log_prob.sum(-1, keepdim=True)

    def squash(mu, pi, log_pi):
        mu = torch.tanh(mu)
        pi = torch.tanh(pi)
        squashed_pi = torch.log(F.relu(1 - pi.pow(2)) + 1e-6)
        log_pi = log_pi - squashed_pi.sum(-1, keepdim=True)
        return mu, pi, log_pi

    return gaussian_logprob, squash, "standalone_copy"


def run_case(
    gaussian_logprob,
    squash,
    case_id: str,
    d: int,
    mu_val: float,
    log_std_val: float,
    eps_val: float,
    dtype: torch.dtype,
):
    mean = torch.full((1, d), mu_val, dtype=dtype, requires_grad=True)
    log_std = torch.full((1, d), log_std_val, dtype=dtype, requires_grad=True)
    eps = torch.full((1, d), eps_val, dtype=dtype)

    # Verbatim arithmetic from tdmpc2/common/world_model.py L168-184 @ 332f19e4
    log_prob_pre = gaussian_logprob(eps, log_std)
    size = eps.shape[-1]
    scaled_log_prob = log_prob_pre * size
    action = mean + eps * log_std.exp()
    _, sq_action, log_prob_post = squash(mean, action, log_prob_pre)
    entropy_scale = scaled_log_prob / (log_prob_post + 1e-8)
    entropy = -log_prob_post
    scaled_entropy = -log_prob_post * entropy_scale

    # Pre-refactor (commit fb07cda, prior to 32fc2bdf) formula
    residual_pre = (-0.5 * eps.pow(2) - log_std).sum(-1, keepdim=True)
    log_pi_fb07cda = (residual_pre - 0.5 * 1.8378770351409912) * size
    sq_fb07cda = torch.log(F.relu(1 - sq_action.pow(2)) + 1e-6).sum(-1, keepdim=True)
    entropy_fb07cda = -(log_pi_fb07cda - sq_fb07cda)

    g_code_mu, g_code_ls = torch.autograd.grad(
        scaled_entropy, (mean, log_std), retain_graph=True
    )
    g_ent_mu, g_ent_ls = torch.autograd.grad(
        entropy, (mean, log_std), retain_graph=True
    )
    g_pre_mu, g_pre_ls = torch.autograd.grad(
        entropy_fb07cda, (mean, log_std), retain_graph=True
    )

    return {
        "case": case_id,
        "dtype": str(dtype).replace("torch.", ""),
        "d": d,
        "mu": f"{mu_val:.6f}",
        "log_std": f"{log_std_val:.6f}",
        "eps": f"{eps_val:.6f}",
        "tanh_u": f"{sq_action[0, 0].item():.6f}",
        "L0_pre_squash": f"{log_prob_pre.item():.6f}",
        "L1_post_squash": f"{log_prob_post.item():.6f}",
        "entropy_logged": f"{entropy.item():.6f}",
        "pre_refactor_fb07cda": f"{entropy_fb07cda.item():.6f}",
        "scaled_entropy_332f19e": f"{scaled_entropy.item():.6f}",
        "d_entropy_dmu": f"{g_ent_mu[0, 0].item():.6e}",
        "d_pre_refactor_dmu": f"{g_pre_mu[0, 0].item():.6e}",
        "d_scaled_entropy_dmu": f"{g_code_mu[0, 0].item():.6e}",
        "d_entropy_dlogstd": f"{g_ent_ls[0, 0].item():.6e}",
        "d_scaled_entropy_dlogstd": f"{g_code_ls[0, 0].item():.6e}",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-path", default=None, help="Path to cloned nicklashansen/tdmpc2")
    parser.add_argument("--csv", default=None, help="Optional CSV output path")
    args = parser.parse_args()

    gaussian_logprob, squash, mode = load_tdmpc2_math(args.repo_path)
    print(f"Verification mode: {mode} | torch {torch.__version__}")

    # Exact pole where L1 + 1e-8 = 0 for d=1, log_std=0, eps=0
    target_sech2 = pymath.exp(-0.9189385175704956 + 1e-8) - 1e-6
    u_pole = pymath.atanh(pymath.sqrt(1.0 - target_sech2))

    specs = [
        ("control_d1_mu0", 1, 0.0, 0.0, 0.0, torch.float32),
        ("saturation_d1_mu2", 1, 2.0, 0.0, 0.0, torch.float32),
        ("saturation_d1_mu5", 1, 5.0, 0.0, 0.0, torch.float32),
        ("large_std_d1_ls1_eps1", 1, 0.0, 1.0, 1.0, torch.float32),
        ("near_pole_d1_f32", 1, 1.033443, 0.0, 0.0, torch.float32),
        ("near_pole_d1_f64_minus", 1, u_pole - 1e-6, 0.0, 0.0, torch.float64),
        ("near_pole_d1_f64_plus", 1, u_pole + 1e-6, 0.0, 0.0, torch.float64),
        ("dog_run_d38_mu0", 38, 0.0, 0.0, 0.0, torch.float32),
        ("dog_run_d38_mu2", 38, 2.0, 0.0, 0.0, torch.float32),
    ]

    rows = [run_case(gaussian_logprob, squash, *spec) for spec in specs]

    # Centered finite-difference check at mu=2.0 and u_pole-1e-5 in float64
    h = 1e-7
    for label, x0 in [("mu=2.0", 2.0), ("near_pole", u_pole - 1e-5)]:
        def f_code(x_val):
            m = torch.tensor([[x_val]], dtype=torch.float64)
            ls = torch.tensor([[0.0]], dtype=torch.float64)
            ep = torch.tensor([[0.0]], dtype=torch.float64)
            l0 = gaussian_logprob(ep, ls)
            _, _, l1 = squash(m, m + ep * ls.exp(), l0)
            return (-l1 * (l0 / (l1 + 1e-8))).item()

        m = torch.tensor([[x0]], dtype=torch.float64, requires_grad=True)
        ls = torch.tensor([[0.0]], dtype=torch.float64)
        ep = torch.tensor([[0.0]], dtype=torch.float64)
        l0 = gaussian_logprob(ep, ls)
        _, _, l1 = squash(m, m + ep * ls.exp(), l0)
        se = -l1 * (l0 / (l1 + 1e-8))
        (ag,) = torch.autograd.grad(se, (m,))
        fd = (f_code(x0 + h) - f_code(x0 - h)) / (2 * h)
        print(f"FD check ({label}, h={h}): autograd={ag.item():+.6e}, centered_fd={fd:+.6e}")

    for r in rows:
        print(
            f"{r['case']:24s} ({r['dtype']:7s}, d={r['d']:2d}): "
            f"tanh={r['tanh_u']} | logged={r['entropy_logged']} | pre={r['pre_refactor_fb07cda']} | "
            f"code={r['scaled_entropy_332f19e']} | d_ent/dmu={r['d_entropy_dmu']} | d_code/dmu={r['d_scaled_entropy_dmu']}"
        )

    if args.csv:
        out_path = pathlib.Path(args.csv)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with out_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        print(f"Wrote {len(rows)} rows to {out_path}")


if __name__ == "__main__":
    main()
