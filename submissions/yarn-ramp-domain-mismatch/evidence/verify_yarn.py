#!/usr/bin/env python3
"""
Minimal zero-dependency Python 3.9+ offline verification for YaRN (arXiv:2309.00071v3)
vs jquesnelle/yarn @ 995db5b575e75230b3384d658f8b944c9662f775.

Compares:
  (A) Paper Eq. (10)-(13): gamma(r(d)) linear in rotation count r(d) = L / (2*pi*b^(2d/|D|))
  (B) Code LlamaYaRNScaledRotaryEmbedding.py:5-22,74-84: linear ramp in dimension index d
      (equivalently linear in log r(d)), with floor/ceil rounding and max(0), min(dim-1) clamp.
  (C) Continuous log-r(d) ramp (no floor/ceil rounding) to isolate rounding vs ramp-domain shift.
  (D) Excluded secondary note: LlamaDynamicYaRNScaledRotaryEmbedding.forward in
      modeling_llama_yarn.py:324 vs standalone LlamaDynamicYaRNScaledRotaryEmbedding.py:67.
  (E) Sanity check on mscale formula Eq. (15).

Note: Pure stdlib independent mathematical recomputation (original PyTorch code is NOT executed;
formulas were statically traced line-by-line against the pinned commit).
"""
import math


def pos_freq(i, dim, base):
    # Matches torch.arange(0, dim, 2) / dim with 0-based pair index i = 0..dim//2-1
    return base ** ((2 * i) / dim)


def r_of_d(i, dim, base, L):
    # Paper Eq. (10): r(d) = L / (2*pi*b^(2d/|D|))
    return L / (2.0 * math.pi * pos_freq(i, dim, base))


def gamma_paper(r, alpha, beta):
    # Paper Eq. (11)
    if r < alpha:
        return 0.0
    if r > beta:
        return 1.0
    return (r - alpha) / (beta - alpha)


def find_correction_dim(num_rotations, dim, base, L):
    # scaled_rope/LlamaYaRNScaledRotaryEmbedding.py:5-6
    return (dim * math.log(L / (num_rotations * 2.0 * math.pi))) / (2.0 * math.log(base))


def find_correction_range(low_rot, high_rot, dim, base, L):
    # scaled_rope/LlamaYaRNScaledRotaryEmbedding.py:9-14
    low = math.floor(find_correction_dim(low_rot, dim, base, L))
    high = math.ceil(find_correction_dim(high_rot, dim, base, L))
    return max(low, 0), min(high, dim - 1)


def linear_ramp_mask(min_val, max_val, half_dim):
    # scaled_rope/LlamaYaRNScaledRotaryEmbedding.py:16-22
    if min_val == max_val:
        max_val += 0.001
    out = []
    for i in range(half_dim):
        v = (i - min_val) / (max_val - min_val)
        out.append(max(0.0, min(1.0, v)))
    return out


def gamma_code(dim, base, L, beta_fast, beta_slow):
    low, high = find_correction_range(beta_fast, beta_slow, dim, base, L)
    ramp = linear_ramp_mask(low, high, dim // 2)
    return [1.0 - x for x in ramp], (low, high)


def gamma_log_cont(i, dim, base, L, beta_fast, beta_slow):
    # Continuous linear ramp in log r(d) (unrounded dimension index)
    d_fast = find_correction_dim(beta_fast, dim, base, L)
    d_slow = find_correction_dim(beta_slow, dim, base, L)
    return 1.0 - max(0.0, min(1.0, (i - d_fast) / (d_slow - d_fast)))


def blend_freq(theta, s, g):
    # Paper Eq. (13) == code line 81: inv_freq_interp * (1 - mask) + inv_freq_extrap * mask
    return (1.0 - g) * (theta / s) + g * theta


def run_config(name, dim, base, L, s, alpha=1, beta=32):
    half = dim // 2
    g_c, (low, high) = gamma_code(dim, base, L, beta, alpha)
    d_fast = find_correction_dim(beta, dim, base, L)
    d_slow = find_correction_dim(alpha, dim, base, L)

    print(f"=== {name} (dim={dim}, half={half}, base={base}, L={L}, s={s}, alpha={alpha}, beta={beta}) ===")
    print(f"  find_correction_dim(beta={beta})={d_fast:.4f} -> floor={low}")
    print(f"  find_correction_dim(alpha={alpha})={d_slow:.4f} -> ceil={high}")
    print(f"  high <= half-1 ({half-1})? {high <= half - 1}  (code clamps to dim-1={dim-1})")

    ctrl_extrap = [i for i in range(half) if r_of_d(i, dim, base, L) > beta and i <= low]
    ctrl_interp = [i for i in range(half) if r_of_d(i, dim, base, L) < alpha and i >= high]

    max_dg = 0.0
    max_dg_info = None
    max_dg_round = 0.0
    max_rel_h = 0.0
    max_rel_h_info = None
    n_diff_005 = 0
    n_trans = 0
    rows = []

    for i in range(half):
        theta = 1.0 / pos_freq(i, dim, base)
        r = r_of_d(i, dim, base, L)
        gp = gamma_paper(r, alpha, beta)
        gc = g_c[i]
        gl = gamma_log_cont(i, dim, base, L, beta, alpha)
        hp = blend_freq(theta, s, gp)
        hc = blend_freq(theta, s, gc)
        dg = gc - gp
        dgr = gc - gl
        rel_h = (hc - hp) / hp
        if alpha <= r <= beta:
            n_trans += 1
        if abs(dg) > max_dg:
            max_dg = abs(dg)
            max_dg_info = (i, r, gp, gc, gl, hp, hc, rel_h)
        if abs(dgr) > max_dg_round:
            max_dg_round = abs(dgr)
        if abs(rel_h) > abs(max_rel_h):
            max_rel_h = rel_h
            max_rel_h_info = (i, r, gp, gc, hp, hc)
        if abs(dg) > 0.05:
            n_diff_005 += 1
        if i in (0, low, (low + high) // 2, high, half - 1):
            rows.append((i, r, gp, gc, gl, hc / hp))

    print(f"  Normal control - pure extrapolation dims (both gamma=1): count={len(ctrl_extrap)}, e.g. i={ctrl_extrap[:3]}")
    print(f"  Normal control - pure interpolation dims (both gamma=0): count={len(ctrl_interp)}, e.g. i={ctrl_interp[:3]}")
    print(f"  Transition-band dims (alpha <= r <= beta): {n_trans}/{half}; dims with |gamma_code - gamma_paper| > 0.05: {n_diff_005}/{half}")
    i, r, gp, gc, gl, hp, hc, rel_h = max_dg_info
    print(f"  Max |gamma_code - gamma_paper| = {max_dg:.6f} at i={i} (r={r:.4f}):")
    print(f"    gamma_paper={gp:.6f}, gamma_log_cont={gl:.6f}, gamma_code={gc:.6f}")
    print(f"    h_paper={hp:.8e}, h_code={hc:.8e}, h_code/h_paper={hc/hp:.4f} (+{rel_h*100:.2f}%)")
    print(f"  Max |gamma_code - gamma_log_cont| (rounding-only effect) = {max_dg_round:.6f}")
    print(
        f"  Max h_code/h_paper ratio = {max_rel_h_info[5]/max_rel_h_info[4]:.4f} "
        f"at i={max_rel_h_info[0]} (r={max_rel_h_info[1]:.4f}, gp={max_rel_h_info[2]:.4f}, gc={max_rel_h_info[3]:.4f})"
    )
    print("  Sample dims (i, r(i), gamma_paper, gamma_code, gamma_log_cont, h_code/h_paper):")
    for row in rows:
        print(f"    i={row[0]:2d}  r={row[1]:10.4f}  gp={row[2]:.6f}  gc={row[3]:.6f}  gl={row[4]:.6f}  h_ratio={row[5]:.4f}")
    print()


def main():
    print("YaRN v3 (arXiv:2309.00071v3) vs jquesnelle/yarn @ 995db5b575e75230b3384d658f8b944c9662f775")
    print("Access date: 2026-12-30\n")

    run_config("LLaMA-7B 32k ablation", dim=128, base=10000, L=2048, s=16, alpha=1, beta=32)
    run_config("Llama-2-7B/13B 64k (s=16)", dim=128, base=10000, L=4096, s=16, alpha=1, beta=32)
    run_config("Llama-2-7B/13B 128k (s=32)", dim=128, base=10000, L=4096, s=32, alpha=1, beta=32)

    alpha, beta = 1.0, 32.0
    r_mid = math.sqrt(alpha * beta)
    gp_mid = (r_mid - alpha) / (beta - alpha)
    print("=== Analytical Midpoint Identity (alpha=1, beta=32) ===")
    print(f"  At d = (d_fast + d_slow)/2: r = sqrt(alpha*beta) = {r_mid:.6f}")
    print(f"  gamma_log_cont = 0.500000 vs gamma_paper(r_mid) = {gp_mid:.6f} (diff = {0.5 - gp_mid:.6f})\n")

    orig_L = 4096
    max_pos_finetuned = 65536
    seq_len_ctrl = 8192
    seq_len_ce = 65537
    print("=== Excluded Secondary Note: Dynamic YaRN scale denominator ===")
    print(f"  Control (non-finetuned, max_pos={orig_L}, orig_L={orig_L}, seq_len={seq_len_ctrl}):")
    print(f"    both give scale = {seq_len_ctrl / orig_L:.6f}")
    print(f"  Counterexample (direct call with max_pos={max_pos_finetuned}, orig_L={orig_L}, seq_len={seq_len_ce}):")
    print(
        f"    LlamaDynamicYaRNScaledRotaryEmbedding.py:67 (seq_len / orig_L)  = "
        f"{seq_len_ce / orig_L:.6f}, mscale = {0.1 * math.log(seq_len_ce / orig_L) + 1:.6f}"
    )
    print(
        f"    modeling_llama_yarn.py:324                (seq_len / max_pos) = "
        f"{seq_len_ce / max_pos_finetuned:.6f}, mscale = {0.1 * math.log(seq_len_ce / max_pos_finetuned) + 1:.6f}\n"
    )

    print("=== mscale Eq. (15) sanity check ===")
    for s in (1, 2, 4, 8, 16, 32):
        ms = 1.0 if s <= 1 else 0.1 * math.log(s) + 1.0
        print(f"  s={s:2d}: 0.1*ln(s)+1 = {ms:.6f}")


if __name__ == "__main__":
    main()
