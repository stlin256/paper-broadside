#!/usr/bin/env python3
"""
Standalone zero-dependency Python 3.9+ reproduction for DoLa's F.kl_div
argument-reversal discrepancy against Jensen-Shannon Divergence (JSD).

Paper: Chuang et al., "DoLa: Decoding by Contrasting Layers Improves Factuality
       in Large Language Models", arXiv:2309.03883v2 (ICLR 2024, 2024-03-11).
       Section 2.2 (tex_files/2_method.tex:20,25,65-72) and Appendix A (8_apendix.tex:9).
Repo:  https://github.com/voidism/DoLa @ 805230e57e63ca561cb759994681b122ff6f81f0
       - dola.py:181-198 (lm_score, mode="dola")
       - transformers-4.28.1/src/transformers/generation/utils.py:2678-2695 (dola_greedy_decode)
       - transformers-4.28.1/src/transformers/generation/utils.py:3571-3588 (dola_sample)
Also observed in Hugging Face transformers 4.51.3:
       - transformers/generation/utils.py:5203,5235-5238 (_dola_select_contrast)

PyTorch F.kl_div(input, target, reduction='none') computes:
    target * (log(target) - input)
Passing (log_softmax(P), M) and (log_softmax(Q), M) computes:
    0.5 * (KL(M || P) + KL(M || Q)) / V
instead of true Jensen-Shannon divergence:
    JSD(P || Q) = 0.5 * (KL(P || M) + KL(Q || M)), bounded in [0, ln(2)],
where M = 0.5 * (P + Q).

Usage:
    python3 -I verify_dola_jsd.py
Optional PyTorch cross-check runs automatically if PyTorch is installed.
"""
import math
from typing import List, Tuple


def validate_probs(probs: List[float], name: str) -> None:
    if not all(p > 0.0 for p in probs):
        raise ValueError(f"{name} must be strictly positive")
    if abs(sum(probs) - 1.0) >= 1e-9:
        raise ValueError(f"{name} must sum to 1, got {sum(probs)}")


def kl_div_pytorch_formula(
    log_input: List[float], target: List[float], reduction: str = "mean"
) -> float:
    """Exact algebraic formula of torch.nn.functional.kl_div(log_input, target)."""
    terms = [
        t * (math.log(t) - li) if t > 0.0 else 0.0 for li, t in zip(log_input, target)
    ]
    if reduction == "mean":
        return sum(terms) / len(terms)
    if reduction == "sum":
        return sum(terms)
    raise ValueError(f"Unsupported reduction: {reduction}")


def dola_code_div(p: List[float], q: List[float]) -> Tuple[float, float]:
    """
    Matches DoLa's exact computation:
        M = 0.5 * (p + q)
        kl1 = F.kl_div(log(p), M, reduction='none').mean(-1)
        kl2 = F.kl_div(log(q), M, reduction='none').mean(-1)
        js_divs = 0.5 * (kl1 + kl2)
    Returns (mean_as_in_code, sum_without_1_over_V).
    """
    m = [0.5 * (pi + qi) for pi, qi in zip(p, q)]
    log_p = [math.log(pi) for pi in p]
    log_q = [math.log(qi) for qi in q]
    d_mean = 0.5 * (
        kl_div_pytorch_formula(log_p, m, "mean")
        + kl_div_pytorch_formula(log_q, m, "mean")
    )
    d_sum = 0.5 * (
        kl_div_pytorch_formula(log_p, m, "sum")
        + kl_div_pytorch_formula(log_q, m, "sum")
    )
    return d_mean, d_sum


def true_jsd(p: List[float], q: List[float]) -> Tuple[float, float]:
    """
    Standard Jensen-Shannon Divergence:
        JSD(P || Q) = 0.5 * (KL(P || M) + KL(Q || M)) in [0, ln(2)].
    Returns (sum_standard, mean_divided_by_V).
    """
    m = [0.5 * (pi + qi) for pi, qi in zip(p, q)]
    log_m = [math.log(mi) for mi in m]
    jsd_sum = 0.5 * (
        kl_div_pytorch_formula(log_m, p, "sum")
        + kl_div_pytorch_formula(log_m, q, "sum")
    )
    return jsd_sum, jsd_sum / len(p)


def run_case(title: str, p: List[float], q_a: List[float], q_b: List[float]) -> Tuple[str, str]:
    validate_probs(p, "P")
    validate_probs(q_a, "Q_A")
    validate_probs(q_b, "Q_B")

    t_a_sum, t_a_mean = true_jsd(p, q_a)
    t_b_sum, t_b_mean = true_jsd(p, q_b)
    d_a_mean, d_a_sum = dola_code_div(p, q_a)
    d_b_mean, d_b_sum = dola_code_div(p, q_b)

    pick_true = "A" if t_a_sum > t_b_sum else "B"
    pick_dola = "A" if d_a_mean > d_b_mean else "B"

    print(f"=== {title} ===")
    print(f"  P   = {p}")
    print(f"  Q_A = {q_a}")
    print(f"  Q_B = {q_b}")
    print(f"  True JSD (sum, <= ln2={math.log(2):.6f}): A={t_a_sum:.6f}, B={t_b_sum:.6f} -> argmax={pick_true}")
    print(f"  True JSD (mean=sum/V):              A={t_a_mean:.6f}, B={t_b_mean:.6f} -> argmax={pick_true}")
    print(f"  DoLa code (sum=V*mean, UNBOUNDED):  A={d_a_sum:.6f}, B={d_b_sum:.6f} -> argmax={pick_dola}")
    print(f"  DoLa code (mean, actual):           A={d_a_mean:.6f}, B={d_b_mean:.6f} -> argmax={pick_dola}")
    print(f"  Selected layer agrees: {pick_true == pick_dola}")
    print()
    return pick_true, pick_dola


def optional_pytorch_crosscheck() -> None:
    try:
        import torch
        import torch.nn.functional as F
    except ImportError:
        print("=== Optional PyTorch cross-check: skipped (torch not installed) ===")
        return

    print(f"=== Optional PyTorch cross-check (torch {torch.__version__}) ===")
    p_probs = torch.tensor([[0.70, 0.20, 0.10]], dtype=torch.float64)
    q_a_probs = torch.tensor([[0.75, 0.25 - 1e-8, 1e-8]], dtype=torch.float64)
    q_b_probs = torch.tensor([[0.10, 0.45, 0.45]], dtype=torch.float64)
    q_c_probs = torch.tensor([[0.75, 0.25 - 1e-14, 1e-14]], dtype=torch.float64)

    logits_m = p_probs.log()
    stacked_p = torch.stack([q_a_probs.log(), q_b_probs.log(), q_c_probs.log()], dim=0)

    # Exact DoLa implementation sequence
    softmax_mature_layer = F.softmax(logits_m, dim=-1)
    softmax_premature_layers = F.softmax(stacked_p, dim=-1)
    M = 0.5 * (softmax_mature_layer[None, :, :] + softmax_premature_layers)
    log_softmax_mature_layer = F.log_softmax(logits_m, dim=-1)
    log_softmax_premature_layers = F.log_softmax(stacked_p, dim=-1)
    kl1 = F.kl_div(log_softmax_mature_layer[None, :, :], M, reduction="none").mean(-1)
    kl2 = F.kl_div(log_softmax_premature_layers, M, reduction="none").mean(-1)
    js_divs_dola = (0.5 * (kl1 + kl2)).squeeze(-1)

    log_M = M.log()
    tkl1 = F.kl_div(log_M, softmax_mature_layer[None, :, :], reduction="none").sum(-1)
    tkl2 = F.kl_div(log_M, softmax_premature_layers, reduction="none").sum(-1)
    js_divs_true = (0.5 * (tkl1 + tkl2)).squeeze(-1)

    max_diff = (
        F.kl_div(log_softmax_mature_layer[None], M, reduction="none")
        - M * (M.log() - log_softmax_mature_layer[None])
    ).abs().max().item()
    print(f"  fp64 True JSD (sum) [A, B, C]: {[round(x, 6) for x in js_divs_true.tolist()]}")
    print(f"  fp64 DoLa (mean)    [A, B, C]: {[round(x, 6) for x in js_divs_dola.tolist()]}")
    print(f"  fp64 DoLa (sum)     [A, B, C]: {[round(x * 3, 6) for x in js_divs_dola.tolist()]}")
    print(f"  Max abs diff vs M*(log M - log P): {max_diff:.3e}")

    assert js_divs_true.argmax().item() == 1
    assert js_divs_dola.argmax().item() == 2
    assert (js_divs_dola[2] * 3).item() > math.log(2)

    # Realistic fp16 logits check (dola.py:30 loads torch.float16)
    lm16 = torch.tensor([[0.0, -1.2528, -1.9459]], dtype=torch.float16)
    la16 = torch.tensor([[0.0, -1.0986, -15.0]], dtype=torch.float16)
    lb16 = torch.tensor([[-1.5041, 0.0, 0.0]], dtype=torch.float16)
    st16 = torch.stack([la16, lb16], dim=0)
    sm_m16 = F.softmax(lm16, dim=-1)
    sm_p16 = F.softmax(st16, dim=-1)
    M16 = 0.5 * (sm_m16[None] + sm_p16)
    lsm_m16 = F.log_softmax(lm16, dim=-1)
    lsm_p16 = F.log_softmax(st16, dim=-1)
    dola16 = (
        0.5
        * (
            F.kl_div(lsm_m16[None], M16, reduction="none").mean(-1)
            + F.kl_div(lsm_p16, M16, reduction="none").mean(-1)
        )
    ).squeeze(-1)

    t16 = (
        0.5
        * (
            (sm_m16[None] * (sm_m16[None].log() - M16.log())).sum(-1)
            + (sm_p16 * (sm_p16.log() - M16.log())).sum(-1)
        )
    ).squeeze(-1)
    t32 = (
        0.5
        * (
            (sm_m16.float()[None] * (sm_m16.float()[None].log() - M16.float().log())).sum(-1)
            + (sm_p16.float() * (sm_p16.float().log() - M16.float().log())).sum(-1)
        )
    ).squeeze(-1)
    print(f"  fp16 QA prob token 2: {sm_p16[0, 0, 2].item():.6e}")
    print(f"  fp16 DoLa (mean) [A, B]: {[round(x, 6) for x in dola16.tolist()]} -> argmax={dola16.argmax().item()}")
    print(f"  fp16 True JSD    [A, B]: {[round(x, 6) for x in t16.tolist()]} -> argmax={t16.argmax().item()}")
    print(f"  fp32 True JSD    [A, B]: {[round(x, 6) for x in t32.tolist()]} -> argmax={t32.argmax().item()}")
    assert dola16.argmax().item() == 0
    assert t16.argmax().item() == 1
    assert t32.argmax().item() == 1


def main() -> None:
    p_ctrl, d_ctrl = run_case(
        "Normal Control (V=3, both pick B)",
        p=[0.70, 0.20, 0.10],
        q_a=[0.65, 0.25, 0.10],
        q_b=[0.10, 0.45, 0.45],
    )
    assert p_ctrl == "B" and d_ctrl == "B"

    p_flip, d_flip = run_case(
        "Minimal Counterexample (V=3, argmax FLIPS)",
        p=[0.70, 0.20, 0.10],
        q_a=[0.75, 0.25 - 1e-8, 1e-8],
        q_b=[0.10, 0.45, 0.45],
    )
    assert p_flip == "B" and d_flip == "A"

    p_bound, d_bound = run_case(
        "Bound Violation (V=3, DoLa sum > ln(2)=0.693147)",
        p=[0.70, 0.20, 0.10],
        q_a=[0.75, 0.25 - 1e-14, 1e-14],
        q_b=[0.10, 0.45, 0.45],
    )
    assert p_bound == "B" and d_bound == "A"
    _, d_bound_sum = dola_code_div([0.70, 0.20, 0.10], [0.75, 0.25 - 1e-14, 1e-14])
    assert d_bound_sum > math.log(2)

    optional_pytorch_crosscheck()
    print("ALL CHECKS PASSED.")


if __name__ == "__main__":
    main()
