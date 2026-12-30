#!/usr/bin/env python3
"""Deterministic arithmetic recomputation for the StarVLA (arXiv:2604.05014v1/v2) submission.

Original script created for Paper Broadside (code/docs license target: MITNC-1.0 (No Claude)).
Third-party numeric inputs are transcribed from attributed public sources listed in
./sources.md (arXiv:2604.05014v1 CC BY 4.0; arXiv:2604.05014v2 CC BY-NC-ND 4.0;
separate paper arXiv:2604.11757v2 CC BY 4.0 / v3 CC BY-NC-ND 4.0; starVLA/starVLA MIT;
public GitHub issue #424; and concise numeric summaries from Hugging Face model cards).

Rounding policy:
- All arithmetic uses decimal.Decimal (avoiding binary floating-point artifacts) and
  fractions.Fraction (for exact episode-count checks under an explicit 24-ep/run assumption).
- 1-dp table checks compare against ROUND_HALF_UP (standard academic table rounding).
- Where ROUND_HALF_UP and ROUND_HALF_EVEN diverge (e.g., 0.41665 or 97.850), both are reported.

This script does NOT download checkpoints, parse raw .log files, or run robot rollouts.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_EVEN, ROUND_HALF_UP
from fractions import Fraction


def d(val: str) -> Decimal:
    return Decimal(val)


def dmean(vals: tuple[Decimal, ...]) -> Decimal:
    return sum(vals, Decimal("0")) / Decimal(len(vals))


def q1_up(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def q1_even(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.1"), rounding=ROUND_HALF_EVEN)


def q2_up(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def q2_even(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN)


def q4_up(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def fmt_pp(delta: Decimal) -> str:
    return f"{delta:+.2f} pp"


@dataclass(frozen=True)
class RevisionRowCheck:
    label: str
    values: tuple[Decimal, ...]
    v1_printed: Decimal
    v2_printed: Decimal
    website_printed: Decimal | None
    category: str
    note: str


@dataclass(frozen=True)
class RowCheck:
    label: str
    values: tuple[Decimal, ...]
    printed_avg: Decimal
    note: str


def main() -> None:
    print("=== 1. arXiv:2604.05014 v1 vs v2 (2026-12-27) & Live Website (2026-12-30) ===")
    rev_rows = [
        RevisionRowCheck(
            label="Table 3 | WidowX | StarVLA-OFT (65K)",
            values=(d("90.3"), d("38.5"), d("29.7"), d("100.0")),
            v1_printed=d("64.6"),
            v2_printed=d("64.6"),
            website_printed=d("64.6"),
            category="unchanged",
            note="rounded 1dp matches 64.6",
        ),
        RevisionRowCheck(
            label="Table 3 | WidowX | pi0-FAST (-)",
            values=(d("29.1"), d("21.9"), d("10.8"), d("66.6")),
            v1_printed=d("48.3"),
            v2_printed=d("32.1"),
            website_printed=d("48.3"),
            category="arithmetic-verifiable",
            note="revised in v2; no matching explanation found in checked paper/version notes; live fetch 2026-12-30 showed 48.3",
        ),
        RevisionRowCheck(
            label="Table 3 | WidowX | Magma (-)",
            values=(d("37.5"), d("31.0"), d("12.7"), d("60.5")),
            v1_printed=d("35.8"),
            v2_printed=d("35.4"),
            website_printed=d("35.8"),
            category="arithmetic-verifiable",
            note="revised in v2; no matching explanation found in checked paper/version notes; live fetch 2026-12-30 showed 35.8",
        ),
        RevisionRowCheck(
            label="Table 4 | Google VM | SpatialVLA (3 tasks)",
            values=(d("86.0"), d("77.9"), d("57.4")),
            v1_printed=d("75.1"),
            v2_printed=d("73.8"),
            website_printed=d("75.1"),
            category="arithmetic-verifiable",
            note="revised in v2; no matching explanation found in checked paper/version notes; live fetch 2026-12-30 showed 75.1",
        ),
        RevisionRowCheck(
            label="Table 4 | Google VM | StarVLA-OFT",
            values=(d("95.3"), d("75.0"), d("68.8"), d("66.1")),
            v1_printed=d("76.0"),
            v2_printed=d("76.3"),
            website_printed=d("76.0"),
            category="arithmetic-verifiable",
            note="revised in v2; no matching explanation found in checked paper/version notes; live fetch 2026-12-30 showed 76.0",
        ),
        RevisionRowCheck(
            label="Table 4 | Google VA | StarVLA-OFT",
            values=(d("91.3"), d("75.1"), d("55.0"), d("59.4")),
            v1_printed=d("70.2"),
            v2_printed=d("70.2"),
            website_printed=d("70.2"),
            category="unchanged",
            note="exact match",
        ),
        RevisionRowCheck(
            label="Table 9 | LIBERO avg | StarVLA-OFT",
            values=(d("99.0"), d("99.8"), d("98.5"), d("94.1")),
            v1_printed=d("98.8"),
            v2_printed=d("97.9"),
            website_printed=None,
            category="arithmetic-verifiable",
            note="exact 97.850 (half-up 97.9 / half-even 97.8); revised in v2; no matching explanation found in checked paper/version notes",
        ),
    ]

    for row in rev_rows:
        computed = dmean(row.values)
        d_v1 = computed - row.v1_printed
        d_v2 = computed - row.v2_printed
        site_str = f"{row.website_printed:.1f}" if row.website_printed is not None else "n/a"
        print(
            f"- {row.label}: computed={computed:.3f} (half-up={q1_up(computed):.1f}, "
            f"half-even={q1_even(computed):.1f}) | v1={row.v1_printed:.1f} "
            f"(comp-v1={d_v1:+.3f} pp) | v2={row.v2_printed:.1f} (comp-v2={d_v2:+.3f} pp) | "
            f"site={site_str} | [{row.category}] {row.note}"
        )
        assert q1_up(computed) == row.v2_printed, f"v2 mismatch for {row.label}"

    # Single-cell v1->v2 revision (origin not determinable from arithmetic alone)
    print(
        "- Table 6 | RoboCasa-GR1 | StarVLA-pi | PnPNovelFromCuttingboardToPan: "
        "v1=70.0 | v2=60.0 | delta=-10.0 pp | [single-cell/non-arithmetic-only] "
        "cause cannot be determined from arithmetic alone"
    )

    assert dmean(rev_rows[1].values) == d("32.1")
    assert dmean(rev_rows[1].values) - d("48.3") == d("-16.2")
    assert dmean(rev_rows[2].values) == d("35.425")
    assert q1_up(dmean(rev_rows[3].values)) == d("73.8")
    assert dmean(rev_rows[4].values) == d("76.3")
    assert dmean(rev_rows[4].values) - d("76.0") == d("0.3")
    assert dmean(rev_rows[6].values) == d("97.85")
    assert q1_up(dmean(rev_rows[6].values)) == d("97.9")
    assert q1_even(dmean(rev_rows[6].values)) == d("97.8")

    print("\n=== 1b. Cross-Paper Generalist SimplerEnv & Interval Check (2604.05014v2 vs 2604.11757v3) ===")
    cross_paper = [
        ("WidowX", d("70.2"), d("65.2")),
        ("Google VA", d("73.8"), d("69.8")),
        ("Google VM", d("79.3"), d("74.3")),
    ]
    for col, val_a, val_b in cross_paper:
        print(
            f"- {col}: 2604.05014v2 Table 9={val_a:.1f} | "
            f"2604.11757v3 Tables 1/5 & App D={val_b:.1f} | "
            f"diff={val_a - val_b:+.1f} pp (comparability not established)"
        )
    assert d("70.2") - d("65.2") == d("5.0")
    assert d("73.8") - d("69.8") == d("4.0")
    assert d("79.3") - d("74.3") == d("5.0")

    # Deterministic rounding-interval proof for 2604.11757v3 Google VM StarVLA-alpha (Generalist)
    gen_vm_tasks = (d("90.1"), d("82.6"), d("56.3"), d("68.7"))
    gen_vm_mean = dmean(gen_vm_tasks)
    half_ulp = d("0.05")
    mean_lo = dmean(tuple(x - half_ulp for x in gen_vm_tasks))
    mean_hi = dmean(tuple(x + half_ulp for x in gen_vm_tasks))
    print_743_lo = d("74.3") - half_ulp
    print_743_hi = d("74.3") + half_ulp
    interval_gap = mean_lo - print_743_hi
    print(
        f"- 2604.11757v3 Google VM StarVLA-alpha (Generalist): "
        f"values={tuple(str(x) for x in gen_vm_tasks)} | computed={gen_vm_mean:.3f} "
        f"(1dp={q1_up(gen_vm_mean):.1f}) | printed=74.3 | comp-printed={gen_vm_mean - d('74.3'):+.3f} pp"
    )
    print(
        f"  Rounding-interval check (+/-0.05 per 1dp entry): true unweighted mean in "
        f"[{mean_lo:.3f}, {mean_hi:.3f}] vs values rounding to 74.3 in "
        f"[{print_743_lo:.2f}, {print_743_hi:.2f}] | gap={interval_gap:.3f} pp (DISJOINT)"
    )
    assert gen_vm_mean == d("74.425")
    assert mean_lo == d("74.375") and mean_hi == d("74.475")
    assert print_743_lo == d("74.25") and print_743_hi == d("74.35")
    assert mean_lo > print_743_hi and interval_gap == d("0.025")

    print("\n=== 2. Issue #424 (@jzndd Third-Party Reports) Arithmetic ===")
    issue_oft_rows = [
        RowCheck(
            label="WidowX | Qwen2.5-OFT (10K)",
            values=(d("4.17"), d("16.67"), d("0.00"), d("16.67")),
            printed_avg=d("9.38"),
            note="vs docs/model_zoo.md L36 = 41.8%",
        ),
        RowCheck(
            label="WidowX | Qwen3VL-OFT (5K)",
            values=(d("20.83"), d("12.50"), d("8.33"), d("62.50")),
            printed_avg=d("26.04"),
            note="vs docs/model_zoo.md L40 = 42.7% & paper 65K = 64.6%",
        ),
        RowCheck(
            label="Google Robot VM | Qwen3VL-OFT (5K)",
            values=(d("62.00"), d("51.25"), d("26.39"), d("0.00")),
            printed_avg=d("34.91"),
            note="vs paper Table 4 VM v1=76.0% / v2=76.3%",
        ),
    ]

    for row in issue_oft_rows:
        computed = dmean(row.values)
        print(
            f"- {row.label}: values={tuple(str(x) for x in row.values)} | "
            f"computed={computed:.4f}% (half-up 2dp={q2_up(computed):.2f}%) | "
            f"reported={row.printed_avg:.2f}% | {row.note}"
        )
        assert q2_up(computed) == row.printed_avg

    print(
        f"- Gap summary (issue #424 vs reference): "
        f"Qwen2.5-OFT vs model_zoo 41.8 = {fmt_pp(d('9.38') - d('41.8'))}; "
        f"Qwen3VL-OFT 5K vs model_zoo 42.7 = {fmt_pp(d('26.04') - d('42.7'))}; "
        f"Qwen3VL-OFT 5K vs paper 65K 64.6 = {fmt_pp(d('26.04') - d('64.6'))}; "
        f"Google VM 5K vs paper v1 76.0 = {fmt_pp(d('34.91') - d('76.0'))}; "
        f"Google VM 5K vs paper v2 76.3 = {fmt_pp(d('34.91') - d('76.3'))}"
    )

    print("\n=== 3. Non-OFT Counterevidence (Issue #424 @jzndd vs model_zoo) ===")
    non_oft = [
        ("Qwen2.5-PI (30K)", d("63.54"), d("62.5")),
        ("Qwen2.5-GR00T (30K)", d("59.11"), d("63.6")),
        ("Qwen3VL-PI_v3 (50K)", d("69.53"), d("69.8")),
        ("Qwen3VL-GR00T (20K)", d("60.16"), d("65.3")),
    ]
    for name, reported, ref in non_oft:
        print(f"- {name}: reported={reported:.2f}% | ref={ref:.1f}% | diff={fmt_pp(reported - ref)}")

    print("\n=== 4. Hugging Face Model-Card Reported Aggregate Checks ===")
    qwen3_micro_frac = Fraction(164, 384)
    qwen3_micro_pct = Decimal(164 * 100) / Decimal(384)
    print(
        f"- StarVLA/Qwen3VL-OFT-Bridge-RT-1 micro-avg (card L89): "
        f"164/384 = {qwen3_micro_frac} = {qwen3_micro_pct:.4f}% "
        f"(half-up 2dp={q2_up(qwen3_micro_pct):.2f}%) | "
        f"vs model_zoo 42.7 = {fmt_pp(q2_up(qwen3_micro_pct) - d('42.7'))} | "
        f"vs paper 65K 64.6 = {fmt_pp(q2_up(qwen3_micro_pct) - d('64.6'))}"
    )
    assert q2_up(qwen3_micro_pct) == d("42.71")

    # StarVLA/Qwen-OFT-Bridge-RT-1: 14 of 16 logs completed (Carrot run3 & Spoon run3 crashed)
    qwen25_tasks = [
        ("Carrot (PutCarrotOnPlateInScene-v0; run3 crashed)", 3, d("0.3333"), Fraction(1, 3)),
        ("Eggplant", 4, d("0.8750"), Fraction(7, 8)),
        ("Spoon (PutSpoonOnTableClothInScene-v0; run3 crashed)", 3, d("0.3750"), Fraction(3, 8)),
        ("Stack", 4, d("0.0833"), Fraction(1, 12)),
    ]
    total_logs = sum(n for _, n, _, _ in qwen25_tasks)
    w_mean = sum((Decimal(n) * s for _, n, s, _ in qwen25_tasks), Decimal("0")) / Decimal(total_logs)
    eq_mean = dmean(tuple(s for _, _, s, _ in qwen25_tasks))
    eq_frac = sum((f for _, _, _, f in qwen25_tasks), Fraction(0)) / 4
    w_frac = sum((n * f for _, n, _, f in qwen25_tasks), Fraction(0)) / total_logs
    eq_frac_pct = Decimal(eq_frac.numerator * 100) / Decimal(eq_frac.denominator)
    w_frac_pct = Decimal(w_frac.numerator * 100) / Decimal(w_frac.denominator)

    print(f"- StarVLA/Qwen-OFT-Bridge-RT-1 completed logs: {total_logs}/16")
    print(f"  * log-weighted mean (from card 4dp values) = {w_mean:.6f} (4dp={q4_up(w_mean)}, half-up={q2_up(w_mean * 100):.2f}%, card=0.4256)")
    print(f"  * equal-weight 4-task mean (from card 4dp values) = exact {eq_mean:.5f}: ROUND_HALF_UP={q2_up(eq_mean * 100):.2f}% | ROUND_HALF_EVEN={q2_even(eq_mean * 100):.2f}%")
    print(f"  * equal-weight 4-task exact Fraction (assuming 24 valid ep/run: 1/3, 7/8, 3/8, 1/12) = {eq_frac} = {eq_frac_pct:.4f}% (half-up={q2_up(eq_frac_pct):.2f}%)")
    print(f"  * log-weighted exact Fraction (assuming 24 valid ep/run: 143/336) = {w_frac} = {w_frac_pct:.4f}% (half-up={q2_up(w_frac_pct):.2f}%)")
    print(
        f"  * aggregation-method difference (log-weighted minus equal-weight, 4dp): "
        f"{fmt_pp(q2_up(w_mean * 100) - q2_up(eq_mean * 100))} "
        f"(unrounded: {(w_mean - eq_mean) * 100:+.4f} pp; vs model_zoo 41.8%: "
        f"{fmt_pp(q2_up(w_mean * 100) - d('41.8'))})"
    )

    assert total_logs == 14
    assert eq_mean == d("0.41665")
    assert q2_up(eq_mean * 100) == d("41.67")
    assert q2_even(eq_mean * 100) == d("41.66")
    assert eq_frac == Fraction(5, 12)
    assert q2_up(eq_frac_pct) == d("41.67")
    assert w_frac == Fraction(143, 336)
    assert q4_up(w_mean) == d("0.4256")
    assert q2_up(w_frac_pct) == d("42.56")

    print("\nALL ASSERTIONS PASSED.")


if __name__ == "__main__":
    main()
