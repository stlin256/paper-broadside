#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
audit_squad_v11.py — SQuAD v1.1 official dev set full (non-sampling) statistical audit.

Stdlib only. Usage:
    python3 audit_squad_v11.py [path_to_dev_v1.1.json] [--out stats_v11.json]

Traversal: data -> paragraphs -> qas -> answers, over the ENTIRE file (no sampling).
"""
import json
import re
import string
import sys
import os
import hashlib

DECIMAL_RE = re.compile(r"^\d+\.\d+$")                 # (a) pure decimal number
THOUSANDS_RE = re.compile(r"^\d{1,3}(,\d{3})+$")       # (b) thousands-comma number
TRAILING_DOT_RE = re.compile(r"^\d+\.\d+\.$")          # e.g. "99.4." probe only
PUNCT = set(string.punctuation)


def normalize_answer(s):
    """Stdlib reimplementation of official normalize_answer (validated identical
    to allenai/bi-att-flow squad/evaluate-v1.1.py on probe inputs)."""
    s = s.lower()
    s = ''.join(ch for ch in s if ch not in PUNCT)
    s = re.sub(r'\b(a|an|the)\b', ' ', s)
    return ' '.join(s.split())


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "dev-v1.1.json"
    out_path = "stats_v11.json"
    if "--out" in sys.argv:
        out_path = sys.argv[sys.argv.index("--out") + 1]

    raw = open(path, "rb").read()
    sha256 = hashlib.sha256(raw).hexdigest()
    size_bytes = len(raw)
    doc = json.loads(raw.decode("utf-8"))

    stats = {
        "file": path,  # 记录传入路径（建议相对路径，避免本机绝对路径）
        "file_size_bytes": size_bytes,
        "file_sha256": sha256,
        "version": doc.get("version"),
        "top_level_keys": list(doc.keys()),
    }

    n_articles = 0
    n_paragraphs = 0
    n_questions = 0
    n_answers = 0

    n_ans_with_punct = 0
    qids_with_punct = set()

    n_decimal = 0
    qids_decimal = set()
    decimal_qas = []  # full list: {id, answers}

    n_thousands = 0
    qids_thousands = set()

    n_other_punct = 0

    trailing_dot_examples = []

    # gold 归一化碰撞统计（每题：去重 gold 集合 vs 归一化后去重集合）
    n_collision = 0          # len(set(norm)) < len(set(raw)) 的题数
    n_collision_numeric = 0  # 其中至少一条 gold 含数字的题数

    for article in doc["data"]:
        n_articles += 1
        for para in article["paragraphs"]:
            n_paragraphs += 1
            for qa in para["qas"]:
                n_questions += 1
                ans_texts = [a["text"] for a in qa["answers"]]
                raw_set = set(ans_texts)
                norm_set = set(normalize_answer(t) for t in raw_set)
                if len(norm_set) < len(raw_set):
                    n_collision += 1
                    if any(re.search(r"\d", t) for t in raw_set):
                        n_collision_numeric += 1
                qa_has_punct = False
                qa_decimal_texts = []
                for a in qa["answers"]:
                    text = a["text"]
                    n_answers += 1
                    if PUNCT.intersection(text):
                        n_ans_with_punct += 1
                        qa_has_punct = True
                        s = text.strip()
                        if DECIMAL_RE.match(s):
                            n_decimal += 1
                            qids_decimal.add(qa["id"])
                            qa_decimal_texts.append(text)
                        elif THOUSANDS_RE.match(s):
                            n_thousands += 1
                            qids_thousands.add(qa["id"])
                        else:
                            n_other_punct += 1
                    if TRAILING_DOT_RE.match(text.strip()):
                        trailing_dot_examples.append(
                            {"id": qa["id"], "text": text})
                if qa_has_punct:
                    qids_with_punct.add(qa["id"])
                if qa_decimal_texts:
                    decimal_qas.append({"id": qa["id"],
                                        "answers": qa_decimal_texts})

    consistency_ok = (n_decimal + n_thousands + n_other_punct
                      == n_ans_with_punct)

    pct_answers = round(100.0 * n_decimal / n_answers, 3) if n_answers else 0.0
    pct_questions = round(100.0 * len(qids_decimal) / n_questions, 3) if n_questions else 0.0
    # Max EM (per-question) shift if all decimal-gold questions flip EM 0->1:
    em_max_shift_pp = pct_questions

    stats.update({
        "counts": {
            "articles": n_articles,
            "paragraphs": n_paragraphs,
            "questions": n_questions,
            "answers": n_answers,
        },
        "punct_any": {
            "answers_with_ascii_punct": n_ans_with_punct,
            "questions_involved": len(qids_with_punct),
        },
        "mutually_exclusive_split": {
            "rules": {
                "a_decimal": r"strip(text) matches ^\d+\.\d+$ (exactly one dot, digits both sides)",
                "b_thousands": r"strip(text) matches ^\d{1,3}(,\d{3})+$",
                "c_other": "contains a string.punctuation char but matches neither a nor b",
                "order": "a is tested first; b only if not a; c otherwise",
            },
            "a_decimal_answers": n_decimal,
            "a_decimal_questions": len(qids_decimal),
            "b_thousands_answers": n_thousands,
            "b_thousands_questions": len(qids_thousands),
            "c_other_answers": n_other_punct,
            "sum_a_b_c": n_decimal + n_thousands + n_other_punct,
            "equals_punct_any": consistency_ok,
        },
        "impact_upper_bound": {
            "decimal_answers_pct_of_all_answers": pct_answers,
            "decimal_questions_pct_of_all_questions": pct_questions,
            "em_max_shift_percentage_points_if_all_flip_to_em1": em_max_shift_pp,
        },
        "decimal_gold_questions": decimal_qas,
        "decimal_gold_questions_total": len(decimal_qas),
        "gold_normalization_collision": {
            "definition": "per question: len(set(normalize_answer(g) for g in set(golds))) < len(set(golds))",
            "questions": n_collision,
            "pct_of_all_questions": round(100.0 * n_collision / n_questions, 3),
            "questions_with_any_digit_gold": n_collision_numeric,
        },
        "trailing_dot_probe": {
            "pattern": r"^\d+\.\d+\.$ e.g. '99.4.'",
            "count": len(trailing_dot_examples),
            "examples": trailing_dot_examples[:3],
        },
    })

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)

    print(json.dumps({k: v for k, v in stats.items()
                      if k != "decimal_gold_questions"},
                     ensure_ascii=False, indent=2))
    print("decimal_gold_questions_total:", len(decimal_qas))
    print("written to:", os.path.abspath(out_path))


if __name__ == "__main__":
    main()
