"""Run 'python3 check.py CACHE' for V1, add --predictions for the V2 replay.

Use a dedicated cache folder. Requires curl, plus duckdb for --predictions.
Review the two pinned upstream evaluators before running. Only those two
verified Python files are executed. Data stay in the local cache.
"""
import argparse
from collections import defaultdict
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
from itertools import combinations
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace
from zipfile import ZipFile


# Each local name maps to an immutable digest and the public source URL.
FILES = {
    "oldEval.py": (
        "e031cf87aa7247ea41fc4e2f01d6d66ea8051ef9f75208872e91da05d558db6a",
        "https://raw.githubusercontent.com/GT-Vision-Lab/VQA/458a8b268b1a239dc388e0af4423f3fe7477b04f/PythonEvaluationTools/vqaEvaluation/vqaEval.py"),
    "vqaEval.py": (
        "f08edfcad5be0112500993e245c706b6cb928eadebe203f89f838e5e0d04bec8",
        "https://raw.githubusercontent.com/GT-Vision-Lab/VQA/a013f0043c1e2cdc995922dfe257f7149aa9af06/PythonEvaluationTools/vqaEvaluation/vqaEval.py"),
    "v1q.zip": (
        "6576103a67f68c90f50424f2b641bdcb9d0b997587bb61d73018396fe7af8aae",
        "https://s3.amazonaws.com/cvmlp/vqa/mscoco/vqa/Questions_Val_mscoco.zip"),
    "v1val.zip": (
        "12243b1adb1375492586110714b482ba39899a7a68972f566bd1648147fe6ac4",
        "https://s3.amazonaws.com/cvmlp/vqa/mscoco/vqa/Annotations_Val_mscoco.zip"),
    "v2q.zip": (
        "e71f6c5c3e97a51d050f28243e262b28cd0c48d11a6b4632d769d30d3f93222a",
        "https://cvmlp.s3.amazonaws.com/vqa/mscoco/vqa/v2_Questions_Val_mscoco.zip"),
    "val.zip": (
        "0caae7c8d1dafd852727f5ac046bc1efca9b72026bd6ffa34fc489f3a7b3291e",
        "https://cvmlp.s3.amazonaws.com/vqa/mscoco/vqa/v2_Annotations_Val_mscoco.zip"),
    "map0.parquet": (
        "e2ef22b49dbb7b912b2a1c11fa2d0836d62fee2d1475bb7b7be676a77656e194",
        "https://huggingface.co/datasets/Multimodal-Fatima/VQAv2_minival/resolve/90de28401a0e884afe9de80586eec47d1c0cd065/data/validation-00000-of-00004-e2bf88ec6ea45ca9.parquet"),
    "map1.parquet": (
        "2850869c6f04a4a6766864d73fab52f55ea6071b84b7455361bdc70e6b087d21",
        "https://huggingface.co/datasets/Multimodal-Fatima/VQAv2_minival/resolve/90de28401a0e884afe9de80586eec47d1c0cd065/data/validation-00001-of-00004-4c536043e8b6f4ee.parquet"),
    "map2.parquet": (
        "aa17f1017bb3ec7b1fc82d306d8e6423708e02ef25167469cc2918ea98c1d279",
        "https://huggingface.co/datasets/Multimodal-Fatima/VQAv2_minival/resolve/90de28401a0e884afe9de80586eec47d1c0cd065/data/validation-00002-of-00004-a70a5a2d2dae8ea6.parquet"),
    "map3.parquet": (
        "3543a3f0234ab4dfbc5d54b795a3b07a23b56341c50e8333d36a6399b082e81e",
        "https://huggingface.co/datasets/Multimodal-Fatima/VQAv2_minival/resolve/90de28401a0e884afe9de80586eec47d1c0cd065/data/validation-00003-of-00004-20d5b1ede5d175b8.parquet"),
}

# Local identifiers only. The source paths identify the archives and splits.
PREDICTIONS = {
    54: (
        "9b0f9409d9c2bb37b7073e4de0955b624fcec1e2c4b4778402cf600ff1d4d773",
        "https://huggingface.co/datasets/Multimodal-Fatima/VQAv2_minival_google_flan_t5_xxl_mode_VQAv2_visclues_ns_25994_open_ended/"
        "resolve/c2f68cb79058d5c59b1f3a33f2a8738ff5b5d330/"
        "data/fewshot_0_bs_128-00000-of-00001-8c2e40095d99a6b0.parquet"),
    55: (
        "e810df28855c35e11a83bffa69fc28c4011f7c9eec99678cfba8e49ceb8a0c65",
        "https://huggingface.co/datasets/Multimodal-Fatima/VQAv2_minival_google_flan_t5_xxl_mode_VQAv2_visclues_detection_ns_25994_open_ended/"
        "resolve/4688373bb270bf6fac69277394c97fc7e1d6fc69/"
        "data/fewshot_0_bs_16-00000-of-00001-840c6e478de35655.parquet"),
    253: (
        "c1ae5f765e4eec372a7944a0f00aafd82871400f6fc2d3d2b69a4cd788adf67f",
        "https://huggingface.co/datasets/CVasNLPExperiments/VQAv2_minival_no_image_google_flan_t5_xl_mode_T_Q_rices_ns_25994/"
        "resolve/3cf524bd91fd29498b4ccd60d13c51b385eef530/"
        "data/fewshot_0_clip_tags_LAION_ViT_H_14_2B_with_openai_Attributes_LAION_ViT_H_14_2B_descriptors_text_davinci_003_full_DETA_detections_deta_swin_large_o365_coco_classes_caption_module_random_-00000-of-00001-48c7f988eb31b7a1.parquet"),
    254: (
        "c77832f093ebe97cbdeb35e3138f02c25666810c3bb7ecf71947819169c7bd43",
        "https://huggingface.co/datasets/CVasNLPExperiments/VQAv2_minival_no_image_google_flan_t5_xl_mode_T_A_Q_rices_ns_25994/"
        "resolve/dadd4c480f90ba399af0359226efca7967a243a2/"
        "data/fewshot_0_clip_tags_LAION_ViT_H_14_2B_with_openai_Attributes_LAION_ViT_H_14_2B_descriptors_text_davinci_003_full_DETA_detections_deta_swin_large_o365_coco_classes_caption_module_random_-00000-of-00001-8b03a54bf817f365.parquet"),
    255: (
        "eabb404fb039d345a223d6c4cad2e81ac96b000766d3ef273ef0f3aa35d8e946",
        "https://huggingface.co/datasets/CVasNLPExperiments/VQAv2_minival_no_image_google_flan_t5_xl_mode_A_Q_rices_ns_25994/"
        "resolve/6c22e1e0d5b5eacaa355b9317e4f622978824de6/"
        "data/fewshot_0_clip_tags_LAION_ViT_H_14_2B_with_openai_Attributes_LAION_ViT_H_14_2B_descriptors_text_davinci_003_full_DETA_detections_deta_swin_large_o365_clip_ViT_L_14_blip_caption_caption_module_random_-00000-of-00001-26b9d2a392b1f31b.parquet"),
    256: (
        "8097953c691cc90364317aa1db7c702293dc71bd169b1c336dd1362a13869eeb",
        "https://huggingface.co/datasets/CVasNLPExperiments/VQAv2_minival_no_image_google_flan_t5_xl_mode_T_A_D_PNP_FILTER_Q_rices_ns_25994/"
        "resolve/f06c91610a2dbcb42c6b7db27d3ac26db0f8adce/"
        "data/fewshot_0_clip_tags_LAION_ViT_H_14_2B_with_openai_Attributes_LAION_ViT_H_14_2B_descriptors_text_davinci_003_full_DETA_detections_deta_swin_large_o365_clip_ViT_L_14_blip_caption_caption_module_random_-00000-of-00001-985d213eb391eb47.parquet"),
    257: (
        "88cec6a9ba9b61bb3a795e62cf0e386790a470202c45415f6458e859b7a0ff8e",
        "https://huggingface.co/datasets/CVasNLPExperiments/VQAv2_minival_no_image_google_flan_t5_xl_mode_D_PNP_FILTER_Q_rices_ns_25994/"
        "resolve/340dc8770015e61cc52c61a60060ec02c3b1bc2d/"
        "data/fewshot_0_clip_tags_LAION_ViT_H_14_2B_with_openai_Attributes_LAION_ViT_H_14_2B_descriptors_text_davinci_003_full_DETA_detections_deta_swin_large_o365_clip_ViT_L_14_blip_caption_caption_module_random_-00000-of-00001-5e454c2524b126a4.parquet"),
    258: (
        "89ad7c696482ad743a3f1d96d029ce5f11df8983967a42f03a30e1c1eb238dd8",
        "https://huggingface.co/datasets/CVasNLPExperiments/VQAv2_minival_no_image_google_flan_t5_xl_mode_C_Q_rices_ns_25994/"
        "resolve/ff4d1c99bb5897000ce199e4af2a326323eab88c/"
        "data/fewshot_0_clip_tags_LAION_ViT_H_14_2B_with_openai_Attributes_LAION_ViT_H_14_2B_descriptors_text_davinci_003_full_DETA_detections_deta_swin_large_o365_clip_ViT_L_14_blip_caption_caption_module_random_-00000-of-00001-0af319310e6cdad4.parquet"),
    259: (
        "ed182b9e2c5056b13e1974d70f0de58b31c98120929d170ff1e3ded7d4ae5bf0",
        "https://huggingface.co/datasets/CVasNLPExperiments/VQAv2_minival_no_image_google_flan_t5_xl_mode_D_PNP_FILTER_C_Q_rices_ns_25994/"
        "resolve/f1dce0cc16ed563e72768a5f33a59f0af4ac8324/"
        "data/fewshot_0_clip_tags_LAION_ViT_H_14_2B_with_openai_Attributes_LAION_ViT_H_14_2B_descriptors_text_davinci_003_full_DETA_detections_deta_swin_large_o365_clip_ViT_L_14_blip_caption_caption_module_random_-00000-of-00001-f9b820463f64380c.parquet"),
    260: (
        "fecc7c085fc67f7fc874185db20dac646394feecda99e22cb9cc7b4a7da8be33",
        "https://huggingface.co/datasets/CVasNLPExperiments/VQAv2_minival_no_image_google_flan_t5_xl_mode_A_D_PNP_FILTER_C_Q_rices_ns_25994/"
        "resolve/369e78ed2b42ff37362e5e77ea6c30f7cc06604a/"
        "data/fewshot_0_clip_tags_LAION_ViT_H_14_2B_with_openai_Attributes_LAION_ViT_H_14_2B_descriptors_text_davinci_003_full_DETA_detections_deta_swin_large_o365_clip_ViT_L_14_blip_caption_caption_module_random_-00000-of-00001-619e5f59581e3a65.parquet"),
    261: (
        "9b628d0aa245b2f968b840b7e98601802e3c5a1e250fe65c2ee362eab681ae0c",
        "https://huggingface.co/datasets/CVasNLPExperiments/VQAv2_minival_no_image_google_flan_t5_xl_mode_T_D_PNP_FILTER_C_Q_rices_ns_25994/"
        "resolve/f574a95bec07b89f224fd2e15b172e25f9190d7d/"
        "data/fewshot_0_clip_tags_LAION_ViT_H_14_2B_with_openai_Attributes_LAION_ViT_H_14_2B_descriptors_text_davinci_003_full_DETA_detections_deta_swin_large_o365_clip_ViT_L_14_blip_caption_caption_module_random_-00000-of-00001-26f13db4e31bcaf9.parquet"),
    299: (
        "19e3dfb36d05c42b962d8024f5310fc7c637479cef59c1bfdd1ed5e7d0be44c8",
        "https://huggingface.co/datasets/CVasNLPExperiments/VQAv2_minival_validation_google_flan_t5_xxl_mode_D_PNP_GENERIC_C_Q_rices_ns_25994/"
        "resolve/805a91866c7243826ae16a129e4135dc05498ca0/"
        "data/fewshot_0_clip_tags_LAION_ViT_H_14_2B_with_openai_Attributes_LAION_ViT_H_14_2B_descriptors_text_davinci_003_full_DETA_detections_deta_swin_large_o365_coco_classes_caption_all_patches_Salesforce_blip_image_captioning_large_clean_-00000-of-00001-d3e22c5b919fc494.parquet"),
    300: (
        "af311bf4d2bdfbf69f0efaf35d35fafd53396d0f73c340d98757bdd272b57c9e",
        "https://huggingface.co/datasets/CVasNLPExperiments/VQAv2_minival_validation_google_flan_t5_xxl_mode_C_D_PNP_GENERIC_Q_rices_ns_25994/"
        "resolve/5cdc14fd782d0d3a9500c40ddb17f7ba10f6333e/"
        "data/fewshot_0_clip_tags_LAION_ViT_H_14_2B_with_openai_Attributes_LAION_ViT_H_14_2B_descriptors_text_davinci_003_full_DETA_detections_deta_swin_large_o365_coco_classes_caption_all_patches_Salesforce_blip_image_captioning_large_clean_-00000-of-00001-fc043adab8eead65.parquet"),
    301: (
        "045108b73be0431f5f45ef6832f86ab9c97438c2cc3d4a326e793112a93b8936",
        "https://huggingface.co/datasets/CVasNLPExperiments/VQAv2_minival_validation_google_flan_t5_xxl_mode_A_C_D_PNP_GENERIC_Q_rices_ns_25994/"
        "resolve/e53fb27b2703cadb2261481e0220dcc9cd67ca81/"
        "data/fewshot_0_clip_tags_LAION_ViT_H_14_2B_with_openai_Attributes_LAION_ViT_H_14_2B_descriptors_text_davinci_003_full_DETA_detections_deta_swin_large_o365_coco_classes_caption_all_patches_Salesforce_blip_image_captioning_large_clean_-00000-of-00001-f95b8a7b0957414c.parquet"),
    310: (
        "35f61c191a86cfc1c0989fbde3c3369e05c102c493295c669b0bafcf1be09689",
        "https://huggingface.co/datasets/CVasNLPExperiments/VQAv2_minival_validation_google_flan_t5_xxl_mode_Q_rices_ns_25994/"
        "resolve/0277da780458a908fad2d83344c82638a1408607/"
        "data/fewshot_0_clip_tags_LAION_ViT_H_14_2B_with_openai_Attributes_LAION_ViT_H_14_2B_descriptors_text_davinci_003_full_DETA_detections_deta_swin_large_o365_coco_classes_caption_all_patches_Salesforce_blip_image_captioning_large_clean_-00000-of-00001-d731ac8617efd36e.parquet"),
    315: (
        "46ca451c51b0479df5fd638cea8e5e163f26b1e75375317c5bd1351399c882e3",
        "https://huggingface.co/datasets/CVasNLPExperiments/VQAv2_minival_validation_google_flan_t5_xxl_mode_CM_Q_rices_ns_25994/"
        "resolve/0dee0f3ca84e7e650c7cf58a0066ee993ae5019a/"
        "data/fewshot_0-00000-of-00001-9a069ad0cc6133ba.parquet"),
}


def get(name):
    path = args.cache / name
    digest, url = FILES[name]
    if not path.is_file():
        tmp = path.with_suffix(path.suffix + ".part")
        subprocess.run(["curl", "-q", "-fsSL", "--retry", "2", "--proto", "=https",
                        "-o", str(tmp), url], check=True)
        if sha256(tmp.read_bytes()).hexdigest() != digest:
            raise ValueError("Download mismatch for " + name)
        tmp.replace(path)
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("Cache mismatch for " + name)
    return path


def evaluator(name):
    source = get(name).read_text(encoding="utf-8")
    for msg in ("computing accuracy", "Done computing accuracy"):
        statement = f'print "{msg}"'
        assert source.count(statement) == 1
        source = source.replace(statement, f'print("{msg}")')
    namespace = {}
    exec(compile(source, name, "exec"), namespace)
    return namespace["VQAEval"]


def load(name, key, size):
    with ZipFile(get(name)) as z:
        member, = [s for s in z.namelist() if not s.startswith("MultipleChoice")]
        rows = json.loads(z.read(member))[key]
    index = {x["question_id"]: x for x in rows}
    assert len(index) == len(rows) == size
    if key == "annotations":
        assert all(len(r["answers"]) == len({x["answer_id"] for x in r["answers"]})
                   == 10 for r in rows)
    return index


def votes(row):
    return [x["answer"] for x in row["answers"]]


def score(cls, refs, predictions):
    # The evaluator edits labels in place. Always make fresh answer dictionaries.
    assert predictions.keys() == refs.keys()
    qa = {i: dict(r, answers=[a.copy() for a in r["answers"]]) for i, r in refs.items()}
    gt = SimpleNamespace(qa=qa, getQuesIds=lambda: list(qa))
    res = SimpleNamespace(qa={i: {"answer": p} for i, p in predictions.items()})
    ev = cls(gt, res)
    with redirect_stdout(StringIO()):
        ev.evaluate()
    assert ev.evalQA.keys() == refs.keys()
    assert set(ev.evalQA.values()) <= {0, 30, 60, 90, 100}
    return ev.evalQA


def unanimity(refs):
    return {i for i, r in refs.items() if votes(r) == ["yes"] * 10}


def baseline():
    refs = load("v1val.zip", "annotations", 121512)
    questions = load("v1q.zip", "questions", 121512)
    assert questions.keys() == refs.keys()
    groups = defaultdict(list)
    for i, q in questions.items():
        assert q["image_id"] == refs[i]["image_id"]
        groups[q["image_id"], q["question"]].append(i)
    pairs = sorted(sorted(v) for v in groups.values() if len(v) > 1)
    assert all(len(v) == 2 for v in pairs)
    ten = unanimity(refs)
    nine = {i for i, r in refs.items() if votes(r).count("yes") == 9 and "no" in votes(r)}
    assert set(groups[408873, "Is this a zoo?"]) == {4088731, 4088732}
    assert 4088731 in nine and 4088732 in ten
    print("V1 val | N, image+text keys, duplicate pairs, 9y1n, 10y")
    print(len(refs), len(groups), len(pairs), len(nine), len(ten))
    for year, cls in versions.items():
        lo = score(cls, refs, dict.fromkeys(refs, "yes"))
        hi = score(cls, refs, dict.fromkeys(refs, "Yes"))
        lost = {i for i in refs if lo[i] != hi[i]}
        assert lost == (ten if year == 2021 else set())
        assert all((lo[i], hi[i]) == (100, 0) for i in lost)
        assert all(lo[i] == hi[i] == 100 for i in nine)
        print(year, "yes / Yes (sum of fractional credits, percent)",
              [(sum(s.values())/100, round(sum(s.values())/len(s), 5)) for s in (lo, hi)])
        print("changed, pp lost", len(lost), round(len(lost)*100/len(lo), 5))
        hits = [p for p in pairs if lo[p[0]] == lo[p[1]] == 100 and hi[p[0]] != hi[p[1]]]
        print("duplicate pairs with 100/100 for yes but unequal for Yes", len(hits))
        for p in hits or [[4088731, 4088732]]:
            print("image", refs[p[0]]["image_id"], "(qid, yes votes, yes score, Yes score)",
                  [(i, votes(refs[i]).count("yes"), lo[i], hi[i]) for i in p])


def replay():
    import duckdb

    n = 25994
    print("\nV2 minival | DuckDB", duckdb.__version__)
    mapping = []
    blocks = []
    for k in range(4):
        file = get(f"map{k}.parquet")
        start = len(mapping)
        mapping.extend(duckdb.read_parquet(str(file)).project("id, question_id, question").fetchall())
        blocks.append((start, len(mapping)))
    assert mapping == sorted(mapping)
    ids = [q for _, q, _ in mapping]
    assert [j for j, _, _ in mapping] == list(range(n))
    assert len(set(ids)) == n
    questions = load("v2q.zip", "questions", 214354)
    assert all(questions[i]["question"] == text for _, i, text in mapping)
    all_refs = load("val.zip", "annotations", 214354)
    refs = {i: all_refs[i] for i in ids}
    assert all(questions[i]["image_id"] == refs[i]["image_id"] for i in refs)
    del all_refs, questions
    ten = unanimity(refs)
    cls = versions[2021]
    norm = cls(SimpleNamespace(getQuesIds=lambda: []), None)

    def process(a):
        a = a.replace("\n", " ").replace("\t", " ").strip()
        return norm.processDigitArticle(norm.processPunctuation(a))

    print("N, unanimous yes", n, len(ten))
    totals = {}
    paired = {}
    labels = None
    for k in PREDICTIONS:
        file = get(f"{k}.parquet")
        rows = duckdb.read_parquet(str(file)).project("id, question, true_label, prediction").fetchall()
        rows.sort(key=lambda r: r[0])
        assert len(rows) == n
        assert all(j == idx and question == text for (j, question, _, _), (idx, _, text)
                   in zip(rows, mapping))
        embedded = [r[2] for r in rows]
        if labels is None:
            labels = embedded
            different = sum(votes(refs[i]) != v for i, v in zip(ids, labels))
            assert all(list(map(process, votes(refs[i]))) == v for i, v in zip(ids, labels))
            print("archives vs official ten votes | raw mismatches, normalized mismatches", different, 0)
            print("key | literal yes | lost full credits | raw sum | edited sum | raw % | edited %")
        assert embedded == labels
        pred = {i: r[3] for i, r in zip(ids, rows)}
        assert all(a == a.lower() for a in pred.values())
        edit = {i: "Yes" if a == "yes" else a for i, a in pred.items()}
        raw, edited = (score(cls, refs, x) for x in (pred, edit))
        loss = {i for i in refs if raw[i] != edited[i]}
        assert loss == {i for i in ten if pred[i] == "yes"}
        assert all((raw[i], edited[i]) == (100, 0) for i in loss)
        totals[k] = a, b = sum(raw.values()), sum(edited.values())
        print(k, sum(x == "yes" for x in pred.values()), len(loss),
              a/100, b/100, f"{a/n:.5f}", f"{b/n:.5f}")
        if k in (257, 258):
            paired[k] = raw, edited, loss
            prior = score(versions[2016], refs, pred)
            assert prior == score(versions[2016], refs, edit)
            print("   2016 control | both %", f"{sum(prior.values())/n:.5f}", "changed 0")
    a, b = paired[257], paired[258]
    print("both lost, only 257 lost, only 258 lost",
          len(a[2] & b[2]), len(a[2] - b[2]), len(b[2] - a[2]))
    print("file blocks | N, 257 minus 258 in fractional credits before and after")
    for lo, hi in blocks:
        print(hi-lo, [sum(a[j][i]-b[j][i] for i in ids[lo:hi])/100 for j in (0, 1)])
    upsets = []
    ties = 0
    for i, j in combinations(totals, 2):
        a, b = totals[i]
        c, d = totals[j]
        if (a-c) * (b-d) < 0:
            upsets.append((i, j) if a > c else (j, i))
        if a == c or b == d:
            ties += 1
    print("pairs, strict reversals, ties in either condition",
          len(totals)*(len(totals)-1)//2, len(upsets), ties)
    print("(original leader, edited leader)", upsets)
    print("within 253..261 | reversals among 36", [(i, j) for i, j in upsets
                                                  if 253 <= i <= 261 and 253 <= j <= 261])
    print("257 minus 258 | raw and edited pp",
          [round((a-b)/n, 5) for a, b in zip(totals[257], totals[258])])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--predictions", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Do not disable assertions.")
    args.cache.mkdir(parents=True, exist_ok=True)
    FILES.update({f"{i}.parquet": pair for i, pair in PREDICTIONS.items()})
    versions = {2016: evaluator("oldEval.py"), 2021: evaluator("vqaEval.py")}
    baseline()
    if args.predictions:
        replay()
