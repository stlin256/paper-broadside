"""Offline check of affected.csv against results.json. Standard library only: python3 -I check.py"""
import collections, csv, json, pathlib
here = pathlib.Path(__file__).parent
rows = list(csv.DictReader(open(here / "affected.csv"))); res = json.load(open(here / "results.json"))
LOST = set(range(1025, 1055)) | {1205}          # 1025..1054 = 31..2 tabs, 1205 = U+001C
pos = collections.Counter()
for r in rows:
    a, b = [list(map(int, r[k].split())) for k in ("tokens_before", "tokens_after")]
    assert a != b and int(r["numbers_before"]) == 70 and int(r["numbers_after"]) != 70
    k = "first" if a[0] in LOST else "last" if a[-1] in LOST else "interior"
    if k == "first":                            # strip() removes every leading whitespace token
        i = next(i for i, t in enumerate(a) if t not in LOST)
        assert a[i:] == b
    else:                                       # adjacent tab runs: same tab count, different split
        tabs = lambda x: sum(1056 - t for t in x if 1025 <= t <= 1054)
        assert tabs(a) == tabs(b) and any(x in LOST and y in LOST for x, y in zip(a, a[1:]))
    assert k == r["position"]; pos[k] += 1
assert len(rows) == res["affected"] == res["affected_all_replaced_by_zeros"] and dict(pos) == res["position"]
assert len({r["episode"] for r in rows}) == res["affected_episodes"]
ex = next(r for r in rows if (r["episode"], r["start"]) == ("3", "171"))
print("example:", ex["numbers_before"], "->", ex["numbers_after"], "numbers;", ex["tokens_before"], "->", ex["tokens_after"])
print(f"{len(rows)}/{res['chunks']} chunks = {100*len(rows)/res['chunks']:.2f}%; {res['affected_episodes']}/{res['episodes']} episodes; {dict(pos)}")
print("OK")
