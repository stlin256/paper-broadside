"""Refined classification of v0-correct records whose prediction/reference contains a comma.

Categories:
  thousands_separator : same number once commas are removed (fine)
  interval_bracket    : same interval union once ALL bracket types are normalised -> open/closed
                        endpoints differ (false positive)
  equivalent_form     : element sets differ as strings but every element pairs via original math_equal
  set_equal / dup_only: same element set (dup_only = repeated elements)
  set_mismatch        : missing or extra values (false positive)

Usage: python -I tora_list_audit2.py <code_src_dir> <records.jsonl> <tag> <out_dir>
"""
import json
import os
import re
import sys

CODE_DIR, path, tag, out_dir = sys.argv[1:5]
sys.path.insert(0, CODE_DIR)
from eval.grader import math_equal  # noqa: E402

os.makedirs(out_dir, exist_ok=True)
NUM_RE = re.compile(r"^-?[\d,]+(\.\d+)?$")
INTERVAL_RE = re.compile(r"^[\(\[]\s*-?[^,\(\)\[\]]+\s*,\s*-?[^,\(\)\[\]]+\s*[\)\]]$")


def elements(s):
    s = s.strip().strip("$").replace("\\,", ",").replace(";", ",")
    return [re.sub(r"\s+", "", e) for e in s.split(",") if re.sub(r"\s+", "", e)]


def is_number_with_commas(s):
    return bool(NUM_RE.match(s)) and "," in s


def normalise_brackets(s):
    return re.sub(r"[\(\)\[\]]", "|", re.sub(r"\s+", "", s))


def split_union(s):
    return [part for part in re.split(r"\\cup", s) if part.strip()]


rows = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
cats = {k: [] for k in ["thousands_separator", "interval_bracket", "equivalent_form", "dup_only", "set_equal", "set_mismatch", "unclassified"]}
for x in rows:
    if not x["v0_original"]:
        continue
    p, g = x["pred"], x["gt"]
    if "," not in p and "," not in g:
        continue
    if is_number_with_commas(p) or is_number_with_commas(g):
        try:
            if float(p.replace(",", "")) == float(g.replace(",", "")):
                cats["thousands_separator"].append(x)
                continue
        except ValueError:
            pass
    # interval union whose parts all look like (a,b) / [a,b]
    pparts, gparts = split_union(p), split_union(g)
    if pparts and gparts and all(INTERVAL_RE.match(q) for q in pparts + gparts):
        if normalise_brackets(p) == normalise_brackets(g):
            cats["interval_bracket"].append(x)
            continue
    ep, eg = elements(p), elements(g)
    sp, sg = set(ep), set(eg)
    if sp == sg:
        cats["dup_only" if len(ep) != len(eg) else "set_equal"].append(x)
        continue
    # element-wise pairing with the original math_equal (elements contain no comma)
    if len(ep) == len(eg):
        pairs = [(a, b) for a in ep for b in eg if a != b]
        if all(math_equal(a, b) for a, b in pairs) and pairs:
            cats["equivalent_form"].append(x)
            continue
    cats["set_mismatch"].append({**x, "missing": sorted(sg - sp), "extra": sorted(sp - sg)})

summary = {k: len(v) for k, v in cats.items()}
with open(os.path.join(out_dir, f"listaudit2_{tag}.json"), "w", encoding="utf-8") as f:
    json.dump({"tag": tag, "n_v0_correct": sum(1 for x in rows if x["v0_original"]), "summary": summary,
               "interval_bracket": cats["interval_bracket"], "set_mismatch": cats["set_mismatch"],
               "dup_only": cats["dup_only"], "equivalent_form": cats["equivalent_form"], "unclassified": cats["unclassified"]},
              f, ensure_ascii=False, indent=1)
print(f"[{tag}] v0-correct={sum(1 for x in rows if x['v0_original'])} {summary}")
for k in ["interval_bracket", "set_mismatch", "dup_only", "equivalent_form", "unclassified"]:
    for x in cats[k]:
        q = (x.get("question") or "").replace("\n", " ")
        print(f"  {k:16s} [{x['idx']}] rule={x['rule']:14s} pred={x['pred']!r} gt={x['gt']!r} | {q[:80]}")
