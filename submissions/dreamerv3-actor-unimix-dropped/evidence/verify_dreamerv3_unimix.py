#!/usr/bin/env python3
"""Minimal zero-dependency verification of DreamerV3 Head.categorical unimix omission.

Pinned references (accessed 2026-12-30):
- Paper: arXiv:2301.04104v2 (2024-04-17; Nature 2025),
    sections/methods.tex:27,88; tables/hparams.tex:40 ("Actor unimix: 1%").
- Code: danijar/dreamerv3 @ e01491fad6434b2245a3b8ca201dd7faedcc458c
    dreamerv3/configs.yaml:100,102 (policy.unimix: 0.01; policy_dist_disc: categorical)
    dreamerv3/agent.py:60-63 (MLPHead instantiated with **config.policy)
    embodied/jax/heads.py:26-34,46-62,69,101-115 (Head.categorical omits self.unimix;
      Head.onehot passes self.unimix)
    embodied/jax/outs.py:208-217 (Categorical.__init__(logits, unimix=0.0))

Note: Pure Python 3.9+ stdlib re-implementation using IEEE-754 float32 rounding via
struct.pack('f', ...). Original JAX agent is NOT executed here (static trace +
standalone numerical replication). Optional --repo-path checks the source lines directly.
"""

import argparse
import math
import pathlib
import struct
import sys
from typing import List, Tuple


def f32(x: float) -> float:
    return struct.unpack("f", struct.pack("f", float(x)))[0]


def f32_softmax(logits: List[float]) -> List[float]:
    ls = [f32(x) for x in logits]
    m = max(ls)
    exps = [f32(math.exp(f32(x - m))) for x in ls]
    s = f32(sum(exps))
    return [f32(e / s) for e in exps]


def f32_log_softmax(logits: List[float]) -> List[float]:
    ls = [f32(x) for x in logits]
    m = max(ls)
    exps = [f32(math.exp(f32(x - m))) for x in ls]
    lse = f32(m + math.log(sum(exps)))
    return [f32(x - lse) for x in ls]


def categorical_outs(logits: List[float], unimix: float = 0.0) -> Tuple[List[float], List[float], float]:
    """Exact float32 mirror of embodied/jax/outs.py:208-235 Categorical."""
    ls = [f32(x) for x in logits]
    if unimix:
        probs = f32_softmax(ls)
        k = len(probs)
        uniform = f32(1.0 / k)
        probs = [f32(f32(f32(1.0 - unimix) * p) + f32(f32(unimix) * uniform)) for p in probs]
        ls = [f32(math.log(p)) for p in probs]
    logp = f32_log_softmax(ls)
    prob = f32_softmax(ls)
    entropy = f32(-sum(f32(p * lp) for p, lp in zip(prob, logp)))
    return prob, logp, entropy


def exact_unimix_floor(k: int, unimix: float = 0.01) -> Tuple[float, float, float]:
    """Exact analytic floor as dominant logit minus others -> +infinity."""
    p_min = unimix / k
    p_max = (1.0 - unimix) + p_min
    logp_min = math.log(p_min)
    h_min = -(p_max * math.log(p_max) + (k - 1) * p_min * math.log(p_min))
    return p_min, logp_min, h_min


def compare(label: str, logits: List[float]) -> Tuple[Tuple[List[float], List[float], float], Tuple[List[float], List[float], float]]:
    r_paper = categorical_outs(logits, unimix=0.01)
    r_code = categorical_outs(logits, unimix=0.0)
    p_paper, lp_paper, h_paper = r_paper
    p_code, lp_code, h_code = r_code
    ratio = min(p_paper) / min(p_code) if min(p_code) > 0 else float("inf")
    print(f"--- {label} (K={len(logits)}, logits={logits}) ---")
    print(f"  paper / Head.onehot (unimix=0.01): p_min={min(p_paper):.6e}, logp_min={min(lp_paper):.6f}, H={h_paper:.6f} nats")
    print(f"  code  / Head.categ  (unimix=0.00): p_min={min(p_code):.6e}, logp_min={min(lp_code):.6f}, H={h_code:.6f} nats")
    print(f"  diff: p_min_ratio={ratio:.2f}x, H_gap={h_paper - h_code:.6f} nats, logp_min_gap={min(lp_paper) - min(lp_code):.6f}")
    return r_paper, r_code


def check_repo_lines(repo_path: pathlib.Path) -> None:
    cfg = (repo_path / "dreamerv3/configs.yaml").read_text(encoding="utf-8").splitlines()
    heads = (repo_path / "embodied/jax/heads.py").read_text(encoding="utf-8").splitlines()
    outs = (repo_path / "embodied/jax/outs.py").read_text(encoding="utf-8").splitlines()
    rssm = (repo_path / "dreamerv3/rssm.py").read_text(encoding="utf-8").splitlines()

    print("\n--- Static source check (--repo-path) ---")
    assert "unimix: 0.01" in cfg[99], f"configs.yaml:100 unexpected: {cfg[99]!r}"
    assert "policy_dist_disc: categorical" in cfg[101], f"configs.yaml:102 unexpected: {cfg[101]!r}"
    assert "outs.Categorical(logits)" in heads[106], f"heads.py:107 unexpected: {heads[106]!r}"
    assert "self.unimix" not in heads[106], f"heads.py:107 unexpectedly passes unimix: {heads[106]!r}"
    assert "outs.OneHot(logits, self.unimix)" in heads[114], f"heads.py:115 unexpected: {heads[114]!r}"
    assert "outs.OneHot(logits, self.unimix)" in rssm[173], f"rssm.py:174 unexpected: {rssm[173]!r}"
    assert "def __init__(self, logits, unimix=0.0):" in outs[209], f"outs.py:210 unexpected: {outs[209]!r}"
    print("  configs.yaml:100 ->", cfg[99].strip())
    print("  configs.yaml:102 ->", cfg[101].strip())
    print("  heads.py:107     ->", heads[106].strip(), "(omits self.unimix)")
    print("  heads.py:115     ->", heads[114].strip(), "(passes self.unimix)")
    print("  rssm.py:174      ->", rssm[173].strip(), "(passes self.unimix)")
    print("  outs.py:210      ->", outs[209].strip())
    print("  SOURCE CHECK PASSED.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify DreamerV3 Head.categorical unimix omission.")
    parser.add_argument("--repo-path", type=pathlib.Path, default=None, help="Optional path to danijar/dreamerv3 clone")
    args = parser.parse_args()

    print("DreamerV3 Head.categorical unimix omission verification (IEEE-754 float32)")
    print("Mode: static code trace + standalone Python 3.9+ re-implementation\n")

    # 1. Normal control: uniform logits -> both paths agree identically
    (p_u1, lp_u1, h_u1), (p_u0, lp_u0, h_u0) = compare("NORMAL CONTROL (uniform logits)", [0.0, 0.0, 0.0, 0.0])
    print()

    # 2. Minimal counterexample A: moderately peaked logits
    (p_a1, lp_a1, h_a1), (p_a0, lp_a0, h_a0) = compare("COUNTEREXAMPLE A (moderately peaked)", [10.0, 0.0, 0.0, 0.0])
    print()

    # 3. Minimal counterexample B: strongly peaked logits (exact IEEE-754 float32 underflow)
    (p_b1, lp_b1, h_b1), (p_b0, lp_b0, h_b0) = compare("COUNTEREXAMPLE B (float32 underflow)", [110.0, 0.0, 0.0, 0.0])
    print()

    # 4. Analytic probability & entropy floors across representative K
    print("--- Analytic floor as max_logit - other_logit -> +inf (unimix=0.01 vs 0.0) ---")
    for k in (4, 15, 17, 18, 25):
        p_min, lp_min, h_min = exact_unimix_floor(k, 0.01)
        print(
            f"  K={k:2d}: paper p_min={p_min:.6f}, logp_floor={lp_min:.4f}, H_floor={h_min:.6f} nats"
            " | actual p_min=0.000000, logp_floor=-inf (unbounded), H_floor=0.000000 nats"
        )

    # Assertions
    assert all(abs(a - b) < 1e-6 for a, b in zip(p_u1, p_u0)), "Control probabilities must match"
    assert abs(h_u1 - h_u0) < 1e-6, "Control entropies must match"
    assert min(p_a1) > 0.0025 and min(p_a0) < 5e-5, "Counterexample A must show ~56x floor drop"
    assert min(p_b1) > 0.0024 and min(p_b0) == 0.0, "Counterexample B must separate probability floor"
    assert h_b1 > 0.05 and h_b0 == 0.0, "Counterexample B must separate entropy floor"
    assert min(lp_b1) > -6.0 and min(lp_b0) == -110.0, "Counterexample B must separate log-prob floor"

    if args.repo_path is not None:
        check_repo_lines(args.repo_path)

    print("\nALL ASSERTIONS PASSED.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
