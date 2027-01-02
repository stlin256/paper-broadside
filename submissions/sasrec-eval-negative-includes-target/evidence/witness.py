#!/usr/bin/env python3
"""Standard-library AST witness for kang205/SASRec util.py evaluate & evaluate_valid."""
import argparse
import ast
import copy
import hashlib
import json
import math
import pathlib
import sys
import urllib.request

PINNED_COMMIT = "e3738967fddab206d6eeb4fda433e7a7034dd8b1"
RAW_URL = f"https://raw.githubusercontent.com/kang205/SASRec/{PINNED_COMMIT}/util.py"
EXPECTED_SHA256 = "60d6ad4e4e15986539895b2c9f97b83d0e88afdfdcb20e2bf08302bf13c8be51"


class _StubArray(list):
    def __init__(self, values, reverse_ties=False):
        super().__init__(values)
        self.reverse_ties = reverse_ties

    def argsort(self):
        # The second sort inverts a permutation with no ties.
        sign = -1 if self.reverse_ties else 1
        return _StubArray(sorted(range(len(self)), key=lambda i: (self[i], sign * i)))


class _StubRandom:
    def __init__(self, stream):
        self._stream = list(stream)
        self._idx = 0
        self.draws = []

    def randint(self, low, high):
        if self._idx >= len(self._stream):
            raise RuntimeError("Deterministic randint stream exhausted")
        val = self._stream[self._idx]
        self._idx += 1
        assert low <= val < high, f"draw {val} out of [{low}, {high})"
        self.draws.append(val)
        return val


class _StubNumpy:
    int32 = int

    def __init__(self, stream):
        self.random = _StubRandom(stream)

    def zeros(self, shape, dtype=int):
        return [0] * shape[0]

    def log2(self, x):
        return math.log2(x)


class _StubArgs:
    def __init__(self, maxlen=5):
        self.maxlen = maxlen


class _StubModel:
    def __init__(self, score_map, reverse_ties):
        self.reverse_ties = reverse_ties
        self.score_map = score_map
        self.calls = []

    def predict(self, sess, users, seqs, item_idx):
        self.calls.append({"u": users[0], "seq": list(seqs[0]), "item_idx": list(item_idx)})
        scores = [self.score_map.get(item, 0.0) for item in item_idx]
        return _NegMatrix([scores], self.reverse_ties)


class _NegMatrix(_StubArray):
    def __neg__(self):
        return [_StubArray([-x for x in row], self.reverse_ties) for row in self]


def load_raw_source(upstream_path):
    if upstream_path:
        raw = pathlib.Path(upstream_path).read_bytes()
    else:
        with urllib.request.urlopen(RAW_URL, timeout=30) as resp:
            raw = resp.read()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != EXPECTED_SHA256:
        raise SystemExit(f"SHA-256 mismatch: got {digest}, expected {EXPECTED_SHA256}")
    return raw.decode("utf-8"), digest


def load_upstream_functions(source_text, np_stub):
    """Normalize only the two Python 2 progress-dot print statements (lines 82 and 127)."""
    lines = source_text.splitlines(keepends=True)
    normalized_lines = []
    changed_lines = []
    for lineno, line in enumerate(lines, start=1):
        if line.strip() == "print '.',":
            indent = line[: len(line) - len(line.lstrip())]
            normalized_lines.append(f"{indent}pass\n")
            changed_lines.append(lineno)
        else:
            normalized_lines.append(line)
    assert changed_lines == [82, 127], f"Unexpected Python 2 normalization lines: {changed_lines}"
    tree = ast.parse("".join(normalized_lines))
    funcs = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
    assert "evaluate" in funcs and "evaluate_valid" in funcs
    mod = ast.Module(body=[funcs["evaluate"], funcs["evaluate_valid"]], type_ignores=[])
    ast.fix_missing_locations(mod)
    ns = {
        "sys": sys,
        "copy": copy,
        "random": None,
        "np": np_stub,
        "xrange": range,
    }
    exec(compile(mod, "util.py", "exec"), ns)
    return ns["evaluate"], ns["evaluate_valid"], changed_lines


def run_case(source_text, fn_name, draw_stream, score_map, train_items=(1, 2), valid_item=3, test_item=4, itemnum=105, reverse_ties=False):
    np_stub = _StubNumpy(draw_stream)
    evaluate_fn, evaluate_valid_fn, changed_lines = load_upstream_functions(source_text, np_stub)
    dataset = [{1: list(train_items)}, {1: [valid_item]}, {1: [test_item]}, 1, itemnum]
    model = _StubModel(score_map, reverse_ties)
    fn = evaluate_fn if fn_name == "evaluate" else evaluate_valid_fn
    ndcg, ht = fn(model, dataset, _StubArgs(maxlen=5), None)
    call = model.calls[0]
    negatives = call["item_idx"][1:]
    return {
        "function": fn_name,
        "tie_order": "higher index first" if reverse_ties else "lower index first",
        "strictly_higher": sum(score_map[i] > score_map[call["item_idx"][0]] for i in negatives),
        "py2_print_lines_normalized": changed_lines,
        "seq": call["seq"],
        "target_item": call["item_idx"][0],
        "negative_count": len(negatives),
        "unique_negative_count": len(set(negatives)),
        "unique_candidate_count": len(set(call["item_idx"])),
        "target_in_negatives": call["item_idx"][0] in negatives,
        "valid_in_negatives": valid_item in negatives,
        "test_in_negatives": test_item in negatives,
        "train_in_negatives": any(x in negatives for x in train_items),
        "duplicate_negative_count": len(negatives) - len(set(negatives)),
        "ndcg_at_10": round(ndcg, 6),
        "ht_at_10": round(ht, 6),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream", default="", help="Local path to pinned kang205/SASRec util.py")
    args = parser.parse_args()
    source_text, digest = load_raw_source(args.upstream)

    # 10 negatives (5..14) score 20.0 > target(4)=10.0 > remaining negatives (15..104)=1.0
    # valid item 3 (present in seq during test) scores 25.0; test item 4 scores 10.0
    scores_10_beaters = {3: 25.0, 4: 10.0}
    for i in range(5, 15):
        scores_10_beaters[i] = 20.0
    for i in range(15, 106):
        scores_10_beaters[i] = 1.0

    # 9 beaters (5..13) score 20.0 > target(4)=10.0; valid item 3 scores 25.0
    scores_9_beaters = dict(scores_10_beaters)
    scores_9_beaters[14] = 1.0

    clean_100 = list(range(5, 105))
    train_rejected_then_clean = [1, 2] + clean_100
    target_sampled_as_neg = [4] + list(range(6, 105))
    valid_sampled_as_neg = [3] + list(range(5, 104))
    dup_neg_stream = [5, 5] + list(range(6, 104))

    # For evaluate_valid: target is valid_item=3 (score 10.0), 10 beaters 5..14 (score 20.0)
    val_scores = {3: 10.0, 4: 25.0}
    for i in range(5, 15):
        val_scores[i] = 20.0
    for i in range(15, 106):
        val_scores[i] = 1.0
    val_target_as_neg = [3] + list(range(6, 105))
    val_test_as_neg = [4] + list(range(5, 104))

    cases = {
        "control_clean_100_negatives": run_case(source_text, "evaluate", clean_100, scores_10_beaters),
        "control_train_items_are_rejected": run_case(source_text, "evaluate", train_rejected_then_clean, scores_10_beaters),
        "counterexample_evaluate_target_sampled_as_negative": run_case(source_text, "evaluate", target_sampled_as_neg, scores_10_beaters),
        "counterexample_evaluate_valid_in_seq_sampled_as_negative": run_case(source_text, "evaluate", valid_sampled_as_neg, scores_9_beaters),
        "counterexample_evaluate_duplicate_negative": run_case(source_text, "evaluate", dup_neg_stream, scores_10_beaters),
        "counterexample_evaluate_valid_target_sampled_as_negative": run_case(source_text, "evaluate_valid", val_target_as_neg, val_scores),
        "counterexample_evaluate_valid_test_item_sampled_as_negative": run_case(source_text, "evaluate_valid", val_test_as_neg, val_scores),
    }

    cases["clean_nine_higher"] = run_case(source_text, "evaluate", clean_100, scores_9_beaters)
    assert cases["clean_nine_higher"]["ht_at_10"] == 1
    for fn, draws, scores in [
        ("evaluate", target_sampled_as_neg, scores_10_beaters),
        ("evaluate_valid", val_target_as_neg, val_scores),
    ]:
        key = f"counterexample_{fn}_target_sampled_as_negative"
        first = cases[key]
        last = cases[key + "_copy_first"] = run_case(
            source_text, fn, draws, scores, reverse_ties=True
        )
        for row in (first, last):
            assert row["strictly_higher"] == 9 and row["target_in_negatives"]
            assert row["unique_candidate_count"] == 100
        assert (first["ht_at_10"], first["ndcg_at_10"]) == (1, 0.289065)
        assert (last["ht_at_10"], last["ndcg_at_10"]) == (0, 0)

    # Assertions verifying exact claims
    assert cases["control_clean_100_negatives"]["unique_candidate_count"] == 101
    assert cases["control_clean_100_negatives"]["ht_at_10"] == 0.0
    assert cases["control_train_items_are_rejected"]["train_in_negatives"] is False
    assert cases["counterexample_evaluate_target_sampled_as_negative"]["target_in_negatives"] is True
    assert cases["counterexample_evaluate_target_sampled_as_negative"]["unique_candidate_count"] == 100
    assert cases["counterexample_evaluate_target_sampled_as_negative"]["ht_at_10"] == 1.0
    assert cases["counterexample_evaluate_valid_in_seq_sampled_as_negative"]["valid_in_negatives"] is True
    assert 3 in cases["counterexample_evaluate_valid_in_seq_sampled_as_negative"]["seq"]
    assert cases["counterexample_evaluate_valid_in_seq_sampled_as_negative"]["ht_at_10"] == 0.0
    assert cases["counterexample_evaluate_duplicate_negative"]["duplicate_negative_count"] == 1
    assert cases["counterexample_evaluate_valid_target_sampled_as_negative"]["target_in_negatives"] is True
    assert cases["counterexample_evaluate_valid_target_sampled_as_negative"]["ht_at_10"] == 1.0
    assert cases["counterexample_evaluate_valid_test_item_sampled_as_negative"]["test_in_negatives"] is True

    # Analytical collision rate for Table II MovieLens-1M (3,416 items, avg 165.5 actions -> ~3,250 unrated)
    unrated = 3250
    p_target_or_valid = 1.0 - (1.0 - 2.0 / unrated) ** 100
    p_target_only = 1.0 - (1.0 - 1.0 / unrated) ** 100
    p_no_dup = 1.0
    for k in range(100):
        p_no_dup *= (unrated - k) / unrated
    p_dup = 1.0 - p_no_dup

    out = {
        "pinned_commit": PINNED_COMMIT,
        "upstream_url": RAW_URL,
        "upstream_sha256": digest,
        "cases": cases,
        "analytical_ml1m_3250_unrated": {
            "p_target_in_100_draws": round(p_target_only, 6),
            "p_target_or_valid_in_100_draws": round(p_target_or_valid, 6),
            "p_any_duplicate_negative": round(p_dup, 6),
        },
        "all_assertions_passed": True,
    }
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
