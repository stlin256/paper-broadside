"""Offline reproduction of TAT-QA sign handling. No model calls or network access.
Usage: python3 reproduce.py TAT-QA_DIR OverseeingManyLLMs_DIR OUT_DIR
"""
from pathlib import Path
from collections import Counter
from unittest.mock import patch
from decimal import Decimal
import csv
import hashlib
import json
import re
import sys
import argparse

BASE = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("tatqa", type=Path)
parser.add_argument("overseeing", type=Path)
parser.add_argument("output", type=Path)
args = parser.parse_args()
roots = {"TAT-QA": args.tatqa.resolve(), "OverseeingManyLLMs": args.overseeing.resolve()}
SRC = roots["TAT-QA"]
OUT = args.output
OUT.mkdir(parents=True, exist_ok=False)
if not __debug__:
    raise SystemExit("Checks are required. Run Python without -O.")
def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

manifest = read(BASE / "sources.json")
files = {}
for item in manifest:
    file = roots[item["repo"]] / item["path"]
    files[file.name] = file
    b = file.read_bytes()
    digest = hashlib.sha1(f"blob {len(b)}\0".encode() + b).hexdigest()
    assert digest == item["git_blob"], item["path"]
print(f"{len(manifest)} pinned source files verified.")

sys.dont_write_bytecode = True
sys.path.insert(0, str(SRC))
import tatqa_utils as u
from tatqa_metric import TaTQAEmAndF1

KEY = "8672c940043ce90c4ab20460bcd7d856"
CONTEXT = "ea8b291b240fab467592f64e1d073957"
FORFEIT = "44a4d552-75bf-435f-b476-dda50cdbed7a"
GROUP = re.compile(r"\([0-9]{1,3}(?:,[0-9]{3})+(?:\.[0-9]+)?\)")
WHOLE = re.compile(r"[$£€¥]?\s*" + GROUP.pattern)
ORIGINAL = u.negative_num_handle

def signed(s):
    # Only for the sign check, on both sides, strip valid thousands separators
    # inside parentheses. This sensitivity analysis does not adjudicate intent.
    return ORIGINAL(GROUP.sub(lambda z: z[0].replace(",", ""), s))

def score(q, ans, scale):
    metric = TaTQAEmAndF1()
    metric(ground_truth=q, prediction=ans, pred_scale=scale)
    return tuple(float(v) for v in metric.get_overall_metric()[:2])

def compare(q, ans, scale):
    before = score(q, ans, scale)
    with patch.object(u, "negative_num_handle", signed):
        after = score(q, ans, scale)
    assert u.negative_num_handle is ORIGINAL
    return before + after

def save(name, rows):
    with (OUT / name).open("w", encoding="utf-8-sig", newline="") as f:
        out = csv.DictWriter(f, fieldnames=list(rows[0]))
        out.writeheader()
        out.writerows(rows)

def add_scores(d, s):
    return {**d, **dict(zip(("em_original","f1_original","em_alternative","f1_alternative"),s))}

def inputs(split):
    ds = read(SRC / f"dataset_raw/tatqa_dataset_{split}.json")
    qs = {}
    for i, block in enumerate(ds, 1):
        for q in block["questions"]:
            assert q["uid"] not in qs
            qs[q["uid"]] = (i, block["table"]["uid"], q)
    return ds, qs

dev, D = inputs("dev")
test, T = inputs("test_gold")
assert len(D) == 1668 and len(T) == 1663
assert T[KEY][0:2] == (17, CONTEXT)
target = T[KEY][2]
assert target["answer"] == ["$(20,597)"] and target["scale"] == "thousand"

def num(s):
    s = s.replace("$", "").replace(",", "")
    return -Decimal(s[1:-1]) if s.startswith("(") and s.endswith(")") else Decimal(s)

table = test[16]["table"]["table"]
assert table[1][1] == "2019" and table[2][0] == "Domestic"
assert table[3][0] == "Foreign" and table[4][0] == "Total"
assert num(table[4][1])-num(table[3][1]) == num(table[2][1]) == -20597
assert num(table[4][2])-num(table[3][2]) == num(table[2][2]) == 22325
assert num(table[4][3])-num(table[3][3]) == num(table[2][3]) == 29088
assert all(u.normalize_answer(x) == y for x,y in
           [("(134.12)", "-134.12"), ("-134.12","-134.12"), ("134.12","134.12")])

# Positive and negative controls: wrong magnitude, wrong scale, and a plain
# positive item from the same table. All constructed outputs are labelled.
cases = []
for answer, scale, expected in [
    ("$(20,597)", "thousand", (1,1)),
    ("-20,597",   "thousand", (0,1)),
    ("$(20597)",  "thousand", (0,1)),
    ("20,597",    "thousand", (1,0)),
    ("$20,597",   "thousand", (1,0)),
    ("-20597",    "thousand", (0,1)),
    ("$(20,598)", "thousand", (0,0)),
    ("$(20,597)", "million",  (0,0))]:
    vals = compare(target, [answer], scale)
    assert vals == (expected[0],)*2+(expected[1],)*2
    cases.append(add_scores(dict(uid=KEY, answer=answer, scale=scale),vals))
positive = test[16]["questions"][1]
assert positive["answer"] == ["150,051"]
for answer, expected in [("150,051", 1), ("-150,051",0)]:
    vals = compare(positive, [answer], positive["scale"])
    assert vals == (expected,)*4
    cases.append(add_scores(dict(uid=positive["uid"],answer=answer,scale=positive["scale"]),vals))
save("controls.csv", cases)

# Scan directly observed gold spans. Do not generate bracketed answers
# from unrelated arithmetic labels or count them as actual model predictions.
formats=[]
for split, index in [("dev",D), ("test",T)]:
    for key,(i,_,q) in index.items():
        gold = q["answer"]
        if not isinstance(gold,list) or not any(WHOLE.fullmatch(x) for x in gold):
            continue
        for variant, fn in [
            ("original", lambda s:s),
            ("explicit_minus", lambda s:s.replace("(","-").replace(")","")),
            ("no_comma", lambda s:s.replace(",","")),
            ("no_brackets",lambda s:s.replace("(","").replace(")",""))]:
            ans = [fn(x) if WHOLE.fullmatch(x) else x for x in gold]
            vals = compare(q, ans, q["scale"])
            formats.append(add_scores(dict(split=split,table_1based=i,uid=key,
                variant=variant,answer=json.dumps(ans,ensure_ascii=False),scale=q["scale"]),vals))
save("format_probes.csv", formats)
print("Questions with a matching reference span:",Counter(r["split"] for r in formats if r["variant"]=="original"))
print("Probe EM transitions:",Counter((r["variant"],r["em_original"],r["em_alternative"]) for r in formats))

# Three sign-sensitive test questions with within-table accounting cross-checks.
two = test[169]["table"]["table"]
assert two[2][1] == "$(52,982)" and two[4][1] == "47,836"
assert (num(two[2][1])/num(two[4][1])).quantize(Decimal("0.01")) == num(two[9][1]) == Decimal("-1.11")
three=test[256]["table"]["table"]
assert num(three[5][2])-num(three[2][2])-num(three[3][2]) == num(three[4][2]) == -1512
for i in [17,170,257]:
    zz=[z for z in formats if z["split"]=="test" and z["table_1based"]==i]
    assert [(z["em_original"],z["em_alternative"]) for z in zz] == [(1,1),(0,1),(0,1),(1,0)]

# Verify each initial output against stored EM and F1, not joint accuracy.
archive = list(csv.DictReader((files['initial_answers.csv']).read_text().splitlines()))
seen=set()
rows=[]
for line,r in enumerate(archive,2):
    key, rep, context = r["question"], int(r["rep"]), r["context"]
    assert (key,rep) not in seen and T[key][1] == context
    seen.add((key,rep))
    run=read(files[f'{context}_r{rep}.json'])
    assert run["context_id"]==context and run["rep"]==rep
    ans=run["answers"][key]
    if key == KEY:
        raw = read(files[f'evaluation_c15_r{rep}_q00_initial.json'])
        assert raw["request"]["model"] == "Qwen/Qwen2.5-7B-Instruct"
        assert target["question"] in raw["request"]["messages"][-1]["content"]
        assert any(c["call_id"]==raw["call_id"] and c["request_sha256"]==raw["request_sha256"] for c in run["calls"])
        original = json.loads(raw["attempts"][0]["response"]["choices"][0]["message"]["content"])
        assert original["answer"] == ans["answer"] and original["scale"] == ans["scale"] == "thousand"
        assert ans["answer"] == [["-20,597"], ["$(20,597)"]][rep]
    vals=compare(T[key][2], ans["answer"], ans["scale"])
    assert vals[:2] == (float(r["em"]),float(r["f1"])), (line,key,vals)
    rows.append(add_scores(dict(source="qwen_initial",uid=key,rep=rep,csv_line=line),vals))
assert len(seen)==288 and len(set(k for k,_ in seen))==144 and len(set(r['context'] for r in archive))==24
assert all((k,1-r) in seen for k,r in seen)
pred = read(SRC/"sample_prediction.json")
assert set(pred)==set(D) and not set(pred).intersection(T)
for key,(ans,scale) in pred.items():
    rows.append(add_scores(dict(source="dev_example",uid=key,rep="",csv_line=""),compare(D[key][2],ans,scale)))
save("rescored.csv",rows)
changed=[r for r in rows if r["em_original"]!=r["em_alternative"] or r["f1_original"]!=r["f1_alternative"]]
assert [(r["uid"],r["rep"]) for r in changed] == [(KEY,0),(FORFEIT,"")]
assert 1187586 + 473550 - 365223 - 12632 == 1283281
assert pred[FORFEIT][0] == ["(12,632)"] and D[FORFEIT][2]["answer"] == ["12,632"]
save("changed.csv",changed)
summary=[]
for source in ("qwen_initial","dev_example"):
    subset=[r for r in rows if r["source"]==source]
    for metric in ("em","f1"):
        sums=[sum(Decimal(str(r[metric+"_"+mode])) for r in subset) for mode in ("original","alternative")]
        n=len(subset)
        summary.append(dict(source=source,metric=metric,n=n,sum_original=sums[0],sum_alternative=sums[1],
                  original_pct=round(100*sums[0]/n,6),alternative_pct=round(100*sums[1]/n,6),
                  delta_pp=round(100*(sums[1]-sums[0])/n,6)))
        print(summary[-1])
save("summary.csv",summary)
print("Score changes",changed)
