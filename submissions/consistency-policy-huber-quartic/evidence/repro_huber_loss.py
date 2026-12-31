"""Offline verification for Consistency Policy (RSS 2024) Huber_Loss vs Eq. (4).

Pinned upstream source:
  Repo:   https://github.com/Aaditya-Prasad/Consistency-Policy
  Commit: eed0c465d3c1aa6dcf22f10e784df07dec06beac
  File:   consistency_policy/diffusion.py (lines 702-724)
  SHA256: 1adf30786f5fd48933674db316602a8893ebf6b744db286216b7969a37db8dac

Zero-dependency Python 3.9+ script (standard library only, no PyTorch required):
  1. Optionally checks a local copy of diffusion.py against the pinned SHA-256
     and asserts the exact Huber_Loss lines (702-724).
  2. Compares three loss formulas on normal controls, minimal 1D counterexamples,
     and the Robomimic Square / Tool Hang tensor shape (B=1, T=16, D_a=10, D=160):
       - Paper Eq. (4):            d(x, y) = sqrt(||x - y||_2^2 + c^2) - c
       - Elementwise Pseudo-Huber: mean_i(sqrt((x_i - y_i)^2 + c^2) - c)
       - Repo Huber_Loss:          mean_i(sqrt(((x_i - y_i)^2)^2 + c^2) - c)
  3. Verifies analytic partial derivatives dL/de_0 against central finite
     differences at h in {1e-5, 1e-6, 1e-7}.

License: MITNC-1.0 (No Claude)
"""

from __future__ import annotations

import hashlib
import math
import sys
from pathlib import Path
from typing import Sequence

EXPECTED_DIFFUSION_SHA256 = (
    "1adf30786f5fd48933674db316602a8893ebf6b744db286216b7969a37db8dac"
)


def resolve_delta(shape_no_batch: Sequence[int], delta: float) -> float:
    if delta == -1:
        return math.sqrt(math.prod(shape_no_batch)) * 0.00054
    return float(delta)


def paper_eq4_loss(
    errors: Sequence[float],
    delta: float,
    weight: float = 1.0,
) -> float:
    """Prasad et al. (RSS 2024) Eq. (4): sqrt(||x - y||_2^2 + c^2) - c."""
    c = resolve_delta((len(errors),), delta)
    sq_norm = sum(e * e for e in errors)
    return weight * (math.sqrt(sq_norm + c * c) - c)


def elem_pseudo_huber_loss(
    errors: Sequence[float],
    delta: float,
    weight: float = 1.0,
) -> float:
    """Elementwise Pseudo-Huber (no double-squaring): mean(sqrt(e_i^2 + c^2) - c)."""
    c = resolve_delta((len(errors),), delta)
    vals = [weight * (math.sqrt(e * e + c * c) - c) for e in errors]
    return sum(vals) / len(vals)


def repo_huber_loss(
    errors: Sequence[float],
    delta: float,
    weight: float = 1.0,
) -> float:
    """Exact math of consistency_policy/diffusion.py#L702-L724 (B=1).

    mse = F.mse_loss(pred, target, reduction="none")  -> e_i ** 2
    loss = torch.sqrt(mse**2 + delta**2) - delta      -> sqrt(e_i**4 + c**2) - c
    if weights is not None: loss = torch.einsum("b T D, b -> b T D", loss, weights)
    return loss.mean()
    """
    c = resolve_delta((len(errors),), delta)
    vals = []
    for e in errors:
        mse = e * e
        vals.append(weight * (math.sqrt(mse * mse + c * c) - c))
    return sum(vals) / len(vals)


def analytic_grad_e0(
    kind: str, errors: Sequence[float], delta: float, weight: float = 1.0
) -> float:
    """Analytic partial derivative d(loss)/d(e_0)."""
    d = len(errors)
    c = resolve_delta((d,), delta)
    e0 = errors[0]
    if kind == "paper":
        sq_norm = sum(e * e for e in errors)
        return weight * e0 / math.sqrt(sq_norm + c * c)
    if kind == "elem":
        return (weight / d) * e0 / math.sqrt(e0 * e0 + c * c)
    if kind == "repo":
        return (weight / d) * (2.0 * (e0**3)) / math.sqrt((e0**4) + c * c)
    raise ValueError(kind)


def central_diff_e0(
    fn, errors: Sequence[float], delta: float, h: float, weight: float = 1.0
) -> float:
    e_plus = list(errors)
    e_minus = list(errors)
    e_plus[0] += h
    e_minus[0] -= h
    return (fn(e_plus, delta, weight) - fn(e_minus, delta, weight)) / (2.0 * h)


def check_source_file(path: Path) -> None:
    raw = path.read_bytes()
    sha256 = hashlib.sha256(raw).hexdigest()
    assert sha256 == EXPECTED_DIFFUSION_SHA256, (
        f"Unexpected SHA-256: {sha256} != {EXPECTED_DIFFUSION_SHA256}"
    )
    lines = raw.decode("utf-8").splitlines()
    snippet = lines[701:724]
    assert snippet[0].startswith("def Huber_Loss(pred, target, delta = 0, weights = None):")
    assert 'mse = F.mse_loss(pred, target, reduction = "none")' in snippet[13]
    assert "loss = torch.sqrt(mse**2 + delta**2) - delta" in snippet[15]
    print(f"[SOURCE] Verified diffusion.py SHA-256 = {sha256}")
    print("[SOURCE] Confirmed Huber_Loss lines 702-724 (mse**2 inside sqrt).")


def main() -> None:
    if len(sys.argv) > 1:
        check_source_file(Path(sys.argv[1]))

    print("=== 1. 1D Exact Controls & Minimal Counterexamples (D=1, delta=-1) ===")
    c_1d = resolve_delta((1,), -1)
    print(f"c(D=1) = {c_1d:.8f}, crossover sqrt(c) = {math.sqrt(c_1d):.8f}")

    assert paper_eq4_loss([0.0], -1) == 0.0
    assert elem_pseudo_huber_loss([0.0], -1) == 0.0
    assert repo_huber_loss([0.0], -1) == 0.0

    p1 = paper_eq4_loss([1.0], -1)
    el1 = elem_pseudo_huber_loss([1.0], -1)
    r1 = repo_huber_loss([1.0], -1)
    assert math.isclose(p1, r1, rel_tol=0.0, abs_tol=1e-15)
    assert math.isclose(el1, r1, rel_tol=0.0, abs_tol=1e-15)
    print(f"CONTROL  e=0.00 : paper=0.0000000000  elem=0.0000000000  repo=0.0000000000")
    print(f"CONTROL  e=1.00 : paper={p1:.10f}  elem={el1:.10f}  repo={r1:.10f}  (identical)")

    for e in (0.01, 0.02, 2.0, 4.0):
        p = paper_eq4_loss([e], -1)
        el = elem_pseudo_huber_loss([e], -1)
        r = repo_huber_loss([e], -1)
        print(
            f"1D       e={e:<5.2f}: paper={p:.10e}  elem={el:.10e}  repo={r:.10e}  repo/paper={r/p:.4f}x"
        )

    print(
        f"1D small-error ratio (e=0.02 / e=0.01): "
        f"paper={paper_eq4_loss([0.02], -1) / paper_eq4_loss([0.01], -1):.4f}x, "
        f"repo={repo_huber_loss([0.02], -1) / repo_huber_loss([0.01], -1):.4f}x"
    )
    print(
        f"1D outlier ratio     (e=4.00 / e=2.00): "
        f"paper={paper_eq4_loss([4.0], -1) / paper_eq4_loss([2.0], -1):.4f}x, "
        f"repo={repo_huber_loss([4.0], -1) / repo_huber_loss([2.0], -1):.4f}x"
    )

    print("\n=== 2. Robomimic Square / Tool Hang Shape (B=1, T=16, D_a=10, D=160, delta=-1) ===")
    d = 160
    c_160 = resolve_delta((16, 10), -1)
    print(
        f"c(D=160) = {c_160:.10f} (matches YAML comment 0.0068305197), "
        f"crossover sqrt(c) = {math.sqrt(c_160):.6f}"
    )

    print("\n-- Case A: Single-coordinate outlier e0, remaining 159 coords = 0 --")
    vals_a = {}
    for e0 in (1.0, 2.0, 4.0):
        vec = [e0] + [0.0] * (d - 1)
        p = paper_eq4_loss(vec, -1)
        el = elem_pseudo_huber_loss(vec, -1)
        r = repo_huber_loss(vec, -1)
        vals_a[e0] = (p, el, r)
        print(f"e0={e0:<4.1f}: paper={p:.8f}  elem={el:.8f}  repo={r:.8f}")
    print(
        f"Ratio e0=4 / e0=2: "
        f"paper={vals_a[4.0][0] / vals_a[2.0][0]:.4f}x, "
        f"elem={vals_a[4.0][1] / vals_a[2.0][1]:.4f}x, "
        f"repo={vals_a[4.0][2] / vals_a[2.0][2]:.4f}x"
    )

    print("\n-- Case B: Uniform small error across all 160 coordinates --")
    vals_b = {}
    for e in (0.01, 0.02, 0.05):
        vec = [e] * d
        p = paper_eq4_loss(vec, -1)
        el = elem_pseudo_huber_loss(vec, -1)
        r = repo_huber_loss(vec, -1)
        vals_b[e] = (p, el, r)
        print(f"e={e:<5.2f}: paper={p:.8e}  elem={el:.8e}  repo={r:.8e}")
    print(
        f"Ratio e=0.02 / e=0.01: "
        f"paper={vals_b[0.02][0] / vals_b[0.01][0]:.4f}x, "
        f"elem={vals_b[0.02][1] / vals_b[0.01][1]:.4f}x, "
        f"repo={vals_b[0.02][2] / vals_b[0.01][2]:.4f}x (2^4 = 16.0000)"
    )

    print("\n-- Case C: Default delta=0 (D=160, single coord e0=2.0) --")
    vec_c = [2.0] + [0.0] * (d - 1)
    p0 = paper_eq4_loss(vec_c, 0.0)
    el0 = elem_pseudo_huber_loss(vec_c, 0.0)
    r0 = repo_huber_loss(vec_c, 0.0)
    mse_direct = sum(e * e for e in vec_c) / d
    assert math.isclose(r0, mse_direct, rel_tol=0.0, abs_tol=1e-15)
    print(
        f"delta=0, e0=2.0: paper(L2 norm)={p0:.6f}  elem(L1 MAE)={el0:.6f}  "
        f"repo={r0:.6f} == MSE({mse_direct:.6f})"
    )

    t_val, data_std = 0.5, 0.5
    w_karras = (t_val**2 + data_std**2) / ((t_val * data_std) ** 2)
    r_w2 = repo_huber_loss([2.0] + [0.0] * (d - 1), -1, weight=w_karras)
    r_w4 = repo_huber_loss([4.0] + [0.0] * (d - 1), -1, weight=w_karras)
    assert math.isclose(r_w4 / r_w2, vals_a[4.0][2] / vals_a[2.0][2], rel_tol=1e-12)
    print(
        f"\n-- Case D: Karras weight w(t=0.5, data_std=0.5)={w_karras:.1f} "
        f"preserves outlier ratio {r_w4 / r_w2:.4f}x --"
    )

    print("\n=== 3. Analytic Gradients vs Central Finite Differences (D=160, delta=-1) ===")
    test_points = [
        ("small_uniform_0.01", [0.01] * d),
        ("outlier_single_2.0", [2.0] + [0.0] * (d - 1)),
        ("outlier_single_4.0", [4.0] + [0.0] * (d - 1)),
    ]
    fns = [
        ("paper", paper_eq4_loss),
        ("elem", elem_pseudo_huber_loss),
        ("repo", repo_huber_loss),
    ]
    for label, vec in test_points:
        print(f"\nPoint: {label}")
        for kind, fn in fns:
            g_exact = analytic_grad_e0(kind, vec, -1)
            max_err = max(
                abs(g_exact - central_diff_e0(fn, vec, -1, h))
                for h in (1e-5, 1e-6, 1e-7)
            )
            assert max_err < 1e-7, f"FD mismatch for {label}/{kind}: {max_err}"
            print(
                f"  {kind:5s}: dL/de0 = {g_exact:.10e}  (max FD err over h=1e-5..1e-7: {max_err:.2e})"
            )

    print("\nALL ASSERTIONS PASSED.")


if __name__ == "__main__":
    main()
