#!/usr/bin/env python3
"""Zero-dependency offline verification of the DINOv2 KoLeo discrepancy.

Compares:
- Paper spec: arXiv:2304.07193v1 (2023-04-14) & v2 (2024-02-02, TMLR),
  Appendix A.1 (supp-implem.tex:50-51):
  "We apply the KoLeo regularizer with a weight of 0.1 between the class tokens
   of the first global crop, for all samples within a GPU without
   cross-communication for this step."
- Official code: facebookresearch/dinov2 @ 7764ea0f912e53c92e82eb78a2a1631e92725fc8
  - dinov2/configs/ssl_default_config.yaml:49 (koleo_loss_weight: 0.1)
  - dinov2/data/collate.py:16 (global crop 0 in [:B], crop 1 in [B:])
  - dinov2/loss/koleo_loss.py:18-48 (KoLeoLoss)
  - dinov2/train/ssl_meta_arch.py:291, 311-320, 337, 340
  - dinov2/train/train.py:277-292 (logs sum of loss_dict values)

This script uses only the Python 3.9+ standard library and performs an
independent recomputation of the formulas (not PyTorch / ViT pretraining).
"""

import math
from typing import Dict, List, Tuple

EPS = 1e-8
KOLEO_WEIGHT = 0.1
LOSS_SCALES = 2


def l2_normalize(vec: List[float], eps: float = EPS) -> List[float]:
    norm = math.sqrt(sum(v * v for v in vec))
    denom = max(norm, eps)
    return [v / denom for v in vec]


def dot(a: List[float], b: List[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


def pytorch_pdist_l2(a: List[float], b: List[float], eps: float = EPS) -> float:
    """Matches torch.nn.PairwiseDistance(p=2, eps=1e-8): ||a - b + eps||_2."""
    return math.sqrt(sum((x - y + eps) ** 2 for x, y in zip(a, b)))


def euclid_dist(a: List[float], b: List[float]) -> float:
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


def koleo_loss(
    batch: List[List[float]],
    eps: float = EPS,
    use_pytorch_pdist: bool = True,
) -> Tuple[float, List[int]]:
    normed = [l2_normalize(v, eps=eps) for v in batch]
    n = len(normed)
    nn_indices: List[int] = []
    terms: List[float] = []
    for i in range(n):
        best_j = -1
        best_dot = -math.inf
        for j in range(n):
            d = -1.0 if i == j else dot(normed[i], normed[j])
            if d > best_dot:
                best_dot = d
                best_j = j
        nn_indices.append(best_j)
        if use_pytorch_pdist:
            dist = pytorch_pdist_l2(normed[i], normed[best_j], eps=eps)
        else:
            dist = euclid_dist(normed[i], normed[best_j])
        terms.append(-math.log(dist + eps))
    return sum(terms) / n, nn_indices


def eval_both(crop1: List[List[float]], crop2: List[List[float]]) -> Dict[str, object]:
    l1, nn1 = koleo_loss(crop1)
    l2, nn2 = koleo_loss(crop2)
    paper_backprop = KOLEO_WEIGHT * l1
    code_backprop = KOLEO_WEIGHT * (l1 + l2)
    code_logged = code_backprop / LOSS_SCALES
    return {
        "l1": l1,
        "l2": l2,
        "nn1": nn1,
        "nn2": nn2,
        "paper_backprop": paper_backprop,
        "code_backprop": code_backprop,
        "code_logged": code_logged,
        "backprop_ratio": code_backprop / paper_backprop,
        "log_ratio_vs_backprop": code_logged / code_backprop,
    }


def central_diff_grad_crop2_coord(
    crop1: List[List[float]],
    crop2: List[List[float]],
    idx: int,
    dim: int,
    h: float,
    mode: str,
) -> float:
    def f(c2: List[List[float]]) -> float:
        return float(eval_both(crop1, c2)[mode])

    c2_plus = [row[:] for row in crop2]
    c2_minus = [row[:] for row in crop2]
    c2_plus[idx][dim] += h
    c2_minus[idx][dim] -= h
    return (f(c2_plus) - f(c2_minus)) / (2.0 * h)


def main() -> None:
    square = [
        [1.0, 0.0],
        [0.0, 1.0],
        [-1.0, 0.0],
        [0.0, -1.0],
    ]

    print("=== 1. Normal Control (crop1 == crop2, 4 orthogonal points on S^1) ===")
    ctrl = eval_both(square, square)
    l_exact = -math.log(math.sqrt(2.0))
    print(f"Analytical L_koleo(crop1)   : {l_exact:.8f}")
    print(f"Computed   L_koleo(crop1)   : {ctrl['l1']:.8f}  nn={ctrl['nn1']}")
    print(f"Computed   L_koleo(crop2)   : {ctrl['l2']:.8f}  nn={ctrl['nn2']}")
    print(f"Paper backprop  (0.1 * L1)  : {ctrl['paper_backprop']:.8f}")
    print(
        f"Code  backprop  0.1*(L1+L2) : {ctrl['code_backprop']:.8f}"
        f"  (ratio vs paper = {ctrl['backprop_ratio']:.6f}x)"
    )
    print(
        f"Code  logged    backprop/2  : {ctrl['code_logged']:.8f}"
        f"  (ratio vs backprop = {ctrl['log_ratio_vs_backprop']:.6f}x)"
    )
    assert abs(float(ctrl["l1"]) - l_exact) < 1e-6
    assert abs(float(ctrl["backprop_ratio"]) - 2.0) < 1e-9
    assert abs(float(ctrl["log_ratio_vs_backprop"]) - 0.5) < 1e-9

    print("\n=== 2. Minimal Counterexample (perturb ONLY crop2[1] near crop2[0]) ===")
    theta = 0.1
    crop2_shifted = [
        [1.0, 0.0],
        [math.cos(theta), math.sin(theta)],
        [-1.0, 0.0],
        [0.0, -1.0],
    ]
    ce = eval_both(square, crop2_shifted)
    d_pair = math.sqrt((1.0 - math.cos(theta)) ** 2 + math.sin(theta) ** 2)
    l2_exact = (-2.0 * math.log(d_pair) - 2.0 * math.log(math.sqrt(2.0))) / 4.0
    print(f"d(crop2[0], crop2[1])       : {d_pair:.8f}")
    print(f"Analytical L_koleo(crop2)   : {l2_exact:.8f}")
    print(f"Computed   L_koleo(crop2)   : {ce['l2']:.8f}  nn={ce['nn2']}")
    print(f"Paper backprop  (0.1 * L1)  : {ce['paper_backprop']:.8f}  (unchanged)")
    print(
        f"Code  backprop  0.1*(L1+L2) : {ce['code_backprop']:.8f}"
        f"  (diff = {float(ce['code_backprop']) - float(ce['paper_backprop']):+.8f})"
    )
    print(
        f"Code  logged    backprop/2  : {ce['code_logged']:.8f}"
        f"  (understates code backprop by {float(ce['code_backprop']) - float(ce['code_logged']):+.8f})"
    )
    assert abs(float(ce["l2"]) - l2_exact) < 1e-6

    print("\n=== 3. Central-difference gradient w.r.t. crop2[1].y (coord dim=1) ===")
    grad_analytic_code = KOLEO_WEIGHT * (-0.25 / math.tan(theta / 2.0)) * math.cos(theta)
    print(f"Analytical d(code_backprop)/d(crop2[1].y) : {grad_analytic_code:.8f}")
    for h in (1e-5, 1e-6, 1e-7):
        gp = central_diff_grad_crop2_coord(square, crop2_shifted, 1, 1, h, "paper_backprop")
        gc = central_diff_grad_crop2_coord(square, crop2_shifted, 1, 1, h, "code_backprop")
        gl = central_diff_grad_crop2_coord(square, crop2_shifted, 1, 1, h, "code_logged")
        err = abs(gc - grad_analytic_code)
        print(
            f"h={h:.0e} | d_paper={gp:.8f} | d_code={gc:.8f}"
            f" | d_logged={gl:.8f} | err_vs_analytic={err:.2e}"
        )
        assert gp == 0.0
        assert err < 1e-6

    print("\n=== 4. Illustrative logging vs backprop total check ===")
    dino_global, dino_local, ibot_raw = 0.5, 4.0, 2.0
    backprop_total = dino_local + dino_global + float(ctrl["code_backprop"]) + ibot_raw
    logged_total = dino_local + dino_global + float(ctrl["code_logged"]) + (ibot_raw / 2.0)
    print(f"Illustrative backprop loss_accumulator : {backprop_total:.8f}")
    print(f"Illustrative logged   sum(loss_dict)   : {logged_total:.8f}")
    print(f"Unlogged discrepancy (backprop-logged) : {backprop_total - logged_total:.8f}")
    print("ALL CHECKS PASSED.")


if __name__ == "__main__":
    main()
