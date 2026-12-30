# SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""Audit Game of 24, Table 7 of Yao et al. (NeurIPS 2023). Python 3.9+."""
import argparse
import hashlib
import json
from decimal import Decimal as D
from pathlib import Path
from urllib.request import urlopen

# Table 7, in thousands of tokens per case and USD per case.
TABLE = {
    "IO":  (D("1.8"), D("1.0"), D("0.13")),
    "CoT": (D("6.7"), D("2.2"), D("0.47")),
    "ToT": (D("5.5"), D("1.4"), D("0.74")),
}
# GPT-4 in models.py, lines 28-34 at the same commit as these logs.
GEN, PROMPT = D("0.06"), D("0.03")
REV = "4bc4c1b31774c8903d84c2edb62fcb2e0442bbc7"
BASE = f"https://raw.githubusercontent.com/princeton-nlp/tree-of-thought-llm/{REV}/logs/game24/"
FILES = {
    "IO": ("gpt-4_0.7_naive_standard_sample_100_start900_end1000.json",
           "1147c5c0bd61d59ce7320bb11dd2b897f56cf19e1dade865bf4649f63173169d"),
    "CoT": ("gpt-4_0.7_naive_cot_sample_100_start900_end1000.json",
            "fd2850ed9f9265129d9dca1d9de306e2026bdf0e367668eb99146e64922d6824"),
    "ToT": ("gpt-4_0.7_propose1_value3_greedy5_start900_end1000.json",
            "e08f019024c99e83e540f8feec99acf619f30b0cf047278a03f62ff45888571b"),
}


def table_audit():
    # Conservative closed bounds, allowing ties in either direction.
    dt, dc = D("0.05"), D("0.005")
    for method, (g, p, cost) in TABLE.items():
        estimate = g * GEN + p * PROMPT
        spread = dt * (GEN + PROMPT)
        print(f"{method}: USD {estimate} [{estimate-spread}, {estimate+spread}]"
              f" vs printed {cost} [{cost-dc}, {cost+dc}]")
    g, p, cost = TABLE["ToT"]
    lo = (cost - dc - (g + dt) * GEN) / PROMPT
    hi = (cost + dc - (g - dt) * GEN) / PROMPT
    print(f"ToT implied prompt (k, nearest rounding): {lo:.6f} to {hi:.6f}")
    print(f"ToT cost ceiling if token counts truncated: {(g+2*dt)*GEN+(p+2*dt)*PROMPT}")


def audit_log(method, folder):
    name, expected = FILES[method]
    if folder is None:
        with urlopen(BASE + name, timeout=45) as response:
            raw = response.read()
    else:
        raw = (folder / name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(f"File checksum mismatch: {name}")
    rows = json.loads(raw, parse_float=D)
    if [r["idx"] for r in rows] != list(range(900, 1000)):
        raise ValueError(f"Unexpected index sequence: {name}")

    # Each row stores cumulative usage. Start a new block if both counts fall.
    prev_g = prev_p = total_g = total_p = solved = 0
    resets, inputs = [], []
    for row in rows:
        usage = row["usage_so_far"]
        g, p = usage["completion_tokens"], usage["prompt_tokens"]
        if abs((g * GEN + p * PROMPT) / 1000 - usage["cost"]) > D("1e-9"):
            raise ValueError(f"Price mismatch in {method} at {row['idx']}")
        if (g < prev_g) != (p < prev_p):
            raise ValueError(f"Ambiguous counter reset in {name}")
        if g < prev_g:
            resets.append(row["idx"])
            prev_g = prev_p = 0
        total_g += g - prev_g
        total_p += p - prev_p
        inputs.append(p - prev_p)
        prev_g, prev_p = g, p
        flags = row["accs"] if "accs" in row else [x["r"] for x in row["infos"]]
        solved += any(flags)

    n = len(rows)
    output_cost = total_g * GEN / (1000 * n)
    input_cost = total_p * PROMPT / (1000 * n)
    print(f"{method}: {n} cases, resets={resets}, any success={solved},"
          f" tokens={total_g}/{total_p}, min prompt={min(inputs)},"
          f" mean k={D(total_g)/(1000*n)}/{D(total_p)/(1000*n)},"
          f" mean USD={output_cost+input_cost}")
    return output_cost, input_cost


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--logs", type=Path, help="local directory with all three JSON files")
    source.add_argument("--fetch", action="store_true", help="read pinned public logs over HTTPS")
    args = parser.parse_args()
    table_audit()
    if args.logs is not None or args.fetch:
        print("Public logs only. ToT is a later rerun, see the authors' README.")
        fees = {m: audit_log(m, args.logs) for m in FILES}
        dg, dp = (t - c for t, c in zip(fees["ToT"], fees["CoT"]))
        print(f"ToT minus CoT, USD/case: generation {dg}, prompt {dp}, net {dg+dp}")
