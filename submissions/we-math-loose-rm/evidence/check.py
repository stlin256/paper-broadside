"""Python 3.12. python check.py PATH_TO_WE_MATH [--official]. No network.
Default reads data only. --official imports two pinned scripts, review them first.
"""
import argparse, contextlib, csv, hashlib, importlib.util, io, itertools
import json, platform, re, tempfile
from collections import Counter
from fractions import Fraction
from pathlib import Path

REV = "190acc44f843350d3b6508ae1ec40679a2da20fb"
DATA, NODES = "data/testmini.json", "data/knowledge_structure_nodes.json"
FOUR, ACC = "evaluation/four_dimensional_metrics.py", "evaluation/accuracy.py"
DIGEST = {
    DATA: "6e849930f3947ff1aaad0462519d6f97c65fec3453d8e05b7bb530c7af42e3e1",
    NODES: "eb7026fd92c1203f8402d610bf08df2ac7d85cc2e8b6d68b52999dd71d7cdf54",
    FOUR: "3a20e9b4ae3bf04fcf9ff8f09be34aa82f1f64d9fc51fcd5fe94798b9b05a923",
    ACC: "173b1cb58ce8e9f3f52fa954753ef63e63759cb5ae7b46c79c8ccb46cb7362eb",
}
AB = re.compile(r"^(\s*A\.\s*)(.+?)(\s*[;；]\s*B\.\s*)(.+?)(\s*[;；]\s*C\..*)$", re.S)


def grouped(data):
    groups = {}
    for row in data:
        n, part = row["key"].split("_")
        assert row["ID"].startswith(n + "_")
        pos = int(n[0]) if part == "multi" else int(part) - 1
        g = groups.setdefault(row["ID"], [None] * (int(n[0]) + 1))
        assert g[pos] is None
        g[pos] = row
    assert all(all(g) for g in groups.values())
    return groups


def flip_last(data):
    # Move option bodies and labels together in the last sub-question only.
    new = [dict(r) for r in data]
    for g in grouped(new).values():
        r = g[-2]
        p, first, mid, second, tail = AB.fullmatch(r["option"]).groups()
        r["option"] = p + second + mid + first + tail
        r["answer"] = r["answer"].translate(str.maketrans("AB", "BA"))
    return new


def category(bits, loose):
    if not bits[-1]:
        return "IG" if all(bits[:-1]) else "IK"
    return "CM" if (any if loose else all)(bits[:-1]) else "RM"


def score(data, choose):
    bits = [[choose(r) == r["answer"] for r in g] for g in grouped(data).values()]
    n = len(bits)
    t = sum(b[-1] for b in bits)
    out = dict(whole=t, sub=sum(sum(b[:-1]) for b in bits),
               last=sum(b[-2] for b in bits), whole_and_last=sum(b[-1] and b[-2] for b in bits),
               only_last=sum(b[-1] and b[-2] and not any(b[:-2]) for b in bits))
    for length in [2, 3]:
        out[f"S{length}"] = sum(b[-1] for b in bits if len(b) == length + 1)
    for mode in ["Strict", "Loose"]:
        c = Counter(category(b, mode == "Loose") for b in bits)
        assert c["CM"] + c["RM"] == t and c["IK"] + c["IG"] == n - t
        out[mode] = {x: c[x] for x in ("IK", "IG", "CM", "RM")}
        out[mode]["rm_rate"] = f'{c["RM"]/t:.2%}' if t else None
        out[mode]["avg"] = f'{(c["CM"] + 0.5*c["IG"])/n:.2%}'
    return out


def pairing_control(groups):
    # Cycle the binary "last answer = A" flags within step counts, including zero shift.
    # Every marginal and the denominator remain unchanged. This is a diagnostic only.
    parts = []
    for n in [2, 3]:
        rows = [[r["answer"] == "A" for r in g] for g in groups.values() if len(g) == n + 1]
        risk = [i for i, b in enumerate(rows) if b[-1] and not any(b[:-2])]
        flags = [b[-2] for b in rows]
        size = len(rows)
        counts = [sum(not flags[(i + shift) % size] for i in risk) for shift in range(size)]
        mean = Fraction(len(risk)*(size-sum(flags)), size)
        assert mean == Fraction(sum(counts), size)
        parts.append(dict(n=size, last_A=sum(flags), at_risk=len(risk), observed=counts[0],
                          mean_RM_count=str(mean)))
    total = sum(Fraction(p["mean_RM_count"]) for p in parts)
    denom = sum(g[-1]["answer"] == "A" for g in groups.values())
    return dict(by_steps=parts, pairs_of_shifts=parts[0]["n"]*parts[1]["n"],
                expected_count=str(total), expected_rate=f"{float(total/denom):.2%}")


def load(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_official(root, scenarios, results):
    import numpy
    import pandas
    four, acc = load(root / FOUR), load(root / ACC)
    stats = dict(python=platform.python_version(), pandas=pandas.__version__, numpy=numpy.__version__)
    with tempfile.TemporaryDirectory() as d:
        source, dest = Path(d, "responses.json"), Path(d, "scores.csv")

        def prepare(data, choose):
            rows = [dict(r, response=f"<Answer>: <<{choose(r)}>>") for r in data]
            source.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")

        def run_csv(module, name):
            args = [name, str(source)]
            if module is acc:
                args.append(str(root / NODES))
            dest.unlink(missing_ok=True)
            with contextlib.redirect_stdout(io.StringIO()):
                module.evaluate_models(*args, main_results_csv_path=str(dest))
            with dest.open(encoding="utf-8-sig", newline="") as f:
                row, = list(csv.DictReader(f))
            assert row["Model"] == name
            return row

        stats["scored"] = {}
        for name, (data, choose) in scenarios.items():
            prepare(data, choose)
            ref = results[name]
            if not ref["whole"]:
                try:
                    run_csv(four, name)
                except ZeroDivisionError:
                    stats["scored"][name] = "RM undefined, ZeroDivisionError"
                    continue
                raise ValueError("expected an undefined RM")
            row, raw = run_csv(four, name), run_csv(acc, name)
            short = {f"S{i}": raw[f"{word}-step(S{i})"] for i, word in enumerate(["One", "Two", "Three"], 1)}
            for i, key, n in [(1, "sub", 1215), (2, "S2", 360), (3, "S3", 165)]:
                assert short[f"S{i}"] == f"{ref[key]/n:.2%}"
            for mode in ["Strict", "Loose"]:
                assert row[f"Score ({mode})"] == ref[mode]["avg"]
                for code, label in zip(["IK","IG","CM","RM"], ["InsufficientKnowledge",
                        "InadequateGeneralization","CompleteMastery","RoteMemorization"]):
                    count = ref[mode][code]
                    rate = ref[mode]["rm_rate"] if code == "RM" else f"{count/525:.2%}"
                    assert row[f"{label} ({mode})"] == f"{rate} ({count})"
            stats["scored"][name] = {**short, **row}

        # Test classifications before the downstream hard-coded denominator 525.
        test, truth = [], {}
        for length in (2, 3):
            for j, bits in enumerate(itertools.product((False, True), repeat=length+1)):
                gid = f"{length}steps_{j}"
                truth[gid] = bits
                for pos, bit in enumerate(bits):
                    key = str(pos+1) if pos < length else "multi"
                    test.append({"ID": gid, "key": f"{length}steps_{key}", "knowledge concept": "test",
                                 "answer": "A" if bit else "B"})
        prepare(test, lambda r: "A")
        df = four.load_and_process_data(source)
        parts = [four.process_steps_data(df[df.key.str.startswith(f"{n}steps")], n) for n in (2,3)]
        tables = four.calculate_metrics(*parts)
        for mode in ["strict", "loose"]:
            got = {}
            for key, tab in tables.items():
                if key.endswith(("strict", "loose")) and not key.endswith(mode):
                    continue
                label = {"1":"RM","2":"IG","3":"IK","4":"CM"}[key.split("_")[3]]
                for gid in tab.ID_1:
                    assert gid not in got
                    got[gid] = label
            assert got == {gid: category(b, mode == "loose") for gid, b in truth.items()}
        stats["pattern_checks"] = {"two_step":8, "three_step":16, "modes":2, "disagreements":0}
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    parser.add_argument("--official", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        raise ValueError("Run without -O")
    for path in DIGEST if args.official else [DATA]:
        if hashlib.sha256((args.repo/path).read_bytes()).hexdigest() != DIGEST[path]:
            raise ValueError(f"Check revision and LF line endings of {path}")
    data = json.loads((args.repo/DATA).read_bytes())
    g = grouped(data)
    assert len(data) == 1740 and Counter(map(len, g.values())) == {3:360,4:165}
    swapped = flip_last(data)
    assert flip_last(swapped) == data
    assert [r["answer"] for r in g["2steps_1"]] == ["C","A","A"]
    assert [r["answer"] for r in g["3steps_165"]] == ["A","B","B","B"]

    def fixed(letter):
        return lambda row: letter

    runs = {L:(data, fixed(L)) for L in "ABCD"}
    runs["swap_A"] = (swapped, fixed("A"))
    runs["swap_B"] = (swapped, fixed("B"))
    runs["all_right"] = (data, lambda r: r["answer"])
    runs["all_wrong"] = (data, lambda r: "B" if r["answer"] == "A" else "A")
    scores = {name:score(rows, choose) for name, (rows, choose) in runs.items()}
    out = dict(revision=REV, sha256=DIGEST, rows=len(data), groups=len(g),
               same_final_letter={str(n):sum(q[-1]["answer"] == q[-2]["answer"]
                    for q in g.values() if len(q) == n+1) for n in (2,3)},
               counts=scores, pairing_control_A=pairing_control(g))
    if args.official:
        out["official"] = run_official(args.repo, runs, scores)
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
