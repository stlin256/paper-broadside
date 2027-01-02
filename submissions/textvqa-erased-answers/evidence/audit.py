#!/usr/bin/env python3
"""Audit released TextVQA annotations using hash-pinned public evaluators.
Original audit program: MITNC-1.0. Original aggregate output: CC BY 4.0.
No image, question list, or third-party implementation is redistributed.
Python 3.9+; standard library only. Downloads remain in --cache.
"""

import argparse
import ast
from collections import Counter
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re
import urllib.request

SOURCES = {
    "rosetta.json": {
        "url": "https://dl.fbaipublicfiles.com/textvqa/data/TextVQA_Rosetta_OCR_v0.2_val.json",
        "sha256": "5fe60362e43381e10b29bf25cc84bb0cebcabf155a32e7121208b51a5a02715c",
        "bytes": 9830753,
    },
    "textvqa_val.json": {
        "url": "https://dl.fbaipublicfiles.com/textvqa/data/TextVQA_0.5.1_val.json",
        "sha256": "4ceb5aadc1a41719d0a3e4dfdf06838bcfee1db569a9a65ee67d31c99893081d",
        "bytes": 3116162,
    },
    "m4c_evaluators.py": {
        "url": "https://raw.githubusercontent.com/facebookresearch/mmf/8dbafaeadd60d66867d682752e005eb3daf3bf61/mmf/utils/m4c_evaluators.py",
        "sha256": "e10a99e15c4658f8d0d83a05cc536c835922e701171fce0016718bec021b8c0a",
        "bytes": 10236,
    },
    "textvqa_eval_2019.py": {
        "url": "https://gist.githubusercontent.com/ronghanghu/ec6efe1e0fb8fee65866912006711de3/raw/bac8d9c1d415eae8d5215b59173f02249ab3c071/textvqa_eval.py",
        "sha256": "07136126a1279519fe51468623362b1b7a7866799201cb2968c342b2bdb09a68",
        "bytes": 8832,
    },
}


def fetch(cache, name):
    path = cache / name
    if not path.exists():
        data = urllib.request.urlopen(SOURCES[name]["url"], timeout=300).read()
        if hashlib.sha256(data).hexdigest() != SOURCES[name]["sha256"]:
            raise ValueError("Downloaded source does not match pinned hash: " + name)
        path.write_bytes(data)
    data = path.read_bytes()
    if (
        len(data) != SOURCES[name]["bytes"]
        or hashlib.sha256(data).hexdigest() != SOURCES[name]["sha256"]
    ):
        raise ValueError("Invalid cached file: " + name)
    return data


def load_classes(data, names):
    # Only the already inspected, pinned class declarations execute. Top-level
    # imports, CLI entry points and unrelated third-party classes do not execute.
    tree = ast.parse(data)
    selected = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name in names]
    assert {n.name for n in selected} == set(names)
    namespace = {"re": re, "json": json}
    exec(
        compile(ast.Module(body=selected, type_ignores=[]), "pinned-evaluator", "exec"), namespace
    )
    return namespace


def exact_loo(matches):
    # Independently derived leave-one-annotator-out consensus score for 10 votes.
    return (
        matches * min(Fraction(matches - 1, 3), Fraction(1))
        + (10 - matches) * min(Fraction(matches, 3), Fraction(1))
    ) / 10


def score(evaluator, prediction, answers):
    return evaluator._compute_answer_scores(answers).get(
        evaluator.answer_processor(prediction), 0.0
    )


def audit_ocr(raw, questions, official, historical, keep_articles, preserve_erased):
    """Check each released article token as a possible answer, not a model prediction."""
    data = json.loads(raw)
    by_image = {record["image_id"]: record["ocr_tokens"] for record in data["data"]}
    assert str(data["dataset_version"]) == "0.2"
    assert len(by_image) == len(data["data"]) == 3166
    assert set(by_image) == {q["image_id"] for q in questions}
    total = article_occurrences = unvoted = 0
    article_ids, unvoted_ids = set(), set()
    hits = []
    # Count positions within each question, not unique pictures, tokens, or model answers.
    for q in questions:
        qid, labels = q["question_id"], q["answers"]
        reference = {s.lower().strip() for s in labels}
        tokens = by_image[q["image_id"]]
        total += len(tokens)
        for pos, token in enumerate(tokens):
            word = token.lower().strip()
            if word not in {"a", "an", "the"}:
                continue
            article_ids.add(qid)
            article_occurrences += 1
            observed = score(official, token, labels)
            assert official.answer_processor(token) == ""
            assert observed == score(historical, token, labels)
            if word in reference:
                continue
            unvoted += 1
            unvoted_ids.add(qid)
            if observed > 0:
                assert score(keep_articles, token, labels) == 0
                assert score(preserve_erased, token, labels) == 0
                hits.append(
                    {
                        "question_id": qid,
                        "position_1based": pos + 1,
                        "token_lower": word,
                        "published_credit": observed,
                        "credit_in_both_controls": 0,
                    }
                )
    assert (total, article_occurrences, unvoted) == (66078, 1044, 1031)
    assert {r["question_id"] for r in hits} == {34856, 35448, 38599, 39180}
    full = [r for r in hits if r["published_credit"] == 1]
    assert {r["question_id"] for r in full} == {38599, 39180}
    assert [r["position_1based"] for r in full if r["question_id"] == 38599] == [17, 21]
    return {
        "version": "Rosetta 0.2 val",
        "unique_images": len(by_image),
        "question_token_positions": total,
        "article_positions": article_occurrences,
        "questions_with_article": len(article_ids),
        "article_positions_absent_as_whole_answers": unvoted,
        "questions_with_unvoted_article": len(unvoted_ids),
        "positive_positions": len(hits),
        "full_positions": len(full),
        "positive_questions": len({r["question_id"] for r in hits}),
        "full_questions": len({r["question_id"] for r in full}),
        "positive_controls": hits,
        "scope": "Each literal a, an or the after trimming and lowercasing. Unvoted means absent as a whole similarly trimmed lowercased reference. Uses no model predictions.",
    }


def main():
    if not __debug__:
        raise RuntimeError("Run without -O so verification is active.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    assets = {name: fetch(args.cache, name) for name in SOURCES}
    dataset = json.loads(assets["textvqa_val.json"])
    questions = dataset["data"]
    assert dataset["dataset_version"] == "0.5.1"
    assert len(questions) == 5000
    assert len({q["question_id"] for q in questions}) == 5000
    assert all(len(q["answers"]) == 10 for q in questions)
    assert all(a.strip() for q in questions for a in q["answers"])
    ns = load_classes(
        assets["m4c_evaluators.py"], ["EvalAIAnswerProcessor", "TextVQAAccuracyEvaluator"]
    )
    official = ns["TextVQAAccuracyEvaluator"]()
    old_ns = load_classes(
        assets["textvqa_eval_2019.py"], ["EvalAIAnswerProcessor", "TextVQAEvaluator"]
    )
    historical = old_ns["TextVQAEvaluator"].__new__(old_ns["TextVQAEvaluator"])
    historical.answer_processor = old_ns["EvalAIAnswerProcessor"]()

    class KeepArticles(ns["EvalAIAnswerProcessor"]):
        ARTICLES = []

    class PreserveErasedAnswer:
        def __init__(self):
            self.original = ns["EvalAIAnswerProcessor"]()

        def __call__(self, answer):
            normalized = self.original(answer)
            return normalized if normalized else answer.lower().strip()

    keep_articles = ns["TextVQAAccuracyEvaluator"]()
    keep_articles.answer_processor = KeepArticles()
    preserve_erased = ns["TextVQAAccuracyEvaluator"]()
    preserve_erased.answer_processor = PreserveErasedAnswer()

    affected = []
    exact_total = Fraction(0)
    normalization_disagreements = 0
    score_disagreements = 0
    article_rows = []
    for q in questions:
        answers = q["answers"]
        processed = [official.answer_processor(a) for a in answers]
        old_processed = [historical.answer_processor(a) for a in answers]
        normalization_disagreements += sum(a != b for a, b in zip(processed, old_processed))
        table = official._compute_answer_scores(answers)
        old_table = historical._compute_answer_scores(answers)
        score_disagreements += int(table != old_table)
        matches = processed.count("")
        expected = exact_loo(matches)
        assert abs(table.get("", 0) - float(expected)) < 1e-12
        exact_total += expected
        if matches:
            raw_articles = sum(a.lower().strip() in {"a", "an", "the"} for a in answers)
            affected.append(
                {
                    "question_id": q["question_id"],
                    "erased_reference_count": matches,
                    "article_only_reference_count": raw_articles,
                    "constant_an_score": float(expected),
                    "constant_an_keep_articles_score": score(keep_articles, "an", answers),
                    "constant_an_preserve_erased_score": score(preserve_erased, "an", answers),
                }
            )
            if raw_articles:
                article_rows.append(affected[-1])

    aggregate = {}
    for prediction in ["an", "", "a", "the", "b", "zzzxqv"]:
        entries = [{"pred_answer": prediction, "gt_answers": q["answers"]} for q in questions]
        # Call the published aggregate method on the complete released split.
        observed = official.eval_pred_list(entries)
        if prediction in ["an", "", "a", "the"]:
            assert abs(observed - float(exact_total / 5000)) < 1e-12
        aggregate[prediction] = {"accuracy_percent": round(100 * observed, 12)}

    examples = []
    selected = {
        38599: ["a", "AN", "m", "b"],
        39180: ["a", "the", "b"],
        34820: ["a", "the", "an", "", "b"],
        39028: ["the", "a", "an", "", "b"],
        34602: ["dakota", "zzzxqv"],
    }
    by_id = {q["question_id"]: q for q in questions}
    for qid, predictions in selected.items():
        answers = by_id[qid]["answers"]
        examples.append(
            {
                "question_id": qid,
                "raw_reference_counts": dict(
                    sorted(Counter(a.lower().strip() for a in answers).items())
                ),
                "prediction_scores": [
                    {
                        "prediction": prediction,
                        "published": score(official, prediction, answers),
                        "keep_articles": score(keep_articles, prediction, answers),
                        "preserve_erased": score(preserve_erased, prediction, answers),
                    }
                    for prediction in predictions
                ],
            }
        )

    output = {
        "audit": "textvqa-erased-answers",
        "released_ocr_candidates": audit_ocr(
            assets["rosetta.json"], questions, official, historical, keep_articles, preserve_erased
        ),
        "paper": "https://arxiv.org/abs/1904.08920v2",
        "sources": SOURCES,
        "method": "Run hash-pinned public normalization and score classes over all released validation annotations; independent rational leave-one-out cross-check; two local diagnostic ablations.",
        "questions": len(questions),
        "references": 50000,
        "raw_empty_references": sum(not a.strip() for q in questions for a in q["answers"]),
        "raw_an_references": sum(
            a.lower().strip() == "an" for q in questions for a in q["answers"]
        ),
        "constant_an": {
            "positive_questions": len(affected),
            "full_credit_questions": sum(row["constant_an_score"] == 1 for row in affected),
            "total_credit_exact": str(exact_total),
            "accuracy_percent_exact": str(100 * exact_total / 5000),
            "score_histogram": dict(
                sorted(Counter(str(row["constant_an_score"]) for row in affected).items())
            ),
            "article_only_affected_questions": len(article_rows),
            "article_only_full_credit_questions": sum(
                row["constant_an_score"] == 1 for row in article_rows
            ),
            "punctuation_only_affected_questions": sum(
                row["article_only_reference_count"] == 0 for row in affected
            ),
            "keep_articles_positive_questions": sum(
                row["constant_an_keep_articles_score"] > 0 for row in affected
            ),
            "preserve_erased_positive_questions": sum(
                row["constant_an_preserve_erased_score"] > 0 for row in affected
            ),
        },
        "historical_2019_vs_pinned_mmf": {
            "reference_normalization_disagreements": normalization_disagreements,
            "per_question_score_table_disagreements": score_disagreements,
            "independence": "Both implementations share the same project lineage; agreement is a historical stability control, not independent scientific replication.",
        },
        "constant_predictions": aggregate,
        "all_positive_rows": affected,
        "selected_controls": examples,
        "limits": [
            "No images were fetched or inspected; semantic examples rely on released question wording and unanimous labels.",
            "Predictions are investigator-chosen controls, not model generations.",
            "No live EvalAI submission, model run, ranking correction or claimed historical-score change.",
            "The two ablations are diagnostic counterfactuals, not official replacement metrics.",
        ],
        "licenses": {
            "original_program_and_documentation": "MITNC-1.0",
            "original_aggregate_results": "CC BY 4.0",
            "third_party_assets": "Not redistributed; upstream terms remain applicable.",
        },
        "ai": {
            "tool": "OpenAI Codex",
            "model": "GPT-6 and gpt-6.1-sol",
            "role": "Investigation, program, execution, analysis and draft.",
        },
    }
    assert len(affected) == 27 and output["constant_an"]["full_credit_questions"] == 13
    assert exact_total == Fraction(89, 5)
    assert output["raw_an_references"] == 0
    assert normalization_disagreements == 0 and score_disagreements == 0
    assert output["constant_an"]["preserve_erased_positive_questions"] == 0
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "questions": 5000,
                "positive": 27,
                "full_credit": 13,
                "constant_an_accuracy_percent": float(100 * exact_total / 5000),
                "historical_disagreements": score_disagreements,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
