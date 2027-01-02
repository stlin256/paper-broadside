#!/usr/bin/env python3
"""Test BERT4Rec's original evaluation hook on complete MovieLens-1M and Beauty histories.
Only derived statistics are written. No TensorFlow training, private records or pickle inputs.
Original audit program: MITNC-1.0. Original aggregate results: CC BY 4.0.
"""

import argparse
import ast
from collections import Counter, defaultdict
import contextlib
import hashlib
import io
import json
from pathlib import Path
import random
import sys
import re
from types import SimpleNamespace
import urllib.request
import numpy as np

SOURCES = {
    "README.md": {
        "url": "https://raw.githubusercontent.com/FeiSun/BERT4Rec/615eaf2004abecda487a38d5b0c72f3dcfcae5b3/README.md",
        "sha256": "9799414b4b8f5c6d22ecf921116b9a472891ff6d8776141843eef32103ff6ca8",
        "bytes": 2556,
    },
    "run.py": {
        "url": "https://raw.githubusercontent.com/FeiSun/BERT4Rec/615eaf2004abecda487a38d5b0c72f3dcfcae5b3/run.py",
        "sha256": "9cf460899861e74dc8fe2bec095f6d6e39393303cb50ab7eb438ac5e595e07aa",
        "bytes": 23163,
    },
    "gen_data_fin.py": {
        "url": "https://raw.githubusercontent.com/FeiSun/BERT4Rec/615eaf2004abecda487a38d5b0c72f3dcfcae5b3/gen_data_fin.py",
        "sha256": "75d06213c90e40b75f454e563e818e0a691a58e5eb8f949aea397b502a0a148c",
        "bytes": 20311,
    },
    "vocab.py": {
        "url": "https://raw.githubusercontent.com/FeiSun/BERT4Rec/615eaf2004abecda487a38d5b0c72f3dcfcae5b3/vocab.py",
        "sha256": "52205ee7dbc05d01304754e1096163b0f4f349a389a21110c5dd151dbe8c258c",
        "bytes": 2271,
    },
    "util.py": {
        "url": "https://raw.githubusercontent.com/FeiSun/BERT4Rec/615eaf2004abecda487a38d5b0c72f3dcfcae5b3/util.py",
        "sha256": "a4cbcc3ce5aa03c86afc9da4394ed1b107ac3369471cfbb2de5df92286de52dd",
        "bytes": 1031,
    },
    "run_ml-1m.sh": {
        "url": "https://raw.githubusercontent.com/FeiSun/BERT4Rec/615eaf2004abecda487a38d5b0c72f3dcfcae5b3/run_ml-1m.sh",
        "sha256": "e1b7733dbe7edd170a33331768ffac3ceca9df8719217585acae3d17dc436723",
        "bytes": 1520,
    },
    "run_beauty.sh": {
        "url": "https://raw.githubusercontent.com/FeiSun/BERT4Rec/615eaf2004abecda487a38d5b0c72f3dcfcae5b3/run_beauty.sh",
        "sha256": "ea6e9ab96321a6eb2334af3d59c488b0cbffcd7bf41317e52ae9301e4c42aee2",
        "bytes": 1520,
    },
    "ml-1m.txt": {
        "url": "https://raw.githubusercontent.com/FeiSun/BERT4Rec/615eaf2004abecda487a38d5b0c72f3dcfcae5b3/data/ml-1m.txt",
        "sha256": "b725f3acb3986fe3130bffd1e77a74d182a1f51799567a236dbd60270f95b0a2",
        "bytes": 9053831,
    },
    "beauty.txt": {
        "url": "https://raw.githubusercontent.com/FeiSun/BERT4Rec/615eaf2004abecda487a38d5b0c72f3dcfcae5b3/data/beauty.txt",
        "sha256": "f480b7a7403852342ffd8f9809bb30697dd669be31813d0e204b698fec86ef49",
        "bytes": 3912093,
    },
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fetch(root, name):
    meta = SOURCES[name]
    p = root / name
    if p.exists():
        raw = p.read_bytes()
    else:
        with urllib.request.urlopen(meta["url"], timeout=360) as r:
            raw = r.read(meta["bytes"] + 1)
    if len(raw) != meta["bytes"] or sha(raw) != meta["sha256"]:
        raise ValueError("Unexpected source bytes: " + name)
    if not p.exists():
        p.parent.mkdir(exist_ok=True, parents=True)
        with p.open("xb") as w:
            w.write(raw)
    return p


def prepare():
    if not __debug__:
        raise RuntimeError("Run without -O to keep all checks enabled.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    opts = parser.parse_args()
    opts.cache.mkdir(exist_ok=True, parents=True)
    return {name: fetch(opts.cache, name) for name in SOURCES}, opts.out


def pick(nodes, name):
    matches = [n for n in nodes if getattr(n, "name", None) == name]
    if len(matches) != 1:
        raise ValueError("Missing or ambiguous definition: " + name)
    return matches[0]


def run_nodes(nodes, ns, filename):
    module = ast.Module(body=nodes, type_ignores=[])
    exec(compile(ast.fix_missing_locations(module), filename, "exec"), ns)


def save(output, report):
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )


def selected_files(paths):
    # Only the inspected, hash-checked functions are run. The Python 2-only
    # training path, TensorFlow boilerplate and file serialization do not run.
    ns = {"Counter": Counter, "defaultdict": defaultdict, "np": np}
    for filename, names in {
        "util.py": ["data_partition"],
        "vocab.py": ["convert_by_vocab", "FreqVocab"],
        "gen_data_fin.py": [
            "TrainingInstance",
            "create_training_instances",
            "create_instances_from_document_test",
            "create_masked_lm_predictions_force_last",
        ],
    }.items():
        raw = paths[filename].read_bytes()
        if filename == "gen_data_fin.py":
            # Its Python 2 CLI contains a bare print statement on L512.
            # All selected test-building definitions precede that CLI.
            raw = raw.split(b"\ndef main():", 1)[0]
        body = ast.parse(raw).body
        run_nodes([pick(body, name) for name in names], ns, filename)
    return ns


def hook(paths, history, vocab, n_pred, eager):
    # In-memory stand-ins supply the already constructed vocabulary and histories
    # at the two deserialization sites. No disk pickle is opened or deserialized.
    placeholders = {"history": history, "vocabulary": vocab}
    flags = SimpleNamespace(
        user_history_filename="history",
        vocab_filename="vocabulary",
        max_predictions_per_seq=n_pred,
        use_pop_random=True,
    )
    tf = SimpleNamespace(
        train=SimpleNamespace(SessionRunHook=object),
        logging=SimpleNamespace(info=lambda *args: None),
    )
    ns = {
        "np": np,
        "tf": tf,
        "sys": sys,
        "FLAGS": flags,
        "open": lambda name, mode: io.StringIO(name),
        "pickle": SimpleNamespace(load=lambda f: placeholders[f.getvalue()]),
    }
    # Diagnostic only: consume the otherwise discarded iterator, keeping the
    # original method bodies and the rest of the process unchanged.
    if eager:
        ns["map"] = lambda fn, xs: list(map(fn, xs))
    run = paths["run.py"].read_text()
    assert 'flags.DEFINE_bool("use_pop_random", True' in run
    assert "map(lambda x: rated.add(x)," in run
    run_nodes([pick(ast.parse(run).body, "EvalHooks")], ns, "run.py")
    h = ns["EvalHooks"]()
    h.begin()
    return h


class Monitor(np.ndarray):
    """Record advanced indexing of the score vector without altering its return value."""

    seen = []

    def __getitem__(self, key):
        if isinstance(key, list):
            self.seen.append([int(x) for x in key])
        return super().__getitem__(key)


def replay(paths, instances, vocab, history, counts, width, n_pred, batch_size, eager):
    # An investigator-supplied popularity-only diagnostic, not a trained network.
    # Rank by pre-test interaction count, breaking ties by the anonymous item code.
    n = len(vocab.token_to_ids) + 1
    weight = np.full(n, -1.0, dtype=np.float64)
    for token, count in counts.items():
        weight[vocab.token_to_ids[token]] = count + 1 / (1 + int(token.split("_")[1]))
    for token in vocab.counter:
        if token not in counts:
            weight[vocab.token_to_ids[token]] = 1 / (1 + int(token.split("_")[1]))
    scores = np.log(np.maximum(weight, 0) + 1)
    scores -= np.log(np.exp(scores).sum())
    score_input = scores.view(Monitor)
    h = hook(paths, history, vocab, n_pred, eager)
    totals = Counter()
    max_overlap = 0
    smallest_example = None
    checksum = hashlib.sha256()
    hits = []
    for start in range(0, len(instances), batch_size):
        part = instances[start : start + batch_size]
        inputs = np.zeros((len(part), width), dtype=np.int32)
        labels = np.zeros((len(part), n_pred), dtype=np.int32)
        users = np.array([r.info for r in part], dtype=np.int32)
        for i, row in enumerate(part):
            ids = vocab.convert_tokens_to_ids(row.tokens)
            inputs[i, : len(ids)] = ids
            labels[i, 0] = vocab.convert_tokens_to_ids(row.masked_lm_labels)[0]
        probs = np.broadcast_to(score_input, (len(part) * n_pred, n), subok=True)
        Monitor.seen.clear()
        h.after_run(None, SimpleNamespace(results=(probs, inputs, labels, users)))
        assert len(Monitor.seen) == len(part)
        for i, record in enumerate(Monitor.seen):
            target, *neg = record
            hist = history["user_" + str(int(users[i, 0]))][0]
            assert target == hist[-1] and target not in neg
            assert len(neg) == len(set(neg)) == 100
            expected = hist[-width:-1]
            assert inputs[i, : len(expected)].tolist() == expected
            assert int(inputs[i, len(expected)]) == vocab.token_to_ids["[MASK]"]
            assert set(neg).isdisjoint(expected)
            assert set(neg).issubset(vocab.id_to_tokens)
            assert 0 not in neg and vocab.token_to_ids["[MASK]"] not in neg
            prefix = hist[:-width]
            overlap = len(set(neg).intersection(hist[:-1]))
            assert overlap == len(set(neg).intersection(prefix))
            totals["prior_interactions"] += len(hist) - 1
            totals["users_with_truncated_history"] += int(bool(prefix))
            totals["users_with_no_truncation"] += int(not prefix)
            totals["truncated_prefix_interactions"] += len(prefix)
            totals["known_negatives"] += overlap
            totals["users_affected"] += int(overlap > 0)
            totals["short_affected"] += int(not prefix and overlap > 0)
            max_overlap = max(max_overlap, overlap)
            if overlap and (
                smallest_example is None or len(hist) < smallest_example["total_items"]
            ):
                smallest_example = {
                    "total_items": len(hist),
                    "items_outside_input": len(prefix),
                    "sampled_from_earlier_history": overlap,
                }
            checksum.update(np.asarray(record, dtype="<i4").tobytes())
            rank = int((scores[neg] > scores[target]).sum()) + 1
            hits.append(rank <= 10)
    assert len(hits) == h.valid_user == len(history)
    assert int(h.hit_10) == sum(hits)
    assert totals["short_affected"] == 0
    return {
        **dict(totals),
        "users": len(history),
        "negatives": len(history) * 100,
        "max_previously_seen_negatives_per_user": max_overlap,
        "smallest_affected_history": smallest_example,
        "aggregate_candidate_order_sha256": checksum.hexdigest(),
        "popularity_probe_hits_at_10": sum(hits),
    }, hits


def analyze(name, paths, ns):
    # Use the actual reader and the release's exact length settings.
    cmd = paths["run_" + name + ".sh"].read_text()

    def flag(k):
        return int(re.search("^" + k + "=([0-9]+)", cmd, re.MULTILINE).group(1))

    width, n_pred, batch_size = [
        flag(k) for k in ("max_seq_length", "max_predictions_per_seq", "batch_size")
    ]
    assert "--user_history_filename" in cmd and "--vocab_filename" in cmd
    tr, va, te, _, _ = ns["data_partition"](str(paths[name + ".txt"]))
    # Reproduce the paper code's evaluation inputs without generating training batches.
    assert all(len(va[u]) == len(te[u]) == 1 for u in tr)
    all_items = {"user_" + str(u): ["item_" + str(i) for i in (tr[u] + va[u] + te[u])] for u in tr}
    vocab = ns["FreqVocab"](all_items)
    history = {u: [vocab.convert_tokens_to_ids(seq)] for u, seq in all_items.items()}
    counts = Counter(x for seq in all_items.values() for x in seq[:-1])
    instances = ns["create_training_instances"](
        all_items,
        width,
        1,
        0.0,
        0.0,
        n_pred,
        random.Random(12345),
        vocab,
        1.0,
        -1.0,
        1,
        force_last=True,
    )
    assert len(instances) == len(history) == len({r.info[0] for r in instances})
    variants = {}
    for order in ("test_function_with_fresh_rng", "ascending_user_control"):
        if order == "ascending_user_control":
            instances.sort(key=lambda r: r.info[0])
        args = (paths, instances, vocab, history, counts, width, n_pred, batch_size)
        base, hit = replay(*args, eager=False)
        consumed, fixed = replay(*args, eager=True)
        assert base["users_affected"] > 0 and consumed["known_negatives"] == 0
        variants[order] = {
            "python3_original": base,
            "consume_iterator_control": consumed,
            "popularity_probe_hit_status_changes": sum(x != y for x, y in zip(hit, fixed)),
        }
    return {
        "input_window": width,
        "pre_mask_history_capacity": width - 1,
        "items": len(vocab.counter),
        "sequences": len(history),
        "interactions": sum(vocab.counter.values()),
        "batch_size": batch_size,
        "results": variants,
    }


def main():
    paths, out = prepare()
    ns = selected_files(paths)
    with contextlib.redirect_stdout(io.StringIO()):
        reports = {name: analyze(name, paths, ns) for name in ["ml-1m", "beauty"]}
    report = {
        "paper": "https://arxiv.org/abs/1904.06690v2",
        "page": 6,
        "repo_revision": "615eaf2004abecda487a38d5b0c72f3dcfcae5b3",
        "inputs": SOURCES,
        "scope": "Released Python 3 evaluation hook on both full histories. No claim about the original paper's interpreter or result tables.",
        "procedure": "Original data_partition, FreqVocab, force_last test builder, EvalHooks.begin and EvalHooks.after_run. In-memory deserialization and tensor adapters. The pre-test prefix includes the penultimate interaction, as in the release.",
        "order": "The test builder uses a fresh Random(12345), not a generator advanced by training. Second pass sorts the same tests by anonymous numeric key. The hook seeds NumPy to 12345 on each pass.",
        "control": "Consume the original map iterator completely. This isolates eager evaluation, without running Python 2 or modeling its other differences.",
        "popularity_probe": "Rank by corpus interaction counts excluding each user's last item, with lower item code breaking ties. This illustrative diagnostic is independent of the BERT model. Removal can also shift the RNG stream for subsequent users.",
        "checks": "Every test target and full visible suffix match the raw records. No sampled list includes a target, a duplicate negative, a visible earlier item or padding.",
        "reports": reports,
        "all_assertions_passed": True,
        "rights": "Only original aggregate counts and hashes. No identifiers, sequences, model files or upstream implementation included.",
    }
    save(out, report)
    print(
        json.dumps(
            {
                k: v["results"]["test_function_with_fresh_rng"]["python3_original"]
                for k, v in reports.items()
            }
        )
    )


if __name__ == "__main__":
    main()
