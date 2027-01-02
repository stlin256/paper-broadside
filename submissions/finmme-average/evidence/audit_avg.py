"""Audit Table 3 Avg. using only the ACL 2025 paper. No models or benchmark code.
Tested with Python 3.12 and pypdfium2==5.13.0.
Download https://aclanthology.org/2025.acl-long.1426.pdf separately.
python audit_avg.py --pdf 2025.acl-long.1426.pdf
"""
import argparse
import hashlib
import re
from fractions import Fraction
from pathlib import Path

import pypdfium2 as pdfium


SHA = "492b06320202bbaaa646fb90e2ace9b81637e14046a922b807de5ffe35b46047"
TABLE2 = (2333, 6466, 2300)
N = sum(TABLE2)
FIG7 = 11208


def parse_rows(text, width):
    """Read paper percentages as integer hundredths of a point."""
    result = {}
    for line in text.splitlines():
        fields = line.rsplit(" ", width)
        if len(fields) == width + 1 and all(
            re.fullmatch(r"\d+\.\d\d", v) for v in fields[1:]
        ):
            result[fields[0]] = tuple(int(v.replace(".", "")) for v in fields[1:])
    assert len(result) == 17
    return result


def read_tables(path):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != SHA:
        raise ValueError("PDF does not match the audited ACL edition")
    with pdfium.PdfDocument(data) as doc:
        stats, averages, sectors, figure = [
            doc[i].get_textpage().get_text_range().replace("\r", "")
            for i in (2, 6, 7, 14)
        ]
    assert all(f"{v:,}" in stats for v in (*TABLE2, N))
    assert f"{FIG7:,}" in figure
    a = parse_rows(averages.split("Table 3:")[0], 8)
    b = parse_rows(sectors.split("Table 4:")[0], 16)
    # The tables use slightly different spelling. Check each row before alignment.
    assert list(b) == [
        name.replace("Qwen2.5-VL", "Qwen-VL-2.5")
        .replace("Qwen2-VL", "Qwen-VL-2")
        .replace("InternVL 2.5-8B", "InternVL-2.5 8B")
        for name in a
    ]
    return a, dict(zip(a, b.values()))


def hits(score, d):
    """Nearest integer count for a rounded percentage, not an observed count."""
    return (score * d + 5000) // 10000


def possible(score, d):
    # Binary single-run hypothesis: |hits/d - score/10000| <= 0.5/10000.
    # Include both endpoints so we cannot reject a case on a tie convention.
    return 2 * abs(10000 * hits(score, d) - score * d) <= d


def denominators(column):
    return [d for d in range(1, FIG7 + 1) if all(possible(v, d) for v in column)]


def splits(table, omit):
    """Find all triples with a common denominator per column and fixed total.
    Test both blocks, each treated as a disjoint partition of the same questions.
    """
    rows = [v for name, v in table.items() if name != omit]
    result = {}
    for offset in (0, 3):
        a, b, c = [denominators([v[j] for v in rows]) for j in range(offset, offset + 3)]
        tail = set(c)
        for total in (N, FIG7):
            result[offset, total] = [
                (x, y, total-x-y) for x in a if x+b[0]+c[0] <= total
                for y in b if x+y+c[0] <= total and total-x-y in tail
            ]
    return result


def main(path):
    a, b = read_tables(path)
    print("ACL 2025, FinMME. Table 3 scores in points. No predictions used.")
    print("PDF SHA256", SHA)
    # Equal mean and a separate three-column weighted control. The slack of
    # 0.01 includes rounding of BOTH the inputs and the reported average.
    eq = {m: Fraction(sum(v[:6]), 6) for m, v in a.items()}
    wt = {m: Fraction(sum(n * x for n, x in zip(TABLE2, v)), N) for m, v in a.items()}
    avg = {m: v[6] for m, v in a.items()}
    good = [m for m in a if abs(eq[m] - avg[m]) <= 1]
    print(f"Equal six within 0.01: {len(good)}/17; Table 2 weighted first three:",
          str(sum(abs(wt[m]-avg[m]) <= 1 for m in a)) + "/17")
    print("Gap = printed Avg. minus mean of all six. Ranks sort Avg. vs equal mean.")
    print("T2 = first three weighted by", TABLE2)
    print("Model                   Avg.   Equal6      Gap       T2   Ranks")
    for name in a:
        rank = 1 + sum(v > avg[name] for v in avg.values())
        new = 1 + sum(v > eq[name] for v in eq.values())
        print(f"{name:21} {avg[name]/100:6.2f} {float(eq[name]/100):8.4f} "
              f"{float((avg[name]-eq[name])/100):+8.4f} {float(wt[name]/100):8.4f} "
              f"{rank:2}->{new:2}" + (" *" if name not in good else ""))

    q7, q72 = "Qwen2-VL 7B", "Qwen2-VL 72B"
    diff = [x-y for x, y in zip(a[q7][:6], a[q72][:6])]
    print("\n7B minus 72B by displayed component:", [d/100 for d in diff])
    print("Any shared nonnegative weights summing to one, allowing rounding:")
    print(f"component-derived gap <= {(max(diff)+1)/100:+.2f}; "
          f"reported Avg. gap >= {(avg[q7]-avg[q72]-1)/100:+.2f}")

    # Countercheck. An alternative score for 7B could be a micro-average.
    # This part assumes rounded binary accuracy, one fixed evaluation set,
    # one label per question per partition, and complete, unweighted coverage.
    print("\nConditional binary-count reconstruction, not observed run sizes.")
    print("Test totals from Table 2 and Figure 7:", N, FIG7)
    d4 = [denominators(col)[0] for col in zip(*b.values())]
    print("Table 4 minima by column:", d4, "sum", sum(d4))
    # If minima sum to FIG7, any positive integer partition of FIG7 must use
    # exactly these minima. All bins below 10000 have unique numerators.
    assert sum(d4) == FIG7 and max(d4) < 10000
    count4 = {m: sum(hits(x, d) for x, d in zip(v, d4)) for m, v in b.items()}
    print("Table 3 denominator triples, all 17 models (column offset, total):", splits(a, None))
    trials = {m: splits(a, m) for m in a}
    fits = {m: s for m, s in trials.items() if any(s.values())}
    print("Omitting each model once, all nonempty cases:", fits)
    assert len(fits) == 1
    omitted, s = next(iter(fits.items()))
    assert len(s[0, FIG7]) == len(s[3, FIG7]) == 1
    for offset in (0, 3):
        ds = s[offset, FIG7][0]
        assert max(ds) < 10000 and sum(ds) == FIG7
        for name, v in a.items():
            if name != omitted:
                assert sum(hits(x, d) for x, d in zip(v[offset:offset+3], ds)) == count4[name]
    print("Both Table 3 triples agree with Table 4 on total hits for all 16 retained models.")
    micro = {m: Fraction(10000*n, FIG7) for m, n in count4.items()}
    for name in (q7, q72):
        print(f"{name}: {count4[name]}/{FIG7} -> {float(micro[name]/100):.6f} points")
    print("Table 4 conditional micro-average matches published Avg. within 0.005:",
          [m for m in a if 2*abs(micro[m]-avg[m]) <= 1])


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pdf", required=True, type=Path)
    main(ap.parse_args().pdf)

