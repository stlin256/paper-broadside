"""Split list-mismatch false positives into (A) trajectory contains every reference value but the
extracted answer is incomplete (e.g. the model boxed each value separately and extract_answer keeps
only the last \\boxed{}), and (B) the trajectory itself misses values / adds extraneous ones.

Usage: python -I tora_list_split.py <outputs.jsonl> <listaudit2.json> <tag>
"""
import json
import re
import sys

jsonl, listjson, tag = sys.argv[1:4]
L = json.load(open(listjson, encoding="utf-8"))
rows = {}
for line in open(jsonl, encoding="utf-8"):
    if line.strip():
        o = json.loads(line)
        rows[int(o["idx"])] = o


def norm(s):
    s = s.replace("\\", "").replace("{", "").replace("}", "").replace(" ", "").replace("\\left", "").replace("\\right", "")
    return s.lower()


out = []
for x in L["set_mismatch"]:
    o = rows[x["idx"]]
    traj = " ".join(str(c) for c in o.get("code", []))
    ntraj = norm(traj)
    missing, extra = x.get("missing", []), x.get("extra", [])
    missing_in_traj = all(norm(m) in ntraj for m in missing) if missing else None
    if missing and not extra:
        cls = "A_traj_has_all_values" if missing_in_traj else "B_missing_in_traj"
    elif extra and not missing:
        cls = "B_extra_values"
    else:
        cls = "B_missing_and_extra"
    multi_boxed = traj.count("\\boxed") > 1
    out.append({"idx": x["idx"], "line": x["idx"] + 1, "class": cls, "missing": missing, "extra": extra,
                "missing_in_traj": missing_in_traj, "multi_boxed": multi_boxed, "pred": x["pred"], "gt": x["gt"]})
    print(f"[{tag}] idx {x['idx']:5d} line {x['idx'] + 1:5d} {cls:24s} multi_boxed={multi_boxed!s:5s} pred={x['pred']!r} gt={x['gt']!r} missing={missing} extra={extra}")
cnt = {}
for r in out:
    cnt[r["class"]] = cnt.get(r["class"], 0) + 1
print(f"[{tag}] summary: {cnt}")
json.dump(out, open(listjson.replace(".json", "_split.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
