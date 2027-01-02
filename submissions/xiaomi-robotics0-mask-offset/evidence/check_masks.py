"""Independent CPU check of two public Xiaomi-Robotics-0 DiT conventions.

This script does NOT run the 4.7B model. It re-implements the mask and RoPE
position formulas read from two fixed public sources and compares them on
small synthetic inputs, then runs a seeded toy single-head attention to show
that the two conventions are not numerically equivalent in general.

Sources (fixed versions):
  A. Hugging Face checkpoint code (Pretrain & LIBERO, identical sha256):
     XiaomiRobotics/Xiaomi-Robotics-0-Pretrain @ 50276c277f7d5c9b1a52fcecdea79045568c6916
     modeling_mibot.py lines 1823-1834, 1868-1871
  B. Post-training repo:
     XiaomiRobotics/Xiaomi-Robotics-0 @ 7c316604d43357d10b06d11fae4c39290c447da5
     xr0/mibot/models/VLA/XR0.py lines 414, 472-484, 636-658, 744-750
"""
import math
import numpy as np

np.set_printoptions(precision=6, suppress=True)

# ---------------------------------------------------------------- masks
def hf_full_causal_mask(action_len, state_len=1):
    """modeling_mibot.py L1832: tril over [sink, state, actions]."""
    q = 1 + state_len + action_len
    return np.tril(np.ones((q, q), dtype=bool))


def xr0_local_mask(action_len, state_len=1, local_window=4):
    """XR0.py L472-484: sink/state causal, state cannot see actions,
    actions see sink+state and action j iff i-local_window <= j <= i."""
    s_len = state_len + 1
    mask_ss = np.tril(np.ones((s_len, s_len), dtype=bool))
    mask_sa = np.zeros((s_len, action_len), dtype=bool)
    mask_as = np.ones((action_len, s_len), dtype=bool)
    mask_aa = np.tril(np.ones((action_len, action_len), dtype=bool))
    band = np.triu(np.ones((action_len, action_len), dtype=bool), k=-local_window)
    mask_aa = mask_aa & band
    return np.block([[mask_ss, mask_sa], [mask_as, mask_aa]])


def paper_fig4_band(prefix_len=2, noisy_len=4, state_len=1):
    """Band read from Fig. 4 pixels (paper v2): action query i sees causal
    action keys j with i-3 <= j <= i (self + 3 previous)."""
    a_len = prefix_len + noisy_len
    s_len = state_len + 1
    mask_ss = np.tril(np.ones((s_len, s_len), dtype=bool))
    mask_sa = np.zeros((s_len, a_len), dtype=bool)
    mask_as = np.ones((a_len, s_len), dtype=bool)
    mask_aa = np.tril(np.ones((a_len, a_len), dtype=bool))
    mask_aa &= np.triu(np.ones((a_len, a_len), dtype=bool), k=-3)
    return np.block([[mask_ss, mask_sa], [mask_as, mask_aa]])


# ---------------------------------------------------------------- positions
def hf_positions(action_len, state_len=1, vlm_max=101):
    """modeling_mibot.py L1823-1829: arange(q) + vlm_max + 1, no offset."""
    q = 1 + state_len + action_len
    return np.arange(q) + vlm_max + 1


def xr0_positions(action_len, prefix_len=0, state_len=1, vlm_max=101):
    """XR0.py L744-750: base positions, then +10 on the last
    (action_len - prefix_len) tokens whenever action_len > prefix_len."""
    q = 1 + state_len + action_len
    pos = np.arange(q) + vlm_max + 1
    if action_len > prefix_len:
        pos[-(action_len - prefix_len):] += 10
    return pos


# ---------------------------------------------------------------- toy attention
def rope(x, pos, base=10000.0):
    """x: (N, d), pos: (N,). Standard rotary embedding on even d."""
    d = x.shape[-1]
    half = d // 2
    inv = base ** (-np.arange(half) / half)
    ang = pos[:, None] * inv[None, :]
    c, s = np.cos(ang), np.sin(ang)
    x1, x2 = x[:, :half], x[:, half:]
    return np.concatenate([x1 * c - x2 * s, x1 * s + x2 * c], axis=-1)


def softmax_attn(Q, K, V, mask):
    scores = Q @ K.T / math.sqrt(Q.shape[-1])
    scores = np.where(mask, scores, -np.inf)
    scores = scores - scores.max(axis=-1, keepdims=True)
    w = np.exp(scores)
    w = w / w.sum(axis=-1, keepdims=True)
    return w @ V


def attention_output(mask, pos, tokens, rng, use_rope=True):
    """Single head, one layer, tokens (N,d); returns attended outputs."""
    Q = tokens + 0.05 * rng.standard_normal(tokens.shape)
    K = tokens + 0.05 * rng.standard_normal(tokens.shape)
    V = tokens + 0.05 * rng.standard_normal(tokens.shape)
    if use_rope:
        Q = rope(Q, pos.astype(float))
        K = rope(K, pos.astype(float))
    return softmax_attn(Q, K, V, mask)


def main():
    print("== 1. Attention support ==")
    T = 30
    hf = hf_full_causal_mask(T)
    xr = xr0_local_mask(T)
    q = 1 + 1 + T
    hf_aa = hf[2:, 2:]
    xr_aa = xr[2:, 2:]
    print(f"sync T={T}: HF action->action pairs = {int(hf_aa.sum())}, "
          f"XR0(window=4) = {int(xr_aa.sum())}, missing = {int(hf_aa.sum()-xr_aa.sum())}")
    print("sync T=30 row 10: HF sees action", np.where(hf_aa[10])[0].tolist(),
          "| XR0 sees action", np.where(xr_aa[10])[0].tolist())
    # other blocks identical?
    print("non-action blocks equal:", np.array_equal(hf[:2], xr[:2]),
          np.array_equal(hf[2:, :2], xr[2:, :2]))
    T6 = 6
    hf6 = hf_full_causal_mask(T6)[2:, 2:]
    xr6 = xr0_local_mask(T6)[2:, 2:]
    diff = np.argwhere(hf6 != xr6)
    print(f"T=6: differing action-action cells = {diff.tolist()} (row,col)")

    print("\n== 2. Paper Fig. 4 grid vs XR0 code (prefix=2, noisy=4) ==")
    fig = paper_fig4_band(2, 4)
    xr_async = xr0_local_mask(6)[: , :]  # 6 action tokens total = 2 prefix + 4 noisy
    print("Fig4 action block:")
    for r in range(6):
        print("  row", r, "->", np.where(fig[2 + r, 2:])[0].tolist())
    print("XR0(local_window=4) action block:")
    for r in range(6):
        print("  row", r, "->", np.where(xr_async[2 + r, 2:])[0].tolist())
    print("row 4 differs: Fig4 =", np.where(fig[2 + 4, 2:])[0].tolist(),
          "| XR0 =", np.where(xr_async[2 + 4, 2:])[0].tolist())

    print("\n== 3. Position ids (vlm max position = 101; state token at 102/103) ==")
    ph = hf_positions(T)
    px_sync = xr0_positions(T, prefix_len=0)
    px_async = xr0_positions(T, prefix_len=2)
    print("HF inference (sync):      sink/state =", ph[:2].tolist(),
          "action[0:3] =", ph[2:5].tolist(), "action[29] =", int(ph[-1]))
    print("XR0 sync (prefix_len=0):  sink/state =", px_sync[:2].tolist(),
          "action[0:3] =", px_sync[2:5].tolist(), "action[29] =", int(px_sync[-1]))
    print("XR0 async (prefix_len=2): sink/state =", px_async[:2].tolist(),
          "prefix =", px_async[2:4].tolist(),
          "noisy[0:3] =", px_async[4:7].tolist())
    print("sync position shift on action tokens:", (px_sync[2:] - ph[2:]).tolist()[:3], "... all +10:",
          bool(np.all(px_sync[2:] - ph[2:] == 10)))
    print("action0 - state distance (sync): HF =", int(ph[2] - ph[1]),
          "| XR0 =", int(px_sync[2] - px_sync[1]))
    print("async prefix=2: first noisy - last prefix position: Fig4 drawing = 115-105 =",
          115 - 105, "| XR0 code =", int(px_async[4] - px_async[3]))

    print("\n== 4. Toy attention: non-equivalence (seeded, independent of model weights) ==")
    rng = np.random.default_rng(20270102)
    d = 8
    # (a) mask-only change: positions fixed to zeros, T=6
    tokA = rng.standard_normal((1 + 1 + 6, d))
    zpos = np.zeros(1 + 1 + 6)
    out_hf = attention_output(hf_full_causal_mask(6), zpos, tokA, np.random.default_rng(7), use_rope=False)
    out_xr = attention_output(xr0_local_mask(6), zpos, tokA, np.random.default_rng(7), use_rope=False)
    per_row = np.abs(out_hf - out_xr).max(axis=-1)
    print("(a) mask only, T=6, max abs diff per token (sink,state,a0..a5):",
          np.round(per_row, 8).tolist())
    print("    rows a0-a4 identical:", bool(np.allclose(out_hf[2:7], out_xr[2:7], atol=1e-12)),
          "| row a5 diff:", float(per_row[7]))
    # (b) position-only change: T=3 (masks identical), with sink+state
    tokB = rng.standard_normal((1 + 1 + 3, d))
    m3 = hf_full_causal_mask(3)
    assert np.array_equal(m3, xr0_local_mask(3))
    out_hf2 = attention_output(m3, hf_positions(3), tokB, np.random.default_rng(9), use_rope=True)
    out_xr2 = attention_output(m3, xr0_positions(3, prefix_len=0), tokB, np.random.default_rng(9), use_rope=True)
    print("(b) positions only, T=3 (masks equal), max abs diff:",
          float(np.abs(out_hf2 - out_xr2).max()))
    # control: shifting ALL tokens by +10 leaves RoPE attention unchanged (relative positions only)
    out_uniform = attention_output(m3, hf_positions(3) + 10, tokB, np.random.default_rng(9), use_rope=True)
    print("    control: uniform +10 on every token, max abs diff vs HF:",
          float(np.abs(out_hf2 - out_uniform).max()))
    # combined sync T=30 first row example via masks/positions diff count
    print("\n== 5. Summary counts ==")
    print("30-step sync chunk: 325 of 465 HF action->action attention pairs are removed by XR0 window.")
    print("30 action tokens: all 30 action RoPE positions differ by +10 between HF inference and XR0 sync code.")
    print("NOTE: static formula comparison + independent toy simulation only; no model weights were run.")


if __name__ == "__main__":
    main()
