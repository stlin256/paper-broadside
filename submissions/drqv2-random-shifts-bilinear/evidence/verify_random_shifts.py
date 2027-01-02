#!/usr/bin/env python3
"""Verification script for DrQ-v2 RandomShiftsAug (drqv2.py:14-45).

Target paper:
  Mastering Visual Continuous Control: Improved Data-Augmented Reinforcement Learning
  (Yarats, Fergus, Lazaric & Pinto, ICLR 2022, arXiv:2107.09645v1)
Target repository commit:
  https://github.com/facebookresearch/drqv2
  commit c0c650b76c6e5d22a7eb5f2edffd1440fe94f8ef

Usage:
  1) Direct upstream PyTorch execution (reads drqv2.py from a local checkout of
     the pinned commit, verifies its SHA-256 digest, extracts RandomShiftsAug
     verbatim via AST, and runs it in PyTorch):
       python verify_random_shifts.py --repo-dir /path/to/drqv2
  2) Standalone mode (uses PyTorch if installed; otherwise runs exact pure-Python
     IEEE 754 float32 reproduction of PyTorch GridSampler.h:33 align_corners=False):
       python verify_random_shifts.py
  3) Optionally write machine-readable summary JSON:
       python verify_random_shifts.py --json results.json

License: MITNC-1.0 (No Claude)
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import math
import pathlib
import struct
import sys
from typing import Any

try:
    import torch  # type: ignore
    import torch.nn as nn  # type: ignore
    import torch.nn.functional as F  # type: ignore

    HAS_TORCH = True
    TORCH_VERSION = getattr(torch, "__version__", "unknown")
except ImportError:
    torch = None
    nn = None
    F = None
    HAS_TORCH = False
    TORCH_VERSION = None

PINNED_COMMIT = "c0c650b76c6e5d22a7eb5f2edffd1440fe94f8ef"
EXPECTED_DRQV2_SHA256 = (
    "e946bf201f6bb3587d0fba20a88b8afca407c5eb6099f7a2283596ae7b6c6273"
)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def f32(val: float) -> float:
    """Round a Python float to IEEE 754 binary32."""
    return struct.unpack("<f", struct.pack("<f", float(val)))[0]


def pure_grid_sample_2d_bilinear(
    padded_img: list[list[float]],
    grid_x: list[list[float]],
    grid_y: list[list[float]],
    align_corners: bool = False,
) -> list[list[float]]:
    """Exact pure-Python mirror of PyTorch GridSampler.h:26-35 + bilinear kernel."""
    H = len(padded_img)
    W = len(padded_img[0])
    out_h = len(grid_x)
    out_w = len(grid_x[0])

    def unnorm(coord: float, size: int) -> float:
        c = f32(coord)
        if align_corners:
            return f32(f32(f32(c + 1.0) * 0.5) * float(size - 1))
        return f32(f32(f32(f32(c + 1.0) * float(size)) - 1.0) * 0.5)

    def get_px(iy: int, ix: int) -> float:
        if 0 <= iy < H and 0 <= ix < W:
            return f32(padded_img[iy][ix])
        return 0.0

    out: list[list[float]] = []
    for r in range(out_h):
        row: list[float] = []
        for c in range(out_w):
            ix = unnorm(grid_x[r][c], W)
            iy = unnorm(grid_y[r][c], H)
            ix_nw = math.floor(ix)
            iy_nw = math.floor(iy)
            ix_ne = ix_nw + 1
            iy_ne = iy_nw
            ix_sw = ix_nw
            iy_sw = iy_nw + 1
            ix_se = ix_nw + 1
            iy_se = iy_nw + 1

            nw = f32(f32(ix_se - ix) * f32(iy_se - iy))
            ne = f32(f32(ix - ix_sw) * f32(iy_sw - iy))
            sw = f32(f32(ix_ne - ix) * f32(iy - iy_ne))
            se = f32(f32(ix - ix_nw) * f32(iy - iy_nw))

            val = f32(
                f32(get_px(iy_nw, ix_nw) * nw)
                + f32(get_px(iy_ne, ix_ne) * ne)
                + f32(get_px(iy_sw, ix_sw) * sw)
                + f32(get_px(iy_se, ix_se) * se)
            )
            row.append(val)
        out.append(row)
    return out


def pad_replicate_2d(img: list[list[float]], pad: int) -> list[list[float]]:
    h = len(img)
    w = len(img[0])
    out: list[list[float]] = []
    for r in range(-pad, h + pad):
        rr = min(max(r, 0), h - 1)
        row = [img[rr][min(max(c, 0), w - 1)] for c in range(-pad, w + pad)]
        out.append(row)
    return out


def make_checkerboard(h: int, high: float) -> list[list[float]]:
    return [[high if (r + c) % 2 == 0 else 0.0 for c in range(h)] for r in range(h)]


def load_upstream_random_shifts(repo_dir: pathlib.Path) -> tuple[Any, dict[str, Any]]:
    """Load, hash-verify, and extract RandomShiftsAug verbatim from drqv2.py:14-45."""
    if not HAS_TORCH:
        raise RuntimeError("--repo-dir verbatim execution requires PyTorch.")

    drq_path = repo_dir / "drqv2.py"
    src = drq_path.read_text(encoding="utf-8")
    digest = sha256_text(src)
    if digest != EXPECTED_DRQV2_SHA256:
        raise ValueError(
            f"drqv2.py sha256 mismatch: got {digest}, expected {EXPECTED_DRQV2_SHA256}"
        )

    tree = ast.parse(src)
    cls_seg = None
    span = None
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == "RandomShiftsAug":
            cls_seg = ast.get_source_segment(src, node)
            span = [node.lineno, node.end_lineno]
            break
    assert cls_seg is not None and span is not None

    ns: dict[str, Any] = {"torch": torch, "nn": nn, "F": F}
    exec(cls_seg, ns)
    return ns["RandomShiftsAug"], {
        "drqv2_sha256": digest,
        "class_lines": span,
    }


def make_drqv2_grid_torch(h: int, pad: int, sx: float, sy: float, dtype: Any):
    """Exact coordinate construction from drqv2.py:24-41 with explicit shift (sx, sy)."""
    H = h + 2 * pad
    eps = 1.0 / H
    arange = torch.linspace(-1.0 + eps, 1.0 - eps, H, dtype=dtype)[:h]
    arange = arange.unsqueeze(0).repeat(h, 1).unsqueeze(2)
    base_grid = torch.cat([arange, arange.transpose(1, 0)], dim=2).unsqueeze(0)
    shift = torch.tensor([[[[sx, sy]]]], dtype=dtype) * (2.0 / H)
    return base_grid + shift


def four_neighbor_avg_torch(x_pad: Any, h: int, sx: int, sy: int) -> Any:
    """Average of 4 nearest pixels centered at (sx + 0.5, sy + 0.5)."""
    p00 = x_pad[:, :, sy : sy + h, sx : sx + h]
    p01 = x_pad[:, :, sy : sy + h, sx + 1 : sx + 1 + h]
    p10 = x_pad[:, :, sy + 1 : sy + 1 + h, sx : sx + h]
    p11 = x_pad[:, :, sy + 1 : sy + 1 + h, sx + 1 : sx + 1 + h]
    return 0.25 * (p00 + p01 + p10 + p11)


def run_torch_verification(aug_cls: Any | None, meta: dict[str, Any] | None) -> dict[str, Any]:
    """Run exact verification using PyTorch F.grid_sample and verbatim RandomShiftsAug."""
    mode = "upstream_verbatim_pytorch" if aug_cls is not None else "standalone_pytorch"
    if aug_cls is None:
        # Standalone mirror identical to drqv2.py:14-45
        class _MirrorRandomShiftsAug(nn.Module):
            def __init__(self, pad: int) -> None:
                super().__init__()
                self.pad = pad

            def forward(self, x: Any) -> Any:
                n, c, h, w = x.size()
                assert h == w
                padding = tuple([self.pad] * 4)
                x = F.pad(x, padding, "replicate")
                eps = 1.0 / (h + 2 * self.pad)
                arange = torch.linspace(
                    -1.0 + eps, 1.0 - eps, h + 2 * self.pad, device=x.device, dtype=x.dtype
                )[:h]
                arange = arange.unsqueeze(0).repeat(h, 1).unsqueeze(2)
                base_grid = torch.cat([arange, arange.transpose(1, 0)], dim=2)
                base_grid = base_grid.unsqueeze(0).repeat(n, 1, 1, 1)
                shift = torch.randint(
                    0, 2 * self.pad + 1, size=(n, 1, 1, 2), device=x.device, dtype=x.dtype
                )
                shift *= 2.0 / (h + 2 * self.pad)
                grid = base_grid + shift
                return F.grid_sample(x, grid, padding_mode="zeros", align_corners=False)

        aug_cls = _MirrorRandomShiftsAug

    # 1. Minimal 4x4 checkerboard (0 / 100), pad=2 (H=8, exact power of 2!)
    # In padded 8x8: original top-left (0,0) starts at padded (2,2), so interior is [2..5, 2..5].
    # At shift sx=sy=2 (zero displacement), output (0,0) samples padded (2,2)=100;
    # at half-pixel shift sx=sy=2.5, output (0,0) samples padded (2.5,2.5)=50.0 (exact 4-neighbor avg).
    h_min, pad_min = 4, 2
    H_min = h_min + 2 * pad_min
    cb4 = torch.tensor(make_checkerboard(h_min, 100.0), dtype=torch.float32).view(1, 1, h_min, h_min)
    cb4_pad = F.pad(cb4, (pad_min,) * 4, "replicate")
    avg4_s2 = four_neighbor_avg_torch(cb4_pad, h_min, 2, 2)
    crop4_s2 = cb4_pad[:, :, 2 : 2 + h_min, 2 : 2 + h_min]

    # Normal control: half-pixel shift sx=sy=2.5 -> u = k + 2.5 -> exact 4-pixel average
    grid_half_s2 = make_drqv2_grid_torch(h_min, pad_min, 2.5, 2.5, torch.float32)
    out_half_s2 = F.grid_sample(cb4_pad, grid_half_s2, padding_mode="zeros", align_corners=False)

    # Counterexample: DrQ-v2 integer shift sx=sy=2 -> u = k + 2 -> exact integer crop
    grid_int_s2 = make_drqv2_grid_torch(h_min, pad_min, 2.0, 2.0, torch.float32)
    out_int_s2 = F.grid_sample(cb4_pad, grid_int_s2, padding_mode="zeros", align_corners=False)

    minimal_result = {
        "h": h_min,
        "pad": pad_min,
        "padded_size": H_min,
        "eps": 1.0 / H_min,
        "shift_step": 2.0 / H_min,
        "control_half_pixel_s2_5": {
            "grid_00": [float(grid_half_s2[0, 0, 0, 0]), float(grid_half_s2[0, 0, 0, 1])],
            "unnorm_00": [
                float(((grid_half_s2[0, 0, 0, 0] + 1) * H_min - 1) / 2),
                float(((grid_half_s2[0, 0, 0, 1] + 1) * H_min - 1) / 2),
            ],
            "out_pixel_00": float(out_half_s2[0, 0, 0, 0]),
            "out_interior_3x3_all_50": bool(torch.allclose(out_half_s2[0, 0, :3, :3], torch.full((3, 3), 50.0))),
            "max_abs_diff_vs_4neighbor_avg": float((out_half_s2 - avg4_s2).abs().max().item()),
        },
        "drqv2_integer_s2": {
            "grid_00": [float(grid_int_s2[0, 0, 0, 0]), float(grid_int_s2[0, 0, 0, 1])],
            "unnorm_00": [
                float(((grid_int_s2[0, 0, 0, 0] + 1) * H_min - 1) / 2),
                float(((grid_int_s2[0, 0, 0, 1] + 1) * H_min - 1) / 2),
            ],
            "out_pixel_00": float(out_int_s2[0, 0, 0, 0]),
            "max_abs_diff_vs_integer_crop": float((out_int_s2 - crop4_s2).abs().max().item()),
            "max_abs_diff_vs_4neighbor_avg": float((out_int_s2 - avg4_s2).abs().max().item()),
        },
    }

    # 2. Exact paper DMC setting: h=84, pad=4 (H=92), frame_stack=3 (9 channels), uint8 [0..255] -> float32
    h_dmc, pad_dmc = 84, 4
    H_dmc = h_dmc + 2 * pad_dmc
    cb84 = torch.tensor(make_checkerboard(h_dmc, 255.0), dtype=torch.float32).view(1, 1, h_dmc, h_dmc)
    cb84_pad = F.pad(cb84, (pad_dmc,) * 4, "replicate")
    cb84_pad_f64 = cb84_pad.double()

    gen = torch.Generator().manual_seed(2021)
    rand84 = torch.randint(0, 256, (1, 9, h_dmc, h_dmc), generator=gen).float()
    rand84_pad = F.pad(rand84, (pad_dmc,) * 4, "replicate")

    max_coord_err_f32 = 0.0
    min_primary_w_f32 = 1.0
    max_coord_err_f64 = 0.0
    max_cb84_vs_crop = 0.0
    max_cb84_vs_crop_f64 = 0.0
    max_rand84_vs_crop = 0.0
    max_rand84_vs_crop_enc = 0.0
    cb84_vs_avg4_interior = 0.0
    for sy in range(2 * pad_dmc + 1):
        for sx in range(2 * pad_dmc + 1):
            g = make_drqv2_grid_torch(h_dmc, pad_dmc, float(sx), float(sy), torch.float32)
            ux = ((g[0, :, :, 0] + 1.0) * H_dmc - 1.0) * 0.5
            uy = ((g[0, :, :, 1] + 1.0) * H_dmc - 1.0) * 0.5
            ex = torch.arange(h_dmc, dtype=torch.float32).unsqueeze(0).repeat(h_dmc, 1) + sx
            ey = torch.arange(h_dmc, dtype=torch.float32).unsqueeze(1).repeat(1, h_dmc) + sy
            err_x = (ux - ex).abs()
            err_y = (uy - ey).abs()
            max_coord_err_f32 = max(max_coord_err_f32, float(err_x.max()), float(err_y.max()))
            w_p = ((1.0 - err_x) * (1.0 - err_y)).min().item()
            min_primary_w_f32 = min(min_primary_w_f32, float(w_p))

            out_cb = F.grid_sample(cb84_pad, g, padding_mode="zeros", align_corners=False)
            crop_cb = cb84_pad[:, :, sy : sy + h_dmc, sx : sx + h_dmc]
            max_cb84_vs_crop = max(max_cb84_vs_crop, float((out_cb - crop_cb).abs().max()))

            # float64 control proving the float32 residual is purely binary32 rounding of 1/92
            g64 = make_drqv2_grid_torch(h_dmc, pad_dmc, float(sx), float(sy), torch.float64)
            ux64 = ((g64[0, :, :, 0] + 1.0) * H_dmc - 1.0) * 0.5
            uy64 = ((g64[0, :, :, 1] + 1.0) * H_dmc - 1.0) * 0.5
            ex64 = torch.arange(h_dmc, dtype=torch.float64).unsqueeze(0).repeat(h_dmc, 1) + sx
            ey64 = torch.arange(h_dmc, dtype=torch.float64).unsqueeze(1).repeat(1, h_dmc) + sy
            max_coord_err_f64 = max(
                max_coord_err_f64,
                float((ux64 - ex64).abs().max()),
                float((uy64 - ey64).abs().max()),
            )
            out_cb64 = F.grid_sample(cb84_pad_f64, g64, padding_mode="zeros", align_corners=False)
            crop_cb64 = cb84_pad_f64[:, :, sy : sy + h_dmc, sx : sx + h_dmc]
            max_cb84_vs_crop_f64 = max(
                max_cb84_vs_crop_f64, float((out_cb64 - crop_cb64).abs().max())
            )

            out_r = F.grid_sample(rand84_pad, g, padding_mode="zeros", align_corners=False)
            crop_r = rand84_pad[:, :, sy : sy + h_dmc, sx : sx + h_dmc]
            diff_r = float((out_r - crop_r).abs().max())
            max_rand84_vs_crop = max(max_rand84_vs_crop, diff_r)
            # After Encoder.forward normalization obs / 255.0 - 0.5 (drqv2.py:64)
            diff_enc = float(((out_r / 255.0 - 0.5) - (crop_r / 255.0 - 0.5)).abs().max())
            max_rand84_vs_crop_enc = max(max_rand84_vs_crop_enc, diff_enc)

            if sx == 4 and sy == 4:
                # Zero-shift crop interior vs 4-neighbor average on checkerboard
                avg_cb = four_neighbor_avg_torch(cb84_pad, h_dmc, 4, 4)
                cb84_vs_avg4_interior = float((out_cb[:, :, :83, :83] - avg_cb[:, :, :83, :83]).abs().max())

    # 2b. Unmodified verbatim RandomShiftsAug(pad=4) on batch_size=256 (config.yaml:21)
    torch.manual_seed(2021)
    aug = aug_cls(pad=4)
    batch_size = 256
    batch_in = rand84.repeat(batch_size, 1, 1, 1)
    batch_out = aug(batch_in)
    # Precompute all 81 exact integer crops for matching
    all_crops = [
        rand84_pad[0, :, sy : sy + h_dmc, sx : sx + h_dmc]
        for sy in range(9)
        for sx in range(9)
    ]
    all_crops_t = torch.stack(all_crops, dim=0)  # (81, 9, 84, 84)
    matched_count = 0
    max_batch_crop_diff = 0.0
    matched_shifts: set[int] = set()
    for i in range(batch_size):
        diffs = (all_crops_t - batch_out[i].unsqueeze(0)).abs().amax(dim=(1, 2, 3))
        best_idx = int(torch.argmin(diffs).item())
        best_diff = float(diffs[best_idx].item())
        max_batch_crop_diff = max(max_batch_crop_diff, best_diff)
        if best_diff < 1e-2:
            matched_count += 1
            matched_shifts.add(best_idx)

    # 3. Counter-evidence comparisons:
    # (a) align_corners=True with same grid (causes edge/center distortion, NOT uniform 4-neighbor avg)
    g_s4 = make_drqv2_grid_torch(h_dmc, pad_dmc, 4.0, 4.0, torch.float32)
    out_ac_true = F.grid_sample(cb84_pad, g_s4, padding_mode="zeros", align_corners=True)
    ux_ac_true = ((g_s4[0, 0, :, 0] + 1.0) * 0.5) * (H_dmc - 1)
    # At center k=41 (padded 45), check fractional offset vs edge k=0 (padded 4)
    ac_true_edge_u = float(ux_ac_true[0].item())
    ac_true_center_u = float(ux_ac_true[41].item())
    ac_true_edge_px = float(out_ac_true[0, 0, 0, 0].item())
    ac_true_center_px = float(out_ac_true[0, 0, 41, 41].item())

    # (b) Continuous uniform shift (torch.rand * 2*pad) -> genuine sub-pixel bilinear interpolation
    torch.manual_seed(2021)
    cont_shift = torch.rand(1, 1, 1, 2) * (2 * pad_dmc) * (2.0 / H_dmc)
    g_cont = make_drqv2_grid_torch(h_dmc, pad_dmc, 0.0, 0.0, torch.float32) + cont_shift
    out_cont = F.grid_sample(cb84_pad, g_cont, padding_mode="zeros", align_corners=False)
    # Find nearest integer crop diff for continuous shift
    all_cb_crops = torch.stack(
        [cb84_pad[0, :, sy : sy + h_dmc, sx : sx + h_dmc] for sy in range(9) for sx in range(9)],
        dim=0,
    )
    cont_min_diff_vs_any_int_crop = float(
        (all_cb_crops - out_cont[0].unsqueeze(0)).abs().amax(dim=(1, 2, 3)).min().item()
    )

    # (c) Gradient check: obs from replay buffer has requires_grad=False
    grad_required = bool(batch_out.requires_grad)

    # 4. Secondary check: Eq. (3) in arXiv:2107.09645v1 p.5 vs utils.py:137
    def eq3_paper(t: float, T: float = 500000.0, s_init: float = 1.0, s_final: float = 0.1) -> float:
        return s_init + (1.0 - min(t / T, 1.0)) * (s_final - s_init)

    def schedule_code(t: float, T: float = 500000.0, s_init: float = 1.0, s_final: float = 0.1) -> float:
        mix = min(max(t / T, 0.0), 1.0)
        return (1.0 - mix) * s_init + mix * s_final

    return {
        "pinned_commit": PINNED_COMMIT,
        "execution_mode": mode,
        "python_version": sys.version.split()[0],
        "torch_version": TORCH_VERSION,
        "verified_upstream": meta,
        "minimal_4x4_pad2": minimal_result,
        "dmc_84x84_pad4_all_81_shifts": {
            "h": h_dmc,
            "pad": pad_dmc,
            "padded_size": H_dmc,
            "max_coord_error_float32": max_coord_err_f32,
            "min_2d_primary_pixel_weight_float32": min_primary_w_f32,
            "max_coord_error_float64": max_coord_err_f64,
            "checkerboard_max_abs_diff_vs_integer_crop_0_255": max_cb84_vs_crop,
            "checkerboard_max_abs_diff_vs_integer_crop_float64": max_cb84_vs_crop_f64,
            "random_9ch_max_abs_diff_vs_integer_crop_0_255": max_rand84_vs_crop,
            "random_9ch_max_abs_diff_after_encoder_norm": max_rand84_vs_crop_enc,
            "checkerboard_interior_diff_vs_4neighbor_avg_0_255": cb84_vs_avg4_interior,
            "checkerboard_interior_diff_vs_4neighbor_avg_after_norm": cb84_vs_avg4_interior / 255.0,
        },
        "verbatim_unmodified_batch256": {
            "batch_size": batch_size,
            "matched_exact_integer_crop_count": matched_count,
            "distinct_shifts_observed_out_of_81": len(matched_shifts),
            "max_abs_diff_vs_matched_integer_crop_0_255": max_batch_crop_diff,
            "max_abs_diff_after_encoder_norm": max_batch_crop_diff / 255.0,
            "output_requires_grad": grad_required,
        },
        "counter_evidence_alternatives": {
            "align_corners_true_edge_u": ac_true_edge_u,
            "align_corners_true_center_u": ac_true_center_u,
            "align_corners_true_edge_checkerboard_px": ac_true_edge_px,
            "align_corners_true_center_checkerboard_px": ac_true_center_px,
            "continuous_rand_shift_min_diff_vs_any_int_crop_0_255": cont_min_diff_vs_any_int_crop,
        },
        "secondary_note_eq3_noise_schedule": {
            "paper_eq3_t0": eq3_paper(0.0),
            "paper_eq3_tT": eq3_paper(500000.0),
            "code_utils_t0": schedule_code(0.0),
            "code_utils_tT": schedule_code(500000.0),
        },
    }


def run_pure_python_fallback() -> dict[str, Any]:
    """Zero-dependency pure-Python IEEE 754 float32 verification."""
    h_min, pad_min = 4, 2
    H_min = h_min + 2 * pad_min
    cb4 = make_checkerboard(h_min, 100.0)
    cb4_pad = pad_replicate_2d(cb4, pad_min)

    eps = f32(1.0 / H_min)
    step = f32(2.0 / H_min)
    arange = [f32(-1.0 + eps + k * step) for k in range(h_min)]

    def eval_shift(sx: float, sy: float) -> list[list[float]]:
        gx = [[f32(arange[c] + f32(sx * step)) for c in range(h_min)] for _ in range(h_min)]
        gy = [[f32(arange[r] + f32(sy * step)) for _ in range(h_min)] for r in range(h_min)]
        return pure_grid_sample_2d_bilinear(cb4_pad, gx, gy, align_corners=False)

    out_half_s2 = eval_shift(2.5, 2.5)
    out_int_s2 = eval_shift(2.0, 2.0)
    crop_s2 = [cb4_pad[2 + r][2 : 2 + h_min] for r in range(h_min)]
    diff_int = max(
        abs(out_int_s2[r][c] - crop_s2[r][c]) for r in range(h_min) for c in range(h_min)
    )

    # DMC 84x84, pad=4 (H=92) coordinate sweep in IEEE 754 float32
    h_dmc, pad_dmc = 84, 4
    H_dmc = h_dmc + 2 * pad_dmc
    eps_d = f32(1.0 / H_dmc)
    step_d = f32(2.0 / H_dmc)
    a0 = f32(-1.0 + eps_d)
    a_end = f32(1.0 - eps_d)
    arange_d = [f32(a0 + k * (a_end - a0) / (H_dmc - 1)) for k in range(h_dmc)]
    max_coord_err = 0.0
    min_w = 1.0
    for s in range(2 * pad_dmc + 1):
        sh = f32(float(s) * step_d)
        for k in range(h_dmc):
            g = f32(arange_d[k] + sh)
            u = f32(f32(f32(f32(g + 1.0) * float(H_dmc)) - 1.0) * 0.5)
            err = abs(u - (k + s))
            max_coord_err = max(max_coord_err, err)
            min_w = min(min_w, (1.0 - err) ** 2)

    return {
        "pinned_commit": PINNED_COMMIT,
        "execution_mode": "standalone_pure_python_float32",
        "python_version": sys.version.split()[0],
        "torch_version": None,
        "verified_upstream": None,
        "minimal_4x4_pad2": {
            "h": h_min,
            "pad": pad_min,
            "padded_size": H_min,
            "control_half_pixel_s2_5_pixel_00": out_half_s2[0][0],
            "drqv2_integer_s2_pixel_00": out_int_s2[0][0],
            "drqv2_integer_s2_max_diff_vs_crop": diff_int,
        },
        "dmc_84x84_pad4_float32_coords": {
            "max_coord_error_float32": max_coord_err,
            "min_2d_primary_pixel_weight_float32": min_w,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Verify DrQ-v2 RandomShiftsAug (drqv2.py:14-45) bilinear interpolation claim."
    )
    parser.add_argument(
        "--repo-dir",
        type=pathlib.Path,
        default=None,
        help="Optional local path to facebookresearch/drqv2 at commit c0c650b7.",
    )
    parser.add_argument(
        "--json",
        type=pathlib.Path,
        default=None,
        help="Optional path to write JSON verification results.",
    )
    args = parser.parse_args()

    if HAS_TORCH:
        if args.repo_dir is not None:
            aug_cls, meta = load_upstream_random_shifts(args.repo_dir)
        else:
            aug_cls, meta = None, None
        res = run_torch_verification(aug_cls, meta)
    else:
        if args.repo_dir is not None:
            raise RuntimeError("--repo-dir direct execution requires PyTorch.")
        res = run_pure_python_fallback()

    print("DrQ-v2 RandomShiftsAug Bilinear Interpolation Verification")
    print(f"Pinned commit:   {res['pinned_commit']}")
    print(f"Execution mode:  {res['execution_mode']}")
    print(f"Python:          {res['python_version']} | PyTorch: {res['torch_version'] or 'not installed'}")
    if res["verified_upstream"] is not None:
        u = res["verified_upstream"]
        print(f"drqv2.py sha256: {u['drqv2_sha256']}")
        print(f"Extracted lines: drqv2.py:{u['class_lines'][0]}-{u['class_lines'][1]}")
    print()

    if HAS_TORCH:
        m = res["minimal_4x4_pad2"]
        c_hp = m["control_half_pixel_s2_5"]
        c_in = m["drqv2_integer_s2"]
        print("[1] Minimal 4x4 checkerboard (0/100), pad=2 (padded H=8, eps=1/8=0.125, step=2/8=0.25)")
        print(
            f"  Normal control (half-pixel shift s=2.5): grid[0,0]={c_hp['grid_00']} -> u={c_hp['unnorm_00']} "
            f"-> out[0,0]={c_hp['out_pixel_00']:.1f} (interior 3x3 all 50.0: {c_hp['out_interior_3x3_all_50']}; "
            f"max |out - 4-neighbor avg|: {c_hp['max_abs_diff_vs_4neighbor_avg']:.3e})"
        )
        print(
            f"  DrQ-v2 integer shift (s=2):              grid[0,0]={c_in['grid_00']} -> u={c_in['unnorm_00']} "
            f"-> out[0,0]={c_in['out_pixel_00']:.1f} (max |out - integer crop|: {c_in['max_abs_diff_vs_integer_crop']:.3e}; "
            f"max |out - 4-neighbor avg|: {c_in['max_abs_diff_vs_4neighbor_avg']:.1f})"
        )
        print()

        d = res["dmc_84x84_pad4_all_81_shifts"]
        print("[2] Paper DMC config: 84x84, pad=4 (padded H=92), all 9x9=81 integer shifts")
        print(f"  float32 max |u - (k + s)| across 84x84x81 coords:  {d['max_coord_error_float32']:.3e}")
        print(f"  float32 min 2D primary-pixel bilinear weight:      {d['min_2d_primary_pixel_weight_float32']:.8f}")
        print(f"  float64 max |u - (k + s)| (precision control):     {d['max_coord_error_float64']:.3e}")
        print(f"  84x84 checkerboard (0/255) max |aug - int crop|:   {d['checkerboard_max_abs_diff_vs_integer_crop_0_255']:.6f} (float64: {d['checkerboard_max_abs_diff_vs_integer_crop_float64']:.3e})")
        print(f"  9x84x84 random uint8 max |aug - int crop| [0,255]: {d['random_9ch_max_abs_diff_vs_integer_crop_0_255']:.6f}")
        print(f"  9x84x84 random after obs/255-0.5 max diff:         {d['random_9ch_max_abs_diff_after_encoder_norm']:.3e}")
        print(f"  84x84 checkerboard interior |aug - 4-avg| [0,255]: {d['checkerboard_interior_diff_vs_4neighbor_avg_0_255']:.1f} ({d['checkerboard_interior_diff_vs_4neighbor_avg_after_norm']:.4f} normalized)")
        print()

        b = res["verbatim_unmodified_batch256"]
        print(f"[3] Unmodified RandomShiftsAug(pad=4) on batch_size={b['batch_size']} x (9, 84, 84)")
        print(f"  Samples matching an exact integer crop (<1e-2):    {b['matched_exact_integer_crop_count']}/{b['batch_size']}")
        print(f"  Distinct integer shifts observed:                  {b['distinct_shifts_observed_out_of_81']}/81")
        print(f"  Max |aug - matched integer crop| [0,255]:          {b['max_abs_diff_vs_matched_integer_crop_0_255']:.6f} ({b['max_abs_diff_after_encoder_norm']:.3e} after /255)")
        print(f"  Output requires_grad:                              {b['output_requires_grad']}")
        print()

        ce = res["counter_evidence_alternatives"]
        print("[4] Counter-evidence checks (alternative grid / shift variants on 84x84, pad=4)")
        print(f"  align_corners=True (same grid, s=4): edge u={ce['align_corners_true_edge_u']:.4f} (px={ce['align_corners_true_edge_checkerboard_px']:.2f}), center u={ce['align_corners_true_center_u']:.4f} (px={ce['align_corners_true_center_checkerboard_px']:.2f})")
        print(f"  Continuous uniform shift (torch.rand): min |out - any int crop| on 0/255 checkerboard = {ce['continuous_rand_shift_min_diff_vs_any_int_crop_0_255']:.2f}")
        print()

        s3 = res["secondary_note_eq3_noise_schedule"]
        print("[5] Secondary note: arXiv:2107.09645v1 Eq. (3) (p.5) vs utils.py:137")
        print(f"  Paper Eq. (3): sigma(0)={s3['paper_eq3_t0']:.2f}, sigma(T)={s3['paper_eq3_tT']:.2f} (inverted)")
        print(f"  Code utils.py: sigma(0)={s3['code_utils_t0']:.2f}, sigma(T)={s3['code_utils_tT']:.2f} (correct decay)")
    else:
        m = res["minimal_4x4_pad2"]
        d = res["dmc_84x84_pad4_float32_coords"]
        print("[1] Minimal 4x4 checkerboard (0/100), pad=2 (H=8, pure Python IEEE 754 float32)")
        print(f"  Control (s=2.5) pixel[0,0]: {m['control_half_pixel_s2_5_pixel_00']:.1f}")
        print(f"  DrQ-v2  (s=2.0) pixel[0,0]: {m['drqv2_integer_s2_pixel_00']:.1f} (max |out - int crop| = {m['drqv2_integer_s2_max_diff_vs_crop']:.3e})")
        print(f"[2] DMC 84x84, pad=4 (H=92) float32 coords: max |u-(k+s)|={d['max_coord_error_float32']:.3e}, min primary weight={d['min_2d_primary_pixel_weight_float32']:.8f}")

    if args.json is not None:
        args.json.write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"\nWrote JSON results to {args.json.name}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
