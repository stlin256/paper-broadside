#!/usr/bin/env python3
"""PIR-2026-000065 real archived predictions: a numerical-gate sensitivity audit.
Original code/documentation MITNC-1.0; generated statistics CC BY 4.0.
Third-party predictions, annotations and scorer sources are linked, not redistributed.
"""

import argparse, ast, collections, hashlib, importlib.metadata, io, json, pathlib, sys, types, urllib.request, zipfile

MANIFEST = {
    "drop2019.py": {
        "url": "https://raw.githubusercontent.com/allenai/allennlp/052353ed62e3a54fd7b39a660e65fc5dd2f91c7d/allennlp/tools/drop_eval.py",
        "sha256": "fc90fcb0555ecdf94ba81432f612b70b2a4de54c498fdef8daccc73f74004ede",
    },
    "drop2023.py": {
        "url": "https://raw.githubusercontent.com/allenai/allennlp-models/b1f372248c17ad12684d344955fbcd98e957e77e/allennlp_models/rc/tools/drop.py",
        "sha256": "589abfbb8a85760cdb3d30381068acb4545c82076311c2da5a112e283193e0a2",
    },
    "tests": {
        "url": "https://raw.githubusercontent.com/allenai/allennlp-models/b1f372248c17ad12684d344955fbcd98e957e77e/tests/rc/evaluations/drop_test.py",
        "sha256": "8442508c8a46386414e0f4ca32ccbcc892df0901e32a235feb3954c728ef3479",
    },
    "predictions": {
        "url": "https://raw.githubusercontent.com/eladsegal/tag-based-multi-span-extraction/428dc35788a1c4cd9f6471c52b50927ed665964c/predictions/drop_predictions.jsonl",
        "sha256": "2ff268f59f0cbcbc2beca688a43f34caa51c5b4fc49d56eb5fee4308a44b5439",
    },
    "dataset_zip": {
        "url": "https://s3-us-west-2.amazonaws.com/allennlp/datasets/drop/drop_dataset.zip",
        "sha256": "39d2278a29fd729de301b111a45f434c24834f40df8f4ff116d864589e3249d6",
    },
}
DEV_SHA256 = "f25f09a9e939e946dbb37799b3b3e2c2a9f7416e524017cc4a79780f2ba6edca"


def checked(raw, digest, label):
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("SHA256 mismatch: " + label)
    return raw


def fetch(name):
    item = MANIFEST[name]
    return checked(urllib.request.urlopen(item["url"], timeout=120).read(), item["sha256"], name)


ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument(
    "--local", type=pathlib.Path, help="research directory containing the original downloaded files"
)
args = ap.parse_args()
if args.local:
    pred_raw = checked(
        (args.local / "tase_predictions.jsonl").read_bytes(),
        MANIFEST["predictions"]["sha256"],
        "predictions",
    )
    dev_raw = checked((args.local / "official_dev.json").read_bytes(), DEV_SHA256, "official dev")
    ss = json.loads((args.local / "official_scorers.json").read_text())
    sources = {
        n: {"source": checked(ss[n]["source"].encode(), MANIFEST[n]["sha256"], n).decode()}
        for n in ["drop2019.py", "drop2023.py"]
    }
    test_raw = checked(
        json.loads((args.local / "official-tests-source.json").read_text())["source"].encode(),
        MANIFEST["tests"]["sha256"],
        "tests",
    )
else:
    pred_raw = fetch("predictions")
    archive = zipfile.ZipFile(io.BytesIO(fetch("dataset_zip")))
    dev_raw = checked(
        archive.read("drop_dataset/drop_dataset_dev.json"), DEV_SHA256, "official dev"
    )
    sources = {n: {"source": fetch(n).decode()} for n in ["drop2019.py", "drop2023.py"]}
    test_raw = fetch("tests")


def load(name):
    tree = ast.parse(sources[name]["source"])
    # Reviewed fixed scorer definitions only; never run its CLI or file readers.
    nodes = [
        n
        for n in tree.body
        if isinstance(n, (ast.Import, ast.ImportFrom, ast.Assign))
        or isinstance(n, ast.FunctionDef)
        and not n.name.startswith("evaluate_")
    ]
    m = types.ModuleType(name.replace(".", "_"))
    exec(compile(ast.Module(body=nodes, type_ignores=[]), name, "exec"), m.__dict__)
    return m


old = load("drop2023.py")
new = load("drop2023.py")
legacy = load("drop2019.py")
narrow = load("drop2023.py")


def nums(bag):
    return {s for s in bag if old._is_number(s)}


def equal_gate(gold, pred):
    ng = nums(gold)
    return not ng or ng == nums(pred)


new._match_numbers_if_present = equal_gate


def narrow_gate(gold, pred):
    ng = nums(gold)
    if len(ng) >= 2:
        return ng == nums(pred)
    return old._match_numbers_if_present(gold, pred)


narrow._match_numbers_if_present = narrow_gate

raw = json.loads(dev_raw)
qs = [(pid, q) for pid, p in raw.items() for q in p["qa_pairs"]]
predrows = [json.loads(s) for s in pred_raw.decode().splitlines()]
preds = collections.defaultdict(list)
for row in predrows:
    preds[(row["passage_id"], row["query_id"])].append(row)
assert len(qs) == len(predrows) == 9536
assert collections.Counter((pid, q["query_id"]) for pid, q in qs) == collections.Counter(
    (r["passage_id"], r["query_id"]) for r in predrows
)
assert len(preds) == 9535
for key, rr in preds.items():
    if len(rr) > 1:
        assert all(
            (r["answer"]["value"], r["em"], r["f1"])
            == (rr[0]["answer"]["value"], rr[0]["em"], rr[0]["f1"])
            for r in rr
        )
seen = collections.Counter()
result = []
cached_diff = []
gold_not_official = []
for pid, q in qs:
    qid = q["query_id"]
    key = (pid, qid)
    r = preds[key][seen[key]]
    seen[key] += 1
    pred = r["answer"]["value"]
    golds = [q["answer"]] + q.get("validated_answers", [])
    if r["maximizing_ground_truth"] not in golds:
        gold_not_official.append(qid)
    allrefs = []
    for answer in golds:
        gold, typ = old.answer_json_to_strings(answer)
        if not gold[0].strip():
            continue
        a = old.get_metrics(pred, gold)
        b = new.get_metrics(pred, gold)
        c = legacy.get_metrics(pred, gold)
        d = narrow.get_metrics(pred, gold)
        assert a == c, (qid, a, c)
        assert a[0] == b[0] == d[0] and a[1] >= d[1] >= b[1]
        pn, pb = old._answer_to_bags(pred)
        gn, gb = old._answer_to_bags(gold)
        allrefs.append(
            {
                "old_em": a[0],
                "old_f1": a[1],
                "new_em": b[0],
                "new_f1": b[1],
                "narrow_f1": d[1],
                "gold_type": typ,
                "pred_spans": len(pb),
                "gold_spans": len(gb),
                "pred_numbers": [sorted(nums(v)) for v in pb],
                "gold_numbers": [sorted(nums(v)) for v in gb],
            }
        )
    assert allrefs
    oldem = max(x["old_em"] for x in allrefs)
    newem = max(x["new_em"] for x in allrefs)
    oldf = max(x["old_f1"] for x in allrefs)
    newf = max(x["new_f1"] for x in allrefs)
    nf = max(x["narrow_f1"] for x in allrefs)
    if (oldem, oldf) != (r["em"], r["f1"]):
        cached_diff.append({"qid": qid, "recomputed": [oldem, oldf], "cached": [r["em"], r["f1"]]})
    row = {
        "qid": qid,
        "original_em": oldem,
        "equal_em": newem,
        "original_f1": oldf,
        "equal_f1": newf,
        "delta": round(oldf - newf, 8),
        "narrow_f1": nf,
        "narrow_delta": round(oldf - nf, 8),
    }
    if oldf != newf:
        row["references"] = allrefs
    result.append(row)
N = len(result)
changed = [r for r in result if r["delta"]]
summary = {
    "rows": N,
    "original_mean_em": sum(r["original_em"] for r in result) / N,
    "original_mean_f1": sum(r["original_f1"] for r in result) / N,
    "equal_mean_em": sum(r["equal_em"] for r in result) / N,
    "equal_mean_f1": sum(r["equal_f1"] for r in result) / N,
    "changed_count": len(changed),
    "mean_f1_drop_percentage_points": 100 * sum(r["delta"] for r in result) / N,
    "narrow_mean_f1": sum(r["narrow_f1"] for r in result) / N,
    "narrow_changed_count": int(sum(r["narrow_delta"] > 0 for r in result)),
    "narrow_drop_percentage_points": 100 * sum(r["narrow_delta"] for r in result) / N,
    "cached_disagreements": len(cached_diff),
    "cached_maximizing_gold_not_official": len(gold_not_official),
    "pred_value_type_counts": dict(
        collections.Counter(type(r["answer"]["value"]).__name__ for r in predrows)
    ),
}
# Inspect official direct get_metrics examples as literals, without running tests.
literal_pairs = []
for node in ast.walk(ast.parse(test_raw.decode())):
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "get_metrics"
    ):
        if node.args:
            pred, gold = [ast.literal_eval(n) for n in node.args]
        else:
            kwargs = {n.arg: ast.literal_eval(n.value) for n in node.keywords}
            pred, gold = kwargs["predicted"], kwargs["gold"]
        literal_pairs.append((pred, gold))
multinumber_tests = sum(
    any(len(nums(bag)) >= 2 for answer in pair for bag in old._answer_to_bags(answer)[1])
    for pair in literal_pairs
)
summary["unique_query_ids"] = len({q["query_id"] for _, q in qs})
summary["duplicate_query_ids"] = [key[1] for key, rr in preds.items() if len(rr) > 1]
summary["official_literal_metric_cases"] = len(literal_pairs)
summary["official_literal_cases_with_multinumber_span"] = int(multinumber_tests)
summary["narrow_sum_f1_difference"] = sum(r["narrow_delta"] for r in result)
summary["broad_sum_f1_difference"] = sum(r["delta"] for r in result)
summary["narrow_affected_mean_f1_difference"] = (
    sum(r["narrow_delta"] for r in result) / summary["narrow_changed_count"]
)
summary["narrow_changed_to_zero"] = int(
    sum(r["narrow_delta"] > 0 and r["narrow_f1"] == 0 for r in result)
)
out = {
    "python": sys.version.split()[0],
    "packages": {n: importlib.metadata.version(n) for n in ["numpy", "scipy"]},
    "sources": MANIFEST,
    "official_dev_sha256": DEV_SHA256,
    "summary": summary,
    "changed": changed,
    "cached_disagreements": cached_diff,
    "cached_maximizing_gold_not_official": gold_not_official,
}
print(json.dumps(out, ensure_ascii=False, indent=2))
