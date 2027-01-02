"""Offline verification for SpatialVLA (RSS 2025) get_norm_meshgrid & spatial_embedding_adaption.

Pinned upstream source:
  Repo:   https://github.com/SpatialVLA/SpatialVLA
  Commit: 18fd74b2a633ec8d9ec7aadcd803969555cc9fbd (main; identical file on lerobot@53a59f91)
  File:   model/action_tokenizer.py (lines 372-431)
  SHA256: b6b18eee0320e77156881aea4a92ea5f54dc278d43c1ea72c3a0deaa9d505a31

Zero-dependency Python 3.9+ script (standard library only, no NumPy/SciPy/PyTorch required):
  1. Optionally checks a local copy of model/action_tokenizer.py against the pinned
     SHA-256 and asserts lines 386, 415-416, and 428.
  2. Counts exact coordinate-embedding misalignments caused by np.meshgrid(*bounds)
     defaulting to indexing='xy' instead of indexing='ij':
       - Translation 16x32x8 (padded 18x34x10 vs 34x18x10): 0/4096 interior tokens aligned.
       - Rotation    16x16x16 (padded 18x18x18 transposed): 256/4096 diagonal aligned, 3840/4096 swapped.
  3. Runs exact 1D-edge linear interpolation (mathematically identical to
     scipy.interpolate.griddata(..., method='linear') whenever only one axis shifts
     on a rectilinear grid, independent of Delaunay triangulation):
       - Control 1: Identity shift (new_policy == old_policy) -> 0.0 error under both xy & ij.
       - Minimal Counterexample (m=2, n=3, k=1; padded 4x5x3): theta-only shift turns
         theta-only embedding from 5.0 to 0.0 and hallucinates phi drift 0.0 -> 5.0.
       - Official SpatialVLA 16x32x8 grid with real Gaussian params from
         scripts/gs_spatialvla_plus.json -> scripts/gs_bridge.json (theta-only shift)
         and 16x16x16 rotation grid (roll-only shift).

License: MITNC-1.0 (No Claude)
"""

from __future__ import annotations

import hashlib
import math
import sys
from pathlib import Path
from typing import List, Sequence, Tuple

EXPECTED_TOKENIZER_SHA256 = (
    "b6b18eee0320e77156881aea4a92ea5f54dc278d43c1ea72c3a0deaa9d505a31"
)


def norm_cdf(x: float, mu: float, sigma: float) -> float:
    return 0.5 * (1.0 + math.erf((x - mu) / (sigma * math.sqrt(2.0))))


def norm_ppf(p: float, mu: float, sigma: float) -> float:
    """Invert normal CDF via bisection to 1e-13 accuracy (stdlib only)."""
    lo, hi = mu - 12.0 * sigma, mu + 12.0 * sigma
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if norm_cdf(mid, mu, sigma) < p:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def make_gaussian_norm_centers(
    lo: float, hi: float, n_bins: int, mu: float, sigma: float
) -> List[float]:
    """Exact replica of get_bin_policy + get_norm_meshgrid per-axis normalization."""
    p0 = norm_cdf(lo, mu, sigma)
    p1 = norm_cdf(hi, mu, sigma)
    edges = []
    for i in range(n_bins + 1):
        p = p0 + (p1 - p0) * (i / n_bins)
        val = norm_ppf(p, mu, sigma)
        edges.append(min(max(val, lo), hi))
    centers = [0.5 * (edges[i] + edges[i + 1]) for i in range(n_bins)]
    padded = [lo] + centers + [hi]
    return [(c - lo) / (hi - lo) for c in padded]


def pad_replicate_3d(
    arr: List[List[List[float]]], m: int, n: int, k: int
) -> List[float]:
    """Replicate F.pad((1,1,1,1,1,1), 'replicate') on (m, n, k) -> flat (m+2)*(n+2)*(k+2)."""
    out: List[float] = []
    for ti in range(m + 2):
        ts = min(max(ti - 1, 0), m - 1)
        for pj in range(n + 2):
            ps = min(max(pj - 1, 0), n - 1)
            for rl in range(k + 2):
                rs = min(max(rl - 1, 0), k - 1)
                out.append(arr[ts][ps][rs])
    return out


def flat_index_xy(t: int, p: int, r: int, M: int, N: int, K: int) -> int:
    """In np.meshgrid(ax0(M), ax1(N), ax2(K), indexing='xy'), shape is (N, M, K)."""
    return p * (M * K) + t * K + r


def flat_index_ij(t: int, p: int, r: int, M: int, N: int, K: int) -> int:
    """In np.meshgrid(ax0(M), ax1(N), ax2(K), indexing='ij'), shape is (M, N, K)."""
    return t * (N * K) + p * K + r


def interp_1d_axis0(
    ax0_old: Sequence[float],
    ax0_new: Sequence[float],
    M: int,
    N: int,
    K: int,
    pad_emb_flat: Sequence[float],
    indexing: str,
) -> List[List[List[float]]]:
    """Exact linear griddata when ONLY axis 0 changes (axis 1 and axis 2 unchanged).

    For every query point (ax0_new[t'], ax1[p'], ax2[r']), the point lies on the
    grid edge connecting (ax0_old[lo], ax1[p'], ax2[r']) and (ax0_old[hi], ax1[p'], ax2[r']),
    so linear barycentric interpolation on any Delaunay triangulation is unique:
      (1 - alpha) * V(lo, p', r') + alpha * V(hi, p', r').

    Then replicates action_tokenizer.py lines 416 & 424:
      adpt.reshape(M, N, K)[1:-1, 1:-1, 1:-1]
    """
    total = M * N * K
    out_flat = [0.0] * total

    def find_bracket(x: float) -> Tuple[int, int, float]:
        if x <= ax0_old[0]:
            return 0, 0, 0.0
        if x >= ax0_old[-1]:
            return M - 1, M - 1, 0.0
        for idx in range(M - 1):
            if ax0_old[idx] <= x <= ax0_old[idx + 1]:
                span = ax0_old[idx + 1] - ax0_old[idx]
                alpha = 0.0 if span == 0.0 else (x - ax0_old[idx]) / span
                return idx, idx + 1, alpha
        return M - 1, M - 1, 0.0

    for flat_idx in range(total):
        if indexing == "xy":
            p_q = flat_idx // (M * K)
            t_q = (flat_idx % (M * K)) // K
            r_q = flat_idx % K
            x_q = ax0_new[t_q]
            lo, hi, alpha = find_bracket(x_q)
            src_lo = flat_index_xy(lo, p_q, r_q, M, N, K)
            src_hi = flat_index_xy(hi, p_q, r_q, M, N, K)
        elif indexing == "ij":
            t_q = flat_idx // (N * K)
            p_q = (flat_idx % (N * K)) // K
            r_q = flat_idx % K
            x_q = ax0_new[t_q]
            lo, hi, alpha = find_bracket(x_q)
            src_lo = flat_index_ij(lo, p_q, r_q, M, N, K)
            src_hi = flat_index_ij(hi, p_q, r_q, M, N, K)
        else:
            raise ValueError(indexing)

        out_flat[flat_idx] = (1.0 - alpha) * pad_emb_flat[src_lo] + alpha * pad_emb_flat[src_hi]

    m, n, k = M - 2, N - 2, K - 2
    cropped = [[[0.0 for _ in range(k)] for _ in range(n)] for _ in range(m)]
    for t in range(1, M - 1):
        for p in range(1, N - 1):
            for r in range(1, K - 1):
                cropped[t - 1][p - 1][r - 1] = out_flat[flat_index_ij(t, p, r, M, N, K)]
    return cropped


def count_coordinate_alignment(m: int, n: int, k: int) -> Tuple[int, int, int, int]:
    """Count how many flat indices in pad_emb (M,N,K) match meshgrid-xy (N,M,K)."""
    M, N, K = m + 2, n + 2, k + 2
    total_match = 0
    interior_match = 0
    for t in range(M):
        for p in range(N):
            for r in range(K):
                idx = flat_index_ij(t, p, r, M, N, K)
                p_xy = idx // (M * K)
                t_xy = (idx % (M * K)) // K
                r_xy = idx % K
                if (t_xy, p_xy, r_xy) == (t, p, r):
                    total_match += 1
                    if 1 <= t <= m and 1 <= p <= n and 1 <= r <= k:
                        interior_match += 1
    return interior_match, m * n * k, total_match, M * N * K


def check_source_file(path: Path) -> None:
    raw = path.read_bytes()
    sha256 = hashlib.sha256(raw).hexdigest()
    assert sha256 == EXPECTED_TOKENIZER_SHA256, (
        f"Unexpected SHA-256: {sha256} != {EXPECTED_TOKENIZER_SHA256}"
    )
    lines = raw.decode("utf-8").splitlines()
    assert "grid_x, grid_y, grid_z = np.meshgrid(*bounds)" in lines[385], lines[385]
    assert "griddata(trans_grids0, pad_emb.float(), trans_grids1, method='linear')" in lines[414], lines[414]
    assert "adpt_trans_emb.reshape(m+2, n+2, k+2, E)[1:-1, 1:-1, 1:-1,]" in lines[415], lines[415]
    assert "torch.Tensor(adpt_trans_emb.reshape(-1, E), device=device)" in lines[427], lines[427]
    print(f"[SOURCE] Verified action_tokenizer.py SHA-256 = {sha256}")
    print("[SOURCE] Confirmed L386 np.meshgrid(*bounds), L415-416 griddata/reshape, L428 torch.Tensor(..., device=device).")


def main() -> None:
    if len(sys.argv) > 1:
        check_source_file(Path(sys.argv[1]))

    print("=== 1. Exact Coordinate-Embedding Alignment Audit (indexing='xy' vs pad_emb C-order) ===")
    in_m, in_tot, all_m, all_tot = count_coordinate_alignment(16, 32, 8)
    print(f"Translation (16x32x8, padded 18x34x10 vs 34x18x10): interior aligned = {in_m}/{in_tot} ({100*in_m/in_tot:.2f}%), padded aligned = {all_m}/{all_tot}")
    assert in_m == 0 and in_tot == 4096 and all_m == 20

    rin_m, rin_tot, rall_m, rall_tot = count_coordinate_alignment(16, 16, 16)
    print(f"Rotation    (16x16x16, padded 18x18x18 transposed): interior aligned = {rin_m}/{rin_tot} ({100*rin_m/rin_tot:.2f}%), swapped = {rin_tot - rin_m}/{rin_tot}")
    assert rin_m == 256 and rin_tot == 4096

    print("\n=== 2. Minimal Control & Counterexample (m=2, n=3, k=1; padded 4x5x3 vs 5x4x3) ===")
    m, n, k = 2, 3, 1
    M, N, K = m + 2, n + 2, k + 2
    ax0_old = [0.0, 0.25, 0.75, 1.0]
    ax0_new = [0.0, 0.50, 0.875, 1.0]

    emb_theta = [[[10.0 * t for _ in range(k)] for _ in range(n)] for t in range(m)]
    pad_theta = pad_replicate_3d(emb_theta, m, n, k)

    ctrl_xy = interp_1d_axis0(ax0_old, ax0_old, M, N, K, pad_theta, "xy")
    ctrl_ij = interp_1d_axis0(ax0_old, ax0_old, M, N, K, pad_theta, "ij")
    assert ctrl_xy == emb_theta and ctrl_ij == emb_theta
    print(f"CONTROL (identity shift, token (0,0,0)): ij={ctrl_ij[0][0][0]:.4f}, xy={ctrl_xy[0][0][0]:.4f} (both exact, bug hidden)")

    res_theta_ij = interp_1d_axis0(ax0_old, ax0_new, M, N, K, pad_theta, "ij")
    res_theta_xy = interp_1d_axis0(ax0_old, ax0_new, M, N, K, pad_theta, "xy")
    print("CE-A (theta-only emb e(0,*,0)=0, e(1,*,0)=10; shift theta halfway 0.25->0.50):")
    print(f"  Token (0,0,0) [pad_emb idx=19 -> xy (p'=1,t'=2,r'=1)]: ij={res_theta_ij[0][0][0]:.4f} (expected 5.0), xy={res_theta_xy[0][0][0]:.4f}")
    assert math.isclose(res_theta_ij[0][0][0], 5.0, abs_tol=1e-12)
    assert math.isclose(res_theta_xy[0][0][0], 0.0, abs_tol=1e-12)

    emb_phi = [[[10.0 * p for _ in range(k)] for p in range(n)] for _ in range(m)]
    pad_phi = pad_replicate_3d(emb_phi, m, n, k)
    res_phi_ij = interp_1d_axis0(ax0_old, ax0_new, M, N, K, pad_phi, "ij")
    res_phi_xy = interp_1d_axis0(ax0_old, ax0_new, M, N, K, pad_phi, "xy")
    print("CE-B (phi-only emb e(*,0,0)=0, e(*,1,0)=10; shift ONLY theta, phi untouched):")
    print(f"  Token (0,0,0): ij={res_phi_ij[0][0][0]:.4f} (expected 0.0), xy={res_phi_xy[0][0][0]:.4f} (spurious +5.0)")
    assert math.isclose(res_phi_ij[0][0][0], 0.0, abs_tol=1e-12)
    assert math.isclose(res_phi_xy[0][0][0], 5.0, abs_tol=1e-12)

    print("\n=== 3. Official SpatialVLA Configs (scripts/action_config.json + gs_spatialvla_plus -> gs_bridge) ===")
    theta_old = make_gaussian_norm_centers(0.0, math.pi, 16, 1.8739714125737532, 0.779843323370511)
    theta_new = make_gaussian_norm_centers(0.0, math.pi, 16, 2.1809353828430176, 0.7849347591400146)
    emb_lin_theta = [[[theta_old[t + 1] for _ in range(8)] for _ in range(32)] for t in range(16)]
    pad_lin_theta = pad_replicate_3d(emb_lin_theta, 16, 32, 8)
    out_t_ij = interp_1d_axis0(theta_old, theta_new, 18, 34, 10, pad_lin_theta, "ij")
    out_t_xy = interp_1d_axis0(theta_old, theta_new, 18, 34, 10, pad_lin_theta, "xy")

    errs_ij_vs_gt = []
    errs_xy_vs_ij = []
    for t in range(16):
        gt_val = min(max(theta_new[t + 1], theta_old[1]), theta_old[16])
        for p in range(32):
            for r in range(8):
                errs_ij_vs_gt.append(abs(out_t_ij[t][p][r] - gt_val))
                errs_xy_vs_ij.append(abs(out_t_xy[t][p][r] - out_t_ij[t][p][r]))
    print("Translation 16x32x8 (theta shift: spatialvla_plus -> bridge, linear f=theta_norm):")
    print(f"  ij vs analytic clamped target: MAE={sum(errs_ij_vs_gt)/len(errs_ij_vs_gt):.2e}, max={max(errs_ij_vs_gt):.2e}")
    print(f"  xy vs ij discrepancy         : MAE={sum(errs_xy_vs_ij)/len(errs_xy_vs_ij):.6f}, max={max(errs_xy_vs_ij):.6f} (over 4096 tokens)")
    print(f"  Sample token (t=0,p=0,r=0): old={theta_old[1]:.6f}, ij={out_t_ij[0][0][0]:.6f}, xy={out_t_xy[0][0][0]:.6f}")
    print(f"  Sample token (t=8,p=16,r=4): old={theta_old[9]:.6f}, ij={out_t_ij[8][16][4]:.6f}, xy={out_t_xy[8][16][4]:.6f}")
    assert max(errs_ij_vs_gt) < 1e-12
    assert max(errs_xy_vs_ij) > 0.08

    phi_old = make_gaussian_norm_centers(-math.pi, math.pi, 32, 0.08796911369129973, 1.6921243756107702)
    emb_lin_phi = [[[phi_old[p + 1] for _ in range(8)] for p in range(32)] for _ in range(16)]
    pad_lin_phi = pad_replicate_3d(emb_lin_phi, 16, 32, 8)
    out_p_ij = interp_1d_axis0(theta_old, theta_new, 18, 34, 10, pad_lin_phi, "ij")
    out_p_xy = interp_1d_axis0(theta_old, theta_new, 18, 34, 10, pad_lin_phi, "xy")
    phi_err_ij = [abs(out_p_ij[t][p][r] - phi_old[p + 1]) for t in range(16) for p in range(32) for r in range(8)]
    phi_err_xy = [abs(out_p_xy[t][p][r] - phi_old[p + 1]) for t in range(16) for p in range(32) for r in range(8)]
    print("Translation 16x32x8 (theta shift ONLY, phi-only field f=phi_norm; expected change = 0):")
    print(f"  ij max spurious drift = {max(phi_err_ij):.2e}")
    print(f"  xy spurious drift     = MAE {sum(phi_err_xy)/len(phi_err_xy):.6f}, max {max(phi_err_xy):.6f}")
    assert max(phi_err_ij) < 1e-12 and max(phi_err_xy) > 0.9

    roll_old = make_gaussian_norm_centers(-1.0, 1.0, 16, -0.016498618557435858, 0.3804899850542066)
    roll_new = make_gaussian_norm_centers(-1.0, 1.0, 16, -0.008261306211352348, 0.3131641745567322)
    emb_lin_roll = [[[roll_old[i + 1] for _ in range(16)] for _ in range(16)] for i in range(16)]
    pad_lin_roll = pad_replicate_3d(emb_lin_roll, 16, 16, 16)
    out_r_ij = interp_1d_axis0(roll_old, roll_new, 18, 18, 18, pad_lin_roll, "ij")
    out_r_xy = interp_1d_axis0(roll_old, roll_new, 18, 18, 18, pad_lin_roll, "xy")
    r_err_ij = []
    r_err_xy = []
    for i in range(16):
        gt_r = min(max(roll_new[i + 1], roll_old[1]), roll_old[16])
        for j in range(16):
            for l in range(16):
                r_err_ij.append(abs(out_r_ij[i][j][l] - gt_r))
                r_err_xy.append(abs(out_r_xy[i][j][l] - out_r_ij[i][j][l]))
    print("Rotation 16x16x16 (roll shift: spatialvla_plus -> bridge, linear f=roll_norm):")
    print(f"  ij vs target: max={max(r_err_ij):.2e}")
    print(f"  xy vs ij    : MAE={sum(r_err_xy)/len(r_err_xy):.6f}, max={max(r_err_xy):.6f} (over 4096 tokens)")
    assert max(r_err_ij) < 1e-12 and max(r_err_xy) > 0.04

    print("\nALL ASSERTIONS PASSED.")


if __name__ == "__main__":
    main()
