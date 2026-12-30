"""Standalone stdlib-only verification for ORPO (arXiv:2403.07691v2)
vs official repo xfactlab/orpo (commit 208d2d648068e700cbb1ae0e8320b1dc99b014ec).

Primary claim:
  src/orpo_trainer.py:33 computes
      mask = chosen_attention_mask[:, :-1] - prompt_attention_mask[:, 1:]
  to mask shifted causal-LM log-probs (logits[:, :-1] predicting chosen_inputs[:, 1:]).
  Under main.py:34-35,108-122 (pad_token_id = eos_token_id, padding_side = 'right',
  padding = 'max_length'), any padded sequence (len(prompt) + len(response) < max_length)
  gets an extra 1 in `mask` at index (P + R - 1), selecting the first trailing PAD token
  as a response target and inflating the denominator from R to R + 1.

Usage:
  python3 -I repro_orpo_mask_shift.py
  python3 -I repro_orpo_mask_shift.py --torch-repo path/to/xfactlab-orpo
"""

import argparse
import ast
import math
from pathlib import Path
from typing import List, Optional, Tuple


def sigmoid(x: float) -> float:
    if x >= 0.0:
        return 1.0 / (1.0 + math.exp(-x))
    e = math.exp(x)
    return e / (1.0 + e)


def log_odds_and_loss(log_pw: float, log_pl: float) -> Tuple[float, float]:
    """Matches Eq. (5) of arXiv:2403.07691v2 and src/orpo_trainer.py:81-83."""
    log_odds = (log_pw - log_pl) - (
        math.log1p(-math.exp(log_pw)) - math.log1p(-math.exp(log_pl))
    )
    loss_or = -math.log(sigmoid(log_odds))
    return log_odds, loss_or


def compute_logps_paper(
    prompt_attn: List[int],
    chosen_ids: List[int],
    chosen_attn: List[int],
    next_token_logps: List[float],
) -> Tuple[float, List[int], List[int]]:
    """Aligned causal-LM response mask: chosen_attn[1:] - prompt_attn[1:]."""
    mask = [c - p for c, p in zip(chosen_attn[1:], prompt_attn[1:])]
    selected_targets = [tok for tok, m in zip(chosen_ids[1:], mask) if m == 1]
    masked_vals = [lp for lp, m in zip(next_token_logps, mask) if m == 1]
    return sum(masked_vals) / sum(mask), mask, selected_targets


def compute_logps_repo(
    prompt_attn: List[int],
    chosen_ids: List[int],
    chosen_attn: List[int],
    next_token_logps: List[float],
) -> Tuple[float, List[int], List[int]]:
    """Exact index logic of xfactlab/orpo src/orpo_trainer.py:33-36:
    mask = chosen_attention_mask[:, :-1] - prompt_attention_mask[:, 1:]
    """
    mask = [c - p for c, p in zip(chosen_attn[:-1], prompt_attn[1:])]
    selected_targets = [tok for tok, m in zip(chosen_ids[1:], mask) if m == 1]
    masked_vals = [lp for lp, m in zip(next_token_logps, mask) if m == 1]
    return sum(masked_vals) / sum(mask), mask, selected_targets


def run_stdlib_checks() -> None:
    PAD_EQ_EOS = 2

    print("=== 1. NORMAL CONTROL (unpadded: P=2, R=2, T=4) ===")
    p_attn = [1, 1, 0, 0]
    c_ids = [10, 11, 20, 2]
    c_attn = [1, 1, 1, 1]
    logps = [-1.5, -0.4, -0.2]
    p_val, p_m, p_t = compute_logps_paper(p_attn, c_ids, c_attn, logps)
    r_val, r_m, r_t = compute_logps_repo(p_attn, c_ids, c_attn, logps)
    print(f"paper: mask={p_m}, targets={p_t}, denom={sum(p_m)}, avg_logp={p_val:.6f}")
    print(f"repo : mask={r_m}, targets={r_t}, denom={sum(r_m)}, avg_logp={r_val:.6f}")
    print(f"diff = {r_val - p_val:.6e}")
    assert p_m == r_m and abs(r_val - p_val) < 1e-12

    print("\n=== 2. MINIMAL COUNTEREXAMPLE (1 right-pad token: P=2, R=2, T=5, PAD=EOS=2) ===")
    p_attn = [1, 1, 0, 0, 0]
    w_ids = [10, 11, 20, 2, PAD_EQ_EOS]
    w_attn = [1, 1, 1, 1, 0]
    w_logps = [-1.5, -0.2, -0.2, -4.0]
    l_ids = [10, 11, 30, 2, PAD_EQ_EOS]
    l_attn = [1, 1, 1, 1, 0]
    l_logps = [-1.5, -0.3, -0.3, -0.1]

    pw_p, mw_p, tw_p = compute_logps_paper(p_attn, w_ids, w_attn, w_logps)
    pw_r, mw_r, tw_r = compute_logps_repo(p_attn, w_ids, w_attn, w_logps)
    pl_p, _, _ = compute_logps_paper(p_attn, l_ids, l_attn, l_logps)
    pl_r, _, _ = compute_logps_repo(p_attn, l_ids, l_attn, l_logps)

    lo_p, loss_p = log_odds_and_loss(pw_p, pl_p)
    lo_r, loss_r = log_odds_and_loss(pw_r, pl_r)
    print(f"chosen paper: mask={mw_p}, targets={tw_p}, denom={sum(mw_p)}, avg_logp={pw_p:.6f}")
    print(f"chosen repo : mask={mw_r}, targets={tw_r}, denom={sum(mw_r)}, avg_logp={pw_r:.6f}")
    print(f"reject paper: avg_logp={pl_p:.6f} | repo: avg_logp={pl_r:.6f}")
    print(f"paper pair: log_odds={lo_p:+.6f}, L_OR={loss_p:.6f} (ranking: {'w>l' if lo_p > 0 else 'w<l'})")
    print(f"repo  pair: log_odds={lo_r:+.6f}, L_OR={loss_r:.6f} (ranking: {'w>l' if lo_r > 0 else 'w<l'})")
    assert lo_p > 0.0 and lo_r < 0.0

    print("\n=== 2b. SYMMETRIC TRAILING-PAD CONTROL (PAD logp = -0.5 for both) ===")
    w_logps_sym = [-1.5, -0.2, -0.2, -0.5]
    l_logps_sym = [-1.5, -0.3, -0.3, -0.5]
    pw_ps, _, _ = compute_logps_paper(p_attn, w_ids, w_attn, w_logps_sym)
    pw_rs, _, _ = compute_logps_repo(p_attn, w_ids, w_attn, w_logps_sym)
    pl_ps, _, _ = compute_logps_paper(p_attn, l_ids, l_attn, l_logps_sym)
    pl_rs, _, _ = compute_logps_repo(p_attn, l_ids, l_attn, l_logps_sym)
    lo_ps, loss_ps = log_odds_and_loss(pw_ps, pl_ps)
    lo_rs, loss_rs = log_odds_and_loss(pw_rs, pl_rs)
    pct_inc = (loss_rs / loss_ps - 1.0) * 100.0
    print(f"paper: log_pw={pw_ps:.6f}, log_pl={pl_ps:.6f}, log_odds={lo_ps:+.6f}, L_OR={loss_ps:.6f}")
    print(f"repo : log_pw={pw_rs:.6f}, log_pl={pl_rs:.6f}, log_odds={lo_rs:+.6f}, L_OR={loss_rs:.6f} (+{pct_inc:.1f}%)")

    print("\n=== 2c. DISTINCT PAD TOKEN CHECK (PAD=99 != EOS=2, PAD logp = -10.0) ===")
    PAD_DIST = 99
    w_ids_d = [10, 11, 20, 2, PAD_DIST]
    w_logps_d = [-1.5, -0.2, -0.2, -10.0]
    pw_pd, mw_pd, tw_pd = compute_logps_paper(p_attn, w_ids_d, w_attn, w_logps_d)
    pw_rd, mw_rd, tw_rd = compute_logps_repo(p_attn, w_ids_d, w_attn, w_logps_d)
    print(f"paper: mask={mw_pd}, targets={tw_pd}, denom={sum(mw_pd)}, avg_logp={pw_pd:.6f}")
    print(f"repo : mask={mw_rd}, targets={tw_rd}, denom={sum(mw_rd)}, avg_logp={pw_rd:.6f}")
    assert tw_rd[-1] == PAD_DIST

    print("\n=== 3. ADJACENT NOTE: PAPER EQ. (6)-(7) / APP. A GRADIENT SIGN (FD CHECK) ===")
    uw, ul = -0.5, -1.0
    pw, pl = math.exp(uw), math.exp(ul)
    delta = 1.0 / (1.0 + (pw / (1.0 - pw)) / (pl / (1.0 - pl)))
    paper_gw = +delta / (1.0 - pw)
    paper_gl = -delta / (1.0 - pl)
    for h in (1e-4, 1e-6, 1e-8):
        _, lpw = log_odds_and_loss(uw + h, ul)
        _, lmw = log_odds_and_loss(uw - h, ul)
        _, lpl = log_odds_and_loss(uw, ul + h)
        _, lml = log_odds_and_loss(uw, ul - h)
        fd_w = (lpw - lmw) / (2.0 * h)
        fd_l = (lpl - lml) / (2.0 * h)
        print(
            f"h={h:.0e}: fd_w={fd_w:+.8f} (paper={paper_gw:+.8f}, -paper={-paper_gw:+.8f}) | "
            f"fd_l={fd_l:+.8f} (paper={paper_gl:+.8f}, -paper={-paper_gl:+.8f})"
        )


def run_torch_ast_check(repo_dir: Optional[Path]) -> None:
    if repo_dir is None:
        return
    try:
        import torch  # type: ignore
    except ImportError:
        print("\n[skip] --torch-repo given, but PyTorch is not installed.")
        return

    src_path = repo_dir / "src" / "orpo_trainer.py"
    tree = ast.parse(src_path.read_text(encoding="utf-8"))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "ORPOTrainer")
    fn = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "compute_logps")
    ns = {"torch": torch}
    exec(compile(ast.Module(body=[fn], type_ignores=[]), str(src_path), "exec"), ns)
    compute_logps = ns["compute_logps"]

    def make_logits(target_logps: List[Tuple[int, float]], vocab: int = 128):
        logits = torch.full((1, len(target_logps) + 1, vocab), -30.0, dtype=torch.float32)
        for j, (tok, lp) in enumerate(target_logps):
            p = math.exp(lp)
            other = max(1.0 - p, 1e-12)
            logits[0, j, tok] = math.log(p)
            logits[0, j, 50] = math.log(other)
        return logits

    print("\n=== 4. OPTIONAL PYTORCH AST EXECUTION OF VERBATIM compute_logps ===")
    p_attn_c = torch.tensor([[1, 1, 0, 0]])
    w_ids_c = torch.tensor([[10, 11, 20, 2]])
    w_attn_c = torch.tensor([[1, 1, 1, 1]])
    w_logits_c = make_logits([(11, -1.5), (20, -0.4), (2, -0.2)])
    print(f"control (fp32): {compute_logps(None, p_attn_c, w_ids_c, w_attn_c, w_logits_c).item():.6f}")

    p_attn = torch.tensor([[1, 1, 0, 0, 0]])
    w_ids = torch.tensor([[10, 11, 20, 2, 2]])
    w_attn = torch.tensor([[1, 1, 1, 1, 0]])
    w_logits = make_logits([(11, -1.5), (20, -0.2), (2, -0.2), (2, -4.0)])
    l_ids = torch.tensor([[10, 11, 30, 2, 2]])
    l_attn = torch.tensor([[1, 1, 1, 1, 0]])
    l_logits = make_logits([(11, -1.5), (30, -0.3), (2, -0.3), (2, -0.1)])
    for label, dtype in [("fp32", torch.float32), ("bf16", torch.bfloat16)]:
        pw = compute_logps(None, p_attn, w_ids, w_attn, w_logits.to(dtype))
        pl = compute_logps(None, p_attn, l_ids, l_attn, l_logits.to(dtype))
        lo = (pw - pl) - (torch.log1p(-torch.exp(pw)) - torch.log1p(-torch.exp(pl)))
        loss = -torch.log(torch.nn.functional.sigmoid(lo))
        print(f"counterexample ({label}): pos={pw.item():.6f}, neg={pl.item():.6f}, log_odds={lo.item():+.6f}, L_OR={loss.item():.6f}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify ORPO compute_logps right-pad mask shift.")
    parser.add_argument("--torch-repo", type=Path, default=None, help="Optional local clone of xfactlab/orpo for AST PyTorch check.")
    args = parser.parse_args()
    run_stdlib_checks()
    run_torch_ast_check(args.torch_repo)


if __name__ == "__main__":
    main()
