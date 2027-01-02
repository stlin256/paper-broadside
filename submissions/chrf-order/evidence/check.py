"""Compare equations 1 in Popović (WMT 2015, WMT 2017) to her June 2017 CLI."""
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from statistics import mean
import re
import subprocess
import sys
import tempfile


def per_order(hyp, ref, word_order, beta):
    values = []
    for h, r, degree in [(hyp.replace(" ", ""), ref.replace(" ", ""), 6),
                         (hyp.split(), ref.split(), word_order)]:
        for k in range(1, degree + 1):
            h_counts = Counter(zip(*(h[j:] for j in range(k))))
            r_counts = Counter(zip(*(r[j:] for j in range(k))))
            matches = sum((h_counts & r_counts).values())
            p = Fraction(matches, h_counts.total())
            recall = Fraction(matches, r_counts.total())
            values.append((p, recall))
    p_bar, r_bar = map(mean, zip(*values))

    def f(p, r):
        if not p and not r:
            return 0
        return (1 + beta**2) * p * r / (beta**2 * p + r)

    return f(p_bar, r_bar), mean(f(p, r) for p, r in values), values


def run(source, hyp, ref, nw, beta):
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        (folder / "hyp").write_text(hyp + "\n", encoding="ascii")
        (folder / "ref").write_text(ref + "\n", encoding="ascii")
        lines = subprocess.check_output(
            [sys.executable, "-X", "utf8", str(source), "-H", "hyp", "-R", "ref",
             "-nc", "6", "-nw", str(nw), "-b", str(beta), "-s"],
            cwd=folder, text=True).splitlines()
        return [float(line.split()[-1]) for line in lines if line.startswith(("1::", "c6+"))]


def main():
    source = Path(sys.argv[1]).resolve()
    clean = source.read_bytes().replace(b"\r\n", b"\n")
    if sha256(clean).hexdigest() != "ebe6bd1ddf4e1aeb3958ad0b179037f64b165c9ad11202acf67a48104f951ebc":
        raise ValueError("Unexpected chrF++.py")
    for hyp, ref, nw, beta in [
        ("go home", "go home", 2, 2), ("go home now", "go home", 2, 2),
        ("abc def gh ij", "abc def", 2, 2), ("abc def", "abc def gh ij", 2, 2),
        ("abcdefghij", "abcdef", 0, 1), ("abcdef", "abcdef", 0, 1),
    ]:
        paper, by_order, values = per_order(hyp, ref, nw, beta)
        actual = run(source, hyp, ref, nw, beta)
        print(f"hyp={hyp!r} ref={ref!r} nw={nw} beta={beta}")
        print("P,R", [(str(p), str(r)) for p, r in values])
        print(f"F_of_means={100*float(paper):.6f} mean_of_F={100*float(by_order):.6f}",
              "CLI sentence/document/macro", actual)
        assert len(actual) == 3
        assert all(abs(v - 100 * float(by_order)) < 0.000051 for v in actual)

    sample = subprocess.check_output(
        [sys.executable, "-X", "utf8", str(source), "-H", "example.hyp.en",
         "-R", "example.ref.en", "-s"], cwd=source.parent, text=True)
    print("README English sample scores", re.findall(r"^c6\+w2-\S+\s+([0-9.]+)", sample, re.M))


if __name__ == "__main__":
    main()
