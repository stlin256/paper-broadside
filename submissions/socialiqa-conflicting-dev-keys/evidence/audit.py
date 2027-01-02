#!/usr/bin/env python3
# SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""Audit exact duplicate Social IQa inputs with contradictory gold labels.

No model is run. Only provenance, hashes, line numbers, label letters and derived counts are
written. No dataset text, third-party source, or raw prediction file is bundled.
Python standard library suffices; --verify-sklearn additionally checks the
aggregate with the accuracy_score used by the linked public baseline scorer.
"""

from __future__ import annotations
import argparse
import ast
from collections import Counter, defaultdict
import hashlib
import gzip
import io
import json
from pathlib import Path
import sys
import tarfile
import urllib.request
import zipfile

FIELDS = ("context", "question", "answerA", "answerB", "answerC")
SOURCES = {
    "socialiqa-train-dev.zip": {
        "url": "https://storage.googleapis.com/ai2-mosaic/public/socialiqa/socialiqa-train-dev.zip",
        "sha256": "ee073914a0fc33265cfbcfc50ec20df9b2e07809c3f420f599138d1f394ef5c3",
    },
    "socialIQa_v1.4.tgz": {
        "url": "https://maartensap.com/social-iqa/data/socialIQa_v1.4.tgz",
        "sha256": "99a399d50f1a996388e94ab435ba0ceadc6b8ad9d90e6420358c962a4850d217",
    },
    "socialIQa_v1.4_withDims.tgz": {
        "url": "https://maartensap.com/social-iqa/data/socialIQa_v1.4_withDims.tgz",
        "sha256": "5efd8c27d4edfd3b3aba807b0c157b1cc84a6a415c5537d9abec1342261f7224",
    },
    "accuracy.py": {
        "url": "https://raw.githubusercontent.com/isi-nlp/ai2/3532cd8ef64d20c2fcce0e22ac8404bb514485f6/accuracy.py",
        "sha256": "2ec384fe7ee93d062a1be2e176f344e471b3f984e1368def2bea517d4ad6cb00",
    },
}


SOURCES.update(
    {
        "socialiqa-requests.jsonl.gz": {
            "url": "https://huggingface.co/datasets/allenai/DataDecide-eval-instances/resolve/23f3b2e186ca6c39026e3efa00e4af397680c075/requests/socialiqa-requests.jsonl.gz",
            "sha256": "a89dc1d7bdbbb5743c5203d900c06be984f7d277d79341cff7e38334782d0eb4",
        },
        "socialiqa-predictions.jsonl": {
            "url": "https://huggingface.co/datasets/allenai/DataDecide-eval-instances/resolve/23f3b2e186ca6c39026e3efa00e4af397680c075/sample-evals/dclm-baseline/750M/seed-14/step-25000/socialiqa-predictions.jsonl",
            "sha256": "fe3be526454ec1b9a52e3ba1aeade07bd8965cc67cccf3d417e517c93b1f8598",
        },
        "socialiqa-metrics.json": {
            "url": "https://huggingface.co/datasets/allenai/DataDecide-eval-instances/resolve/23f3b2e186ca6c39026e3efa00e4af397680c075/sample-evals/dclm-baseline/750M/seed-14/step-25000/socialiqa-metrics.json",
            "sha256": "3b6c2f95bfdf1a4c71f7720acf0806a08ca20406fc055b3f879d36fbe4a397a4",
        },
    }
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_source(name, input_dir):
    if input_dir:
        data = (input_dir / name).read_bytes()
    else:
        with urllib.request.urlopen(SOURCES[name]["url"], timeout=240) as response:
            data = response.read(12 * 1024 * 1024 + 1)
        if len(data) > 12 * 1024 * 1024:
            raise ValueError("Unexpected source size")
    if sha(data) != SOURCES[name]["sha256"]:
        raise ValueError(f"Source changed: {name}: {sha(data)}")
    return data


def key(row):
    # Case, whitespace, punctuation, and answer order are deliberately preserved.
    return tuple(row[name] for name in FIELDS)


def key_hash(row):
    obj = {name: row[name] for name in FIELDS}
    return sha(
        json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    )


def canonical_answer_key(row):
    # Additional control only; the primary claim uses exact ordered input.
    return row["context"], row["question"], tuple(sorted(row[name] for name in FIELDS[2:]))


def parse_author_archive(data):
    sets, members = {}, {}
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        for member in archive.getmembers():
            if member.isfile() and member.name.endswith(".jsonl"):
                raw = archive.extractfile(member).read()
                split = (
                    "dev"
                    if "_dev" in member.name
                    else "train"
                    if "_trn" in member.name
                    else "test"
                )
                rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
                sets[split] = rows
                members[member.name] = {"rows": len(rows), "sha256": sha(raw)}
    return sets, members


def analyze(rows, label_field="correct"):
    groups = defaultdict(list)
    for i, row in enumerate(rows):
        groups[key(row)].append(i)
    conflicts, same_gold, predictions = [], [], [None] * len(rows)
    for indices in groups.values():
        counts = Counter(rows[i][label_field] for i in indices)
        winner = min(counts, key=lambda label: (-counts[label], label))
        for i in indices:
            predictions[i] = winner
        record = {
            "lines_1based": [i + 1 for i in indices],
            "gold_letters": [rows[i][label_field] for i in indices],
            "input_sha256": key_hash(rows[indices[0]]),
            "best_consistent_correct": max(counts.values()),
            "unavoidable_errors_if_same_input_same_answer": len(indices) - max(counts.values()),
        }
        if len(indices) > 1:
            if len(counts) > 1:
                assert len(set(rows[indices[0]][field] for field in FIELDS[2:])) == 3
                conflicts.append(record)
            else:
                same_gold.append(record)
    golds = [row[label_field] for row in rows]
    correct = sum(pred == gold for pred, gold in zip(predictions, golds))
    errors = sum(record["unavoidable_errors_if_same_input_same_answer"] for record in conflicts)
    assert correct == len(rows) - errors
    return (
        {
            "rows": len(rows),
            "unique_exact_ordered_inputs": len(groups),
            "duplicate_groups": len(conflicts) + len(same_gold),
            "same_gold_duplicate_groups": len(same_gold),
            "same_gold_duplicate_rows": sum(len(r["lines_1based"]) for r in same_gold),
            "conflicting_groups": len(conflicts),
            "conflicting_rows": sum(len(r["lines_1based"]) for r in conflicts),
            "unavoidable_errors_if_same_input_same_answer": errors,
            "consistent_oracle_correct": correct,
            "consistent_oracle_accuracy": correct / len(rows),
            "consistent_oracle_accuracy_percent": 100 * correct / len(rows),
            "conflicts": conflicts,
        },
        predictions,
        golds,
    )


def data_decide(data, rows, groups, conflicts):
    """Reconstruct the published primary metric from conditional requests and outputs."""
    meta = json.loads(data["socialiqa-metrics.json"])
    task = meta["task_config"]
    assert task["primary_metric"] == "acc_per_char" and task["num_shots"] == 5
    assert task["split"] == "validation" and meta["num_instances"] == len(rows)
    requests = [
        json.loads(l) for l in gzip.decompress(data["socialiqa-requests.jsonl.gz"]).splitlines()
    ]
    predictions = [json.loads(l) for l in data["socialiqa-predictions.jsonl"].splitlines()]
    assert len(predictions) == len(rows) and len(requests) == len(rows) * 6
    # The second block of requests is for the separate unconditional metric.
    conditional = requests[: len(rows) * 3]
    assert all(
        q["doc_id"] == i // 3 + task["metric_kwargs"]["uncond_docid_offset"]
        for i, q in enumerate(requests[len(rows) * 3 :])
    )
    answers, correct, inputs = [], [], []
    for i, (row, pred) in enumerate(zip(rows, predictions)):
        assert pred["doc_id"] == pred["native_id"] == i
        assert all(pred[k] == meta[k] for k in ["model_hash", "task_hash"])
        gold = ord(row["correct"]) - ord("A")
        assert pred["metrics"]["correct_choice"] == pred["label"] == gold
        assert len(pred["model_output"]) == 3
        prompts, scores = [], []
        for j, out in enumerate(pred["model_output"]):
            q = conditional[3 * i + j]
            assert q["task_name"] == "socialiqa" and q["idx"] == j
            assert q["doc_id"] == q["native_id"] == q["doc"]["index"] == i
            assert q["label"] == q["doc"]["gold"] == gold
            assert key(q["doc"]) == key(row)
            request = q["request"]
            assert request["context"].endswith(q["doc"]["query"])
            assert request["continuation"] == " " + row[FIELDS[2 + j]]
            assert len(request["continuation"]) == out["num_chars"]
            score = out["sum_logits"] / out["num_chars"]
            assert score == out["logits_per_char"]
            prompts.append((request["context"], request["continuation"]))
            scores.append(score)
        # No arbitrary tie choice is needed on the five relevant pairs.
        answer = scores.index(max(scores))
        assert answer == pred["metrics"]["predicted_index_per_char"]
        credit = int(answer == gold)
        assert credit == pred["metrics"]["acc_per_char"]
        inputs.append(prompts)
        answers.append("ABC"[answer])
        correct.append(credit)
    assert sum(correct) / len(rows) == meta["metrics"]["acc_per_char"]
    controls = [
        g
        for g in groups.values()
        if len(g) == 2 and rows[g[0]]["correct"] == rows[g[1]]["correct"]
    ]
    assert len(controls) == 19
    matches = sum(answers[i] == answers[j] for i, j in controls)
    assert all(correct[i] == correct[j] for i, j in controls if answers[i] == answers[j])
    for item in conflicts:
        i, j = [a - 1 for a in item["lines_1based"]]
        assert inputs[i] == inputs[j]
        assert predictions[i]["model_output"] == predictions[j]["model_output"]
        per_char = [o["logits_per_char"] for o in predictions[i]["model_output"]]
        assert per_char.count(max(per_char)) == 1
        assert answers[i] == answers[j]
        item["DataDecide"] = {
            "all_three_conditional_prompts_and_completions_equal": True,
            "all_three_model_output_objects_equal": True,
            "primary_answer_both": answers[i],
            "primary_credit_in_row_order": [correct[i], correct[j]],
        }
    flips = sum(sum(r["DataDecide"]["primary_credit_in_row_order"]) == 1 for r in conflicts)
    assert flips == 4 and sum(correct) == 966
    return {
        "source_model": meta["model_config"]["model"],
        "revision": meta["model_config"]["revision"],
        "num_shots": task["num_shots"],
        "split": task["split"],
        "primary_metric": task["primary_metric"],
        "matched_items": len(rows),
        "matched_conditional_requests": len(conditional),
        "recomputed_correct": sum(correct),
        "published_and_recomputed_accuracy": sum(correct) / len(rows),
        "pairs_with_one_correct_one_incorrect": flips,
        "pairs_with_both_incorrect": len(conflicts) - flips,
        "same_key_control_pairs": len(controls),
        "same_key_same_prediction_pairs": matches,
        "same_key_control_different_credit_pairs": sum(
            correct[i] != correct[j] for i, j in controls
        ),
        "sensitivity_if_each_pair_reuses_either_existing_key_for_both_copies": {
            "min_correct": sum(correct) - flips,
            "max_correct": sum(correct) + flips,
            "interpretation": "Counterfactual only. No claim about the better label.",
        },
    }


def main():
    if not __debug__:
        raise RuntimeError("Run without -O so all checks are enabled.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input-dir",
        type=Path,
        help="Optional directory holding the seven hash-pinned source files.",
    )
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("results.json"))
    parser.add_argument(
        "--verify-sklearn",
        action="store_true",
        help="Also run sklearn.metrics.accuracy_score on the derived consistent oracle.",
    )
    args = parser.parse_args()
    data = {name: read_source(name, args.input_dir) for name in SOURCES}
    plain, plain_members = parse_author_archive(data["socialIQa_v1.4.tgz"])
    dims, dims_members = parse_author_archive(data["socialIQa_v1.4_withDims.tgz"])
    assert {split: len(rows) for split, rows in plain.items()} == {
        "train": 33410,
        "dev": 1954,
        "test": 2224,
    }
    dev, oracle, golds = analyze(plain["dev"])
    test, _, _ = analyze(plain["test"])
    # Independent grouping using the raw visible-input lines in the AI2 mirror.
    with zipfile.ZipFile(io.BytesIO(data["socialiqa-train-dev.zip"])) as archive:
        raw = archive.read("socialiqa-train-dev/dev.jsonl")
        labels_raw = archive.read("socialiqa-train-dev/dev-labels.lst")
    lines = raw.splitlines()
    mirror_rows = [json.loads(line) for line in lines]
    mirror_labels = [int(line) for line in labels_raw.splitlines() if line.strip()]
    assert len(mirror_rows) == len(mirror_labels) == len(plain["dev"])
    assert all(key(a) == key(b) for a, b in zip(mirror_rows, plain["dev"]))
    assert all(
        chr(64 + label) == row["correct"] for label, row in zip(mirror_labels, plain["dev"])
    )
    raw_groups = defaultdict(list)
    for i, line in enumerate(lines):
        raw_groups[line].append(i)
    independent_conflicts = [
        indices for indices in raw_groups.values() if len({mirror_labels[i] for i in indices}) > 1
    ]
    independent_pairs = sorted([i + 1 for i in indices] for indices in independent_conflicts)
    assert independent_pairs == sorted(record["lines_1based"] for record in dev["conflicts"])
    # Compare current author metadata release, excluding only fields which encode
    # the answer label itself. All other metadata must agree within each pair.
    correspondence = {}
    for split in ["train", "dev", "test"]:
        assert len(plain[split]) == len(dims[split])
        input_differences = sum(key(a) != key(b) for a, b in zip(plain[split], dims[split]))
        label_differences = sum(
            a["correct"] != b["label_letter"] for a, b in zip(plain[split], dims[split])
        )
        assert input_differences == 0
        assert all(ord(row["label_letter"]) - ord("A") == row["label_ix"] for row in dims[split])
        correspondence[split] = {
            "input_differences": input_differences,
            "label_differences": label_differences,
        }
    assert correspondence["dev"]["label_differences"] == 0
    assert correspondence["test"]["label_differences"] == 0
    metadata_label_fields = {"label_ix", "label_letter", "answerSourcesWithCor"}
    for record in dev["conflicts"]:
        pair = [dims["dev"][line - 1] for line in record["lines_1based"]]
        different = sorted(
            name
            for name in set().union(*(row.keys() for row in pair))
            if len({json.dumps(row.get(name), sort_keys=True) for row in pair}) > 1
        )
        assert set(different) <= metadata_label_fields
        record["metadata_fields_different"] = different
        record["all_nonlabel_metadata_equal"] = True
        record["ai2_raw_input_line_sha256"] = sha(lines[record["lines_1based"][0] - 1])
        record["ai2_raw_input_lines_byte_identical"] = (
            len({lines[line - 1] for line in record["lines_1based"]}) == 1
        )
        assert record["ai2_raw_input_lines_byte_identical"]
        labels = record["gold_letters"]
        record["scores_if_both_copies_answered_same_letter"] = {
            letter: sum(label == letter for label in labels) for letter in "ABC"
        }
        assert max(record["scores_if_both_copies_answered_same_letter"].values()) == 1
    # Option-order independent control maps each gold letter back to answer text.
    canon = defaultdict(list)
    for row in plain["dev"]:
        canon[canonical_answer_key(row)].append(row["answer" + row["correct"]])
    canonical_conflict_groups = sum(len(set(answers)) > 1 for answers in canon.values())
    assert canonical_conflict_groups == dev["conflicting_groups"]
    # Gold copied row-by-row reaches 100%, but answers identical inputs differently
    # in each conflicting group. This is a condition check, not a useful model.
    raw_label_copy_correct = sum(a == b for a, b in zip(golds, golds))
    assert raw_label_copy_correct == dev["rows"]
    scorer_tree = ast.parse(data["accuracy.py"].decode())
    calls = [
        node
        for node in ast.walk(scorer_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "accuracy_score"
    ]
    assert len(calls) == 1
    sklearn_check = {"requested": args.verify_sklearn}
    if args.verify_sklearn:
        import sklearn
        from sklearn.metrics import accuracy_score

        actual = float(accuracy_score(golds, oracle))
        assert abs(actual - dev["consistent_oracle_accuracy"]) < 1e-15
        assert float(accuracy_score(golds, golds)) == 1.0
        sklearn_check.update(
            {
                "version": sklearn.__version__,
                "accuracy": actual,
                "agrees_with_independent_count": True,
            }
        )
    assert (
        dev["conflicting_groups"] == 5 and dev["unavoidable_errors_if_same_input_same_answer"] == 5
    )
    assert test["conflicting_groups"] == 0
    measured = data_decide(data, plain["dev"], raw_groups, dev["conflicts"])
    output = {
        "data_decide": measured,
        "claim": "In four of five conflicting pairs the same archived model outputs receive opposite credit. Five exact duplicate pairs in the official 1,954-row Social IQa development set have contradictory gold labels. A deterministic pointwise predictor that always answers identical visible inputs identically cannot score above 1,949/1,954 on this pinned release.",
        "scope": "Exact context, question, all three answers, and answer order. No normalization. Development split only. Published DataDecide outputs re-scored. No model was run.",
        "sources": SOURCES,
        "paper": {
            "url": "https://aclanthology.org/D19-1454/",
            "pdf_sha256": "eae47cc637bb47730e3b3310a5da164d26910c8dcdda576fc6227f4a7c5502dc",
            "locations": ["p4466 section3.4", "p4467 section4 and Table2"],
        },
        "prior_report": {
            "url": "https://openwitness.net/p/9735",
            "date": "2026-10-22",
            "role": "Prior public automated report used as a lead. The source archives were independently downloaded and recounted for this audit. No first-discovery claim.",
        },
        "archive_members": {
            "author_plain": plain_members,
            "author_with_dimensions": dims_members,
            "ai2_mirror_dev": {
                "rows": len(mirror_rows),
                "data_sha256": sha(raw),
                "labels_sha256": sha(labels_raw),
            },
        },
        "development": dev,
        "controls": {
            "test_split": test,
            "independent_raw_byte_conflict_lines_1based": independent_pairs,
            "option_multiset_with_answer_text_mapping_conflicting_groups": canonical_conflict_groups,
            "author_release_correspondence": correspondence,
            "normal_duplicate_groups_with_same_label": dev["same_gold_duplicate_groups"],
            "normal_duplicate_rows_scoreable_without_conflict": dev["same_gold_duplicate_rows"],
            "rowwise_gold_copy_correct": raw_label_copy_correct,
            "rowwise_gold_copy_condition_violations": dev["conflicting_groups"],
        },
        "scoring": {
            "definition": "One point iff predicted label equals the row gold, then average over rows.",
            "public_baseline_accuracy_score_call_line": calls[0].lineno,
            "source_inspection": "The baseline script was hash checked and its accuracy_score call statically located. This audit independently counts equality and optionally invokes sklearn itself; it does not run the baseline model or its whole CLI.",
            "sklearn_check": sklearn_check,
        },
        "limitations": [
            "Does not adjudicate which social answer should be accepted.",
            "Does not establish the annotation mechanism that produced the duplicate labels.",
            "The 99.744% bound requires identical visible inputs to receive the same answer. A randomized or row-index-aware procedure can violate that condition.",
            "No recalculation of the paper models, leaderboard scores, or ranks. The test split is a negative control, not evidence of contradictory test labels.",
            "Three archives share an upstream dataset and are not independent annotations.",
        ],
        "validation": {"all_assertions_passed": True, "accuracy_tolerance": 1e-15},
        "environment": {"python": sys.version.split()[0]},
        "licenses": {
            "original_script_and_prose": "MITNC-1.0",
            "original_derived_counts_and_hash_manifest": "CC BY 4.0",
            "third_party_data": "Not included; follow original source terms.",
        },
    }
    args.output.write_text(
        json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    )
    print(
        json.dumps(
            {
                "rows": dev["rows"],
                "exact_duplicate_groups": dev["duplicate_groups"],
                "conflicting_groups": dev["conflicting_groups"],
                "unavoidable_errors_for_consistent_predictions": dev[
                    "unavoidable_errors_if_same_input_same_answer"
                ],
                "upper_bound_percent": dev["consistent_oracle_accuracy_percent"],
                "all_assertions_passed": True,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
