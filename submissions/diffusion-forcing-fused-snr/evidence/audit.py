#!/usr/bin/env python3
"""Offline pure-Python verification of Diffusion Forcing Fused SNR reweighting.

Recomputes the exact beta schedules (float64 construction, optional float32
buffer rounding to match torch.register_buffer(..., val.to(torch.float32)))
and the exact Fused SNR loss-weighting formulas from:
  - buoyancy99/diffusion-forcing (main @ 475e0bcab87545e48b24b39fb46a81fe59d80594)
      algorithms/diffusion_forcing/models/diffusion.py:233-269
      algorithms/diffusion_forcing/df_base.py:41,75,172-186
      algorithms/diffusion_forcing/models/utils.py
  - buoyancy99/diffusion-forcing (paper @ dd65516a470b0eda08dcc0f9cb55c87d6527eb9e)
      algorithms/diffusion_forcing/models/diffusion_transition.py:234-253
      algorithms/diffusion_forcing/df_base.py:30,126-135
      algorithms/diffusion_forcing/models/utils.py

No third-party dependencies are required. This is an offline algebraic and
numerical recomputation; it does not run model training or evaluate FVD.
"""

from __future__ import annotations

import argparse
import json
import math
import platform
import struct
import sys


def f32(x: float) -> float:
    """Round a Python float to IEEE-754 binary32 precision."""
    return struct.unpack("f", struct.pack("f", float(x)))[0]


def sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def sigmoid_beta_schedule(
    timesteps: int = 1000,
    start: float = -3.0,
    end: float = 3.0,
    tau: float = 1.0,
) -> list[float]:
    """Matches sigmoid_beta_schedule in models/utils.py (float64 path)."""
    steps = timesteps + 1
    v_start = sigmoid(start / tau)
    v_end = sigmoid(end / tau)
    ac = []
    for i in range(steps):
        t = i / timesteps
        val = (-sigmoid((t * (end - start) + start) / tau) + v_end) / (v_end - v_start)
        ac.append(val)
    ac0 = ac[0]
    ac = [v / ac0 for v in ac]
    betas = []
    for i in range(timesteps):
        b = 1.0 - (ac[i + 1] / ac[i])
        betas.append(min(max(b, 0.0), 0.999))
    return betas


def cosine_beta_schedule(timesteps: int = 1000, s: float = 0.008) -> list[float]:
    """Matches cosine_beta_schedule in models/utils.py (float64 path)."""
    steps = timesteps + 1
    ac = [math.cos(((i / timesteps) + s) / (1.0 + s) * math.pi * 0.5) ** 2 for i in range(steps)]
    ac0 = ac[0]
    ac = [v / ac0 for v in ac]
    betas = []
    for i in range(timesteps):
        b = 1.0 - (ac[i + 1] / ac[i])
        betas.append(min(max(b, 0.0), 0.999))
    return betas


def build_snr_buffers(
    betas: list[float],
    snr_clip: float = 5.0,
    cast_f32: bool = False,
) -> tuple[list[float], list[float]]:
    """Compute snr and clipped_snr buffers matching Diffusion._build_buffer.

    Upstream computes alphas_cumprod, snr = alphas_cumprod / (1 - alphas_cumprod),
    and clipped_snr in float64 first, then casts to float32 inside register_buffer.
    """
    snrs = []
    clipped_snrs = []
    prod = 1.0
    for b in betas:
        prod *= 1.0 - b
        s = prod / (1.0 - prod)
        cs = min(s, snr_clip)
        if cast_f32:
            s = f32(s)
            cs = f32(cs)
        snrs.append(s)
        clipped_snrs.append(cs)
    return snrs, clipped_snrs


def weights_main_branch(
    noise_levels: list[int],
    snrs: list[float],
    clipped_snrs: list[float],
    gamma: float,
    snr_clip: float = 5.0,
    objective: str = "pred_v",
    cast_f32: bool = False,
) -> list[dict[str, float]]:
    """Matches main branch Diffusion.compute_loss_weights (lines 233-269)."""
    r = f32 if cast_f32 else (lambda v: v)
    norm_clipped = [r(clipped_snrs[k] / snr_clip) for k in noise_levels]
    norm_snr = [r(snrs[k] / snr_clip) for k in noise_levels]

    cum = []
    for t in range(len(noise_levels)):
        if t == 0:
            cum.append(norm_clipped[0])
        else:
            cum.append(r(r(gamma * cum[t - 1]) + r(r(1.0 - gamma) * norm_clipped[t])))

    shifted_cum = [0.0] + cum[:-1]
    out = []
    for t, k in enumerate(noise_levels):
        p = r(shifted_cum[t] * gamma)
        clipped_fused = r(1.0 - r(r(1.0 - p) * r(1.0 - norm_clipped[t])))
        fused = r(1.0 - r(r(1.0 - p) * r(1.0 - norm_snr[t])))
        if objective == "pred_noise":
            w = math.nan if (fused == 0.0 and clipped_fused == 0.0) else (math.inf if fused == 0.0 else r(clipped_fused / fused))
        elif objective == "pred_x0":
            w = r(clipped_fused * snr_clip)
        elif objective == "pred_v":
            w = r(r(clipped_fused * snr_clip) / r(r(fused * snr_clip) + 1.0))
        else:
            raise ValueError(f"unknown objective {objective}")
        eff_x0_w = w * (snrs[k] + 1.0) if objective == "pred_v" else (
            w * snrs[k] if objective == "pred_noise" else w
        )
        out.append(
            {
                "t": t,
                "k": k,
                "snr": snrs[k],
                "normalized_snr": norm_snr[t],
                "normalized_clipped_snr": norm_clipped[t],
                "cum_snr_prev": shifted_cum[t],
                "p_term": p,
                "clipped_fused_snr": clipped_fused,
                "fused_snr": fused,
                "fused_snr_times_clip": fused * snr_clip,
                "weight": w,
                "effective_x0_weight": eff_x0_w,
            }
        )
    return out


def weights_paper_branch(
    noise_levels: list[int],
    snrs: list[float],
    clipped_snrs: list[float],
    gamma: float,
    snr_clip: float = 5.0,
    objective: str = "pred_v",
    cast_f32: bool = False,
) -> list[dict[str, float]]:
    """Matches paper branch sequential loop (diffusion_transition.py:234-253)."""
    r = f32 if cast_f32 else (lambda v: v)
    cum_snr = None
    out = []
    for t, k in enumerate(noise_levels):
        norm_clipped = r(clipped_snrs[k] / snr_clip)
        norm_snr = r(snrs[k] / snr_clip)
        if cum_snr is None:
            cum_snr_prev = 0.0
            p = 0.0
            cum_snr_next = norm_clipped
            clipped_fused = norm_clipped
            fused = norm_snr
        else:
            cum_snr_prev = cum_snr
            p = r(cum_snr * gamma)
            cum_snr_next = r(r(cum_snr * gamma) + r(norm_clipped * r(1.0 - gamma)))
            clipped_fused = r(1.0 - r(r(1.0 - p) * r(1.0 - norm_clipped)))
            fused = r(1.0 - r(r(1.0 - p) * r(1.0 - norm_snr)))

        if objective == "pred_noise":
            w = math.nan if (fused == 0.0 and clipped_fused == 0.0) else (math.inf if fused == 0.0 else r(clipped_fused / fused))
        elif objective == "pred_x0":
            w = r(clipped_fused * snr_clip)
        elif objective == "pred_v":
            w = r(r(clipped_fused * snr_clip) / r(r(fused * snr_clip) + 1.0))
        else:
            raise ValueError(f"unknown objective {objective}")
        eff_x0_w = w * (snrs[k] + 1.0) if objective == "pred_v" else (
            w * snrs[k] if objective == "pred_noise" else w
        )
        out.append(
            {
                "t": t,
                "k": k,
                "snr": snrs[k],
                "normalized_snr": norm_snr,
                "normalized_clipped_snr": norm_clipped,
                "cum_snr_prev": cum_snr_prev,
                "p_term": p,
                "clipped_fused_snr": clipped_fused,
                "fused_snr": fused,
                "fused_snr_times_clip": fused * snr_clip,
                "weight": w,
                "effective_x0_weight": eff_x0_w,
            }
        )
        cum_snr = cum_snr_next
    return out


def weights_correct_min_snr_fused(
    noise_levels: list[int],
    snrs: list[float],
    clipped_snrs: list[float],
    gamma: float,
    snr_clip: float = 5.0,
    objective: str = "pred_v",
) -> list[float]:
    """Reference baseline: apply probability fusion only to clipped S_t in [0,1],
    keeping denominator tied to the actual step SNR (or equivalently keeping
    the min-SNR cap in effective x0 space)."""
    norm_clipped = [clipped_snrs[k] / snr_clip for k in noise_levels]
    cum = []
    for t in range(len(noise_levels)):
        if t == 0:
            cum.append(norm_clipped[0])
        else:
            cum.append(gamma * cum[t - 1] + (1.0 - gamma) * norm_clipped[t])
    shifted = [0.0] + cum[:-1]
    ws = []
    for t, k in enumerate(noise_levels):
        s_prime = 1.0 - (1.0 - shifted[t]) * (1.0 - norm_clipped[t])
        if objective == "pred_v":
            ws.append(s_prime * snr_clip / (snrs[k] + 1.0))
        elif objective == "pred_noise":
            ws.append(s_prime * snr_clip / snrs[k])
        elif objective == "pred_x0":
            ws.append(s_prime * snr_clip)
    return ws


def schedule_summary(name: str, betas: list[float], snr_clip: float, cast_f32: bool) -> dict:
    snrs, _ = build_snr_buffers(betas, snr_clip=snr_clip, cast_f32=cast_f32)
    gt5 = [k for k, s in enumerate(snrs) if s > snr_clip]
    probes = {}
    for k in [0, 100, 200, 260, 261, 266, 267, 500, 999]:
        probes[str(k)] = {
            "snr": round(snrs[k], 6),
            "normalized_snr": round(snrs[k] / snr_clip, 6),
            "above_clip": snrs[k] > snr_clip,
        }
    return {
        "schedule": name,
        "precision": "float32" if cast_f32 else "float64",
        "timesteps": len(snrs),
        "snr_clip": snr_clip,
        "count_snr_gt_clip": len(gt5),
        "fraction_snr_gt_clip": round(len(gt5) / len(snrs), 6),
        "range_snr_gt_clip": [gt5[0], gt5[-1]],
        "probes": probes,
    }


def run_config_checks(cfg: dict, snr_clip: float = 5.0) -> dict:
    betas = (
        sigmoid_beta_schedule(1000)
        if cfg["schedule"] == "sigmoid"
        else cosine_beta_schedule(1000)
    )
    gamma = cfg["raw_gamma"] ** cfg["exponent"]

    precision_results = {}
    for cast_f32 in (False, True):
        prec = "float32" if cast_f32 else "float64"
        snrs, clipped = build_snr_buffers(betas, snr_clip=snr_clip, cast_f32=cast_f32)

        cases = []
        for label, k1 in [
            ("normal_control_snr_le_clip", 500),
            ("minimal_counterexample_k100", 100),
            ("counterexample_k200", 200),
            ("boundary_k0", 0),
        ]:
            noisy_main = weights_main_branch([999, k1], snrs, clipped, gamma, snr_clip, "pred_v", cast_f32)
            clean_main = weights_main_branch([0, k1], snrs, clipped, gamma, snr_clip, "pred_v", cast_f32)
            noisy_paper = weights_paper_branch([999, k1], snrs, clipped, gamma, snr_clip, "pred_v", cast_f32)
            clean_paper = weights_paper_branch([0, k1], snrs, clipped, gamma, snr_clip, "pred_v", cast_f32)

            # Assert main and paper branches match exactly at both frames
            for a, b in [(noisy_main[1], noisy_paper[1]), (clean_main[1], clean_paper[1])]:
                assert abs(a["weight"] - b["weight"]) < (1e-6 if cast_f32 else 1e-12), (
                    f"branch mismatch: {a} vs {b}"
                )

            # pred_x0 control (unaffected by unclipped fused_snr)
            noisy_x0 = weights_main_branch([999, k1], snrs, clipped, gamma, snr_clip, "pred_x0", cast_f32)[1]
            clean_x0 = weights_main_branch([0, k1], snrs, clipped, gamma, snr_clip, "pred_x0", cast_f32)[1]

            # pred_noise control (also inflated when SNR > clip)
            noisy_eps = weights_main_branch([999, k1], snrs, clipped, gamma, snr_clip, "pred_noise", cast_f32)[1]
            clean_eps = weights_main_branch([0, k1], snrs, clipped, gamma, snr_clip, "pred_noise", cast_f32)[1]

            # Reference formula using only S_t in [0,1] for fusion while dividing by true SNR_t
            ref_noisy = weights_correct_min_snr_fused([999, k1], snrs, clipped, gamma, snr_clip, "pred_v")[1]
            ref_clean = weights_correct_min_snr_fused([0, k1], snrs, clipped, gamma, snr_clip, "pred_v")[1]

            cases.append(
                {
                    "label": label,
                    "k1": k1,
                    "snr_k1": round(snrs[k1], 6),
                    "s_k1": round(snrs[k1] / snr_clip, 6),
                    "pred_v": {
                        "noisy_prev_k999": {
                            "fused_snr_times_clip": round(noisy_main[1]["fused_snr_times_clip"], 6),
                            "weight": round(noisy_main[1]["weight"], 6),
                            "effective_x0_weight": round(noisy_main[1]["effective_x0_weight"], 6),
                        },
                        "clean_prev_k0": {
                            "fused_snr_times_clip": round(clean_main[1]["fused_snr_times_clip"], 6),
                            "weight": round(clean_main[1]["weight"], 6),
                            "effective_x0_weight": round(clean_main[1]["effective_x0_weight"], 6),
                        },
                        "fused_snr_delta_clean_minus_noisy": round(
                            clean_main[1]["fused_snr_times_clip"] - noisy_main[1]["fused_snr_times_clip"], 6
                        ),
                        "weight_ratio_clean_over_noisy": round(
                            clean_main[1]["weight"] / noisy_main[1]["weight"], 6
                        ),
                        "reference_capped_noisy": round(ref_noisy, 6),
                        "reference_capped_clean": round(ref_clean, 6),
                    },
                    "pred_noise_weight_ratio_clean_over_noisy": round(
                        clean_eps["weight"] / noisy_eps["weight"], 6
                    ),
                    "pred_x0_weight_ratio_clean_over_noisy": round(
                        clean_x0["weight"] / noisy_x0["weight"], 6
                    ),
                }
            )

        # Multi-frame 10-frame video check: 5 clean context frames [0,0,0,0,0] followed by k=100,
        # vs 5 full-noise frames [999,999,999,999,999] followed by k=100.
        seq_clean = [0, 0, 0, 0, 0, 100]
        seq_noisy = [999, 999, 999, 999, 999, 100]
        w_seq_clean = weights_main_branch(seq_clean, snrs, clipped, gamma, snr_clip, "pred_v", cast_f32)[-1]
        w_seq_noisy = weights_main_branch(seq_noisy, snrs, clipped, gamma, snr_clip, "pred_v", cast_f32)[-1]

        precision_results[prec] = {
            "two_frame_cases": cases,
            "six_frame_sequence_check_k100": {
                "noisy_prefix_k999x5_weight": round(w_seq_noisy["weight"], 6),
                "clean_prefix_k0x5_weight": round(w_seq_clean["weight"], 6),
                "ratio": round(w_seq_clean["weight"] / w_seq_noisy["weight"], 6),
                "effective_x0_weight_clean_prefix": round(w_seq_clean["effective_x0_weight"], 6),
            },
        }

    # Verify inversion holds strictly in both precisions
    for prec in ("float64", "float32"):
        by_label = {c["label"]: c for c in precision_results[prec]["two_frame_cases"]}
        assert by_label["normal_control_snr_le_clip"]["pred_v"]["fused_snr_delta_clean_minus_noisy"] > 0
        assert by_label["minimal_counterexample_k100"]["pred_v"]["fused_snr_delta_clean_minus_noisy"] < 0
        assert by_label["minimal_counterexample_k100"]["pred_v"]["weight_ratio_clean_over_noisy"] > 1.0
        assert by_label["boundary_k0"]["pred_v"]["weight_ratio_clean_over_noisy"] > 1.0
        assert by_label["minimal_counterexample_k100"]["pred_x0_weight_ratio_clean_over_noisy"] == 1.0
        assert by_label["boundary_k0"]["pred_x0_weight_ratio_clean_over_noisy"] == 1.0

    return {
        "name": cfg["name"],
        "source": cfg["source"],
        "schedule": cfg["schedule"],
        "raw_cum_snr_decay": cfg["raw_gamma"],
        "exponent_desc": cfg["exponent_desc"],
        "effective_gamma": round(gamma, 8),
        "asymptotic_ratio_ceiling_1_over_1_minus_gamma": round(1.0 / (1.0 - gamma), 6),
        "results": precision_results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, help="Path to write JSON results.")
    args = parser.parse_args()

    snr_clip = 5.0
    sig_betas = sigmoid_beta_schedule(1000)
    cos_betas = cosine_beta_schedule(1000)

    configs = [
        {
            "name": "main_df_video",
            "source": "main @ 475e0bc: configurations/algorithm/df_video.yaml (frame_stack=1, frame_skip=2, beta_schedule=sigmoid, cum_snr_decay=0.96)",
            "schedule": "sigmoid",
            "raw_gamma": 0.96,
            "exponent": 2,
            "exponent_desc": "frame_stack(1) * frame_skip(2) = 2",
        },
        {
            "name": "paper_minecraft",
            "source": "paper @ dd65516: README.md Minecraft command + df_video.yaml (frame_stack=8, beta_schedule=sigmoid, cum_snr_decay=0.96)",
            "schedule": "sigmoid",
            "raw_gamma": 0.96,
            "exponent": 8,
            "exponent_desc": "frame_stack(8) = 8",
        },
        {
            "name": "paper_dmlab_sigmoid",
            "source": "paper @ dd65516: df_video.yaml literal setting (frame_stack=4, beta_schedule=sigmoid, cum_snr_decay=0.8)",
            "schedule": "sigmoid",
            "raw_gamma": 0.8,
            "exponent": 4,
            "exponent_desc": "frame_stack(4) = 4",
        },
        {
            "name": "paper_dmlab_cosine_comment",
            "source": "paper @ dd65516: df_video.yaml comment setting (frame_stack=4, beta_schedule=cosine, cum_snr_decay=0.8)",
            "schedule": "cosine",
            "raw_gamma": 0.8,
            "exponent": 4,
            "exponent_desc": "frame_stack(4) = 4",
        },
    ]

    # Regression check: upstream computes snr in float64 before register_buffer casts to float32.
    cos_ac0 = 1.0 - cos_betas[0]
    cos_snrs_f32, _ = build_snr_buffers(cos_betas, snr_clip=snr_clip, cast_f32=True)
    sig_snrs_f32, _ = build_snr_buffers(sig_betas, snr_clip=snr_clip, cast_f32=True)
    premature_cos_ac0 = f32(cos_ac0)
    premature_cos_snr0 = f32(premature_cos_ac0 / (1.0 - premature_cos_ac0))
    assert cos_snrs_f32[0] == 24221.328125, (
        f"unexpected upstream-order cosine k=0 float32 SNR: {cos_snrs_f32[0]}"
    )

    output = {
        "schema_version": 1,
        "paper": "arXiv:2407.01392v4 (Diffusion Forcing, Appendix D.1/D.3/D.4, pp. 23-24)",
        "upstream_commits": {
            "main": "https://github.com/buoyancy99/diffusion-forcing/commit/475e0bcab87545e48b24b39fb46a81fe59d80594",
            "paper": "https://github.com/buoyancy99/diffusion-forcing/commit/dd65516a470b0eda08dcc0f9cb55c87d6527eb9e",
            "dfot_v2_persistence": "https://github.com/kwsong0113/diffusion-forcing-transformer/commit/530f8bf4db91a21964993f214fa4050dbd529591",
        },
        "method": "pure-Python offline recomputation (no PyTorch runtime, no GPU training, no FVD evaluation)",
        "python_version": platform.python_version(),
        "buffer_order_regression": {
            "note": "Upstream Diffusion._build_buffer computes alphas_cumprod and snr in float64, then casts to float32 inside register_buffer.",
            "cosine_k0_alphas_cumprod_f64": cos_ac0,
            "cosine_k0_upstream_order_f32_snr": cos_snrs_f32[0],
            "cosine_k0_premature_round_f32_snr_contrast": premature_cos_snr0,
            "sigmoid_k0_upstream_order_f32_snr": sig_snrs_f32[0],
        },
        "schedules": {
            "sigmoid_float64": schedule_summary("sigmoid", sig_betas, snr_clip, cast_f32=False),
            "sigmoid_float32": schedule_summary("sigmoid", sig_betas, snr_clip, cast_f32=True),
            "cosine_float64": schedule_summary("cosine", cos_betas, snr_clip, cast_f32=False),
            "cosine_float32": schedule_summary("cosine", cos_betas, snr_clip, cast_f32=True),
        },
        "configs": [run_config_checks(c, snr_clip=snr_clip) for c in configs],
        "assertions": "PASS (main == paper branch; inversion for SNR > 5; normal control increases for SNR <= 5; pred_x0 unaffected; holds in both float64 and float32; cosine k=0 float32 buffer == 24221.328125)",
    }

    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
        f.write("\n")

    print(output["assertions"])


if __name__ == "__main__":
    main()
