"""Post-stratify SugarCrepe ADD. No original captions or model responses are printed."""
import csv
import hashlib
import json
from pathlib import Path
from statistics import mean
import sys
from urllib.request import urlopen

BASE = "https://raw.githubusercontent.com/RAIVNLab/sugar-crepe/0047054b243992f0fad63d6f64f7544862daf846/"
EXPECTED = {
    "data/add_obj.json": "1b9d76b93139a937b8dc1ada92a4f05ecc821bb3c291d752428bafadd4bb0682",
    "data/add_att.json": "012d88d729693d193760e6f3393b06a1cf874380a9db0062e937201199fe044d",
    "gpt-4v-results/positive-first/gpt4v-add_obj.json": "647cf3bbcc0b77f2cda02e536b92bb6f466f8d1085d582ab2d93e1173470ed8a",
    "gpt-4v-results/negative-first/gpt4v-add_obj.json": "85911960dc373d45de27b776921be9678219f9065b318d8968b628ed134414e9",
    "gpt-4v-results/positive-first/gpt4v-add_att.json": "90561720c6afe02dadc75bf44cf106f9f6952f03a5853e1ccda58c7580d5ca4b",
    "gpt-4v-results/negative-first/gpt4v-add_att.json": "958be0d8a92e922dbdca9e18f0cf2213d0547943524bc827373aebca47dca73f",
}


def fetch(root, path):
    dest = root / path
    if dest.exists():
        raw = dest.read_bytes()
    else:
        with urlopen(BASE + path, timeout=90) as f:
            raw = f.read()
        if hashlib.sha256(raw).hexdigest() == EXPECTED[path]:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw)
    if hashlib.sha256(raw).hexdigest() != EXPECTED[path]:
        raise ValueError(path)
    return json.loads(raw)


def assemble(root):
    output = {}
    for part in ("add_obj", "add_att"):
        labels = fetch(root, f"data/{part}.json")
        logs = [fetch(root, f"gpt-4v-results/{prefix}-first/gpt4v-{part}.json")
                for prefix in ("positive", "negative")]
        if any(set(log) != set(labels) for log in logs):
            raise ValueError(part)
        for key, item in labels.items():
            correct = []
            for log in logs:
                answer = log[key]
                if any(item[f] != answer[f] for f in ("caption", "negative_caption", "filename")):
                    raise ValueError((part, key))
                ok = answer["answer"]["multiple_choice_answer"] == item["caption"]
                if ok != answer["correct"]:
                    raise ValueError("score mismatch")
                correct.append(int(ok))
            diff = len(item["caption"]) - len(item["negative_caption"])
            sign = (diff > 0) - (diff < 0)
            output[part, key] = {"stratum": sign, "short": int(sign < 0),
                                 "gpt_positive_first": correct[0], "gpt_negative_first": correct[1],
                                 "gpt_mean": mean(correct), "gpt_both": int(all(correct))}
    return output


def main(root, files):
    scores = assemble(root)
    names = ["short", "gpt_positive_first", "gpt_negative_first", "gpt_mean", "gpt_both"]
    for f in files:
        name = f.stem
        with f.open(newline="") as stream:
            rows = list(csv.DictReader(stream))
        decisions = {(r['task'], r['key']): int(r['correct']) for r in rows}
        if not (len(rows) == len(scores) and decisions.keys() == scores.keys()
                and set(decisions.values()) <= {0, 1} and name not in names):
            raise ValueError("incomplete, duplicate, or invalid scores")
        for k in scores:
            scores[k][name] = decisions[k]
        names.append(name)
    for part in ("add_obj", "add_att", "pooled"):
        keys = [k for k in scores if part == "pooled" or k[0] == part]
        strata = [[k for k in keys if scores[k]["stratum"] == s] for s in (-1, 0, 1)]
        sample_size = min(map(len, strata))
        def rank(k):
            return hashlib.sha256(("PIR060/" + "/".join(k)).encode()).digest()
        sample = [k for group in strata for k in sorted(group, key=rank)[:sample_size]]
        print(part, [len(g) for g in strata], "sample size", len(sample))
        for model in names:
            hits = [sum(scores[k][model] for k in g) for g in strata]
            before = 100 * sum(hits) / len(keys)
            after = 100 * mean(h / len(g) for h, g in zip(hits, strata))
            picked = sum(scores[k][model] for k in sample)
            print(model, hits, "orig, balanced, shift (pp), fixed sample hits:",
                  round(before, 5), round(after, 5), round(after - before, 5), picked)
            if part == "pooled":
                loo = [100 * mean(mean(scores[k][model] for k in g if k != drop)
                                  for g in strata) for drop in strata[1]]
                print("  omit one tie:", round(min(loo), 4), round(max(loo), 4))


if __name__ == "__main__":
    main(Path(sys.argv[1]), [Path(p) for p in sys.argv[2:]])
