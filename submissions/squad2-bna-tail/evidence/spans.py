"""Reconstruct BNA's archived post-processing. Use via audit.py run --full.

Inputs have already been pinned by length and SHA-256 in audit.py.
Only read primitive numbers, strings and containers from the compressed log.
Never call pickle.load or import the TensorFlow training modules.
"""
import ast
import csv
import gzip
import json
import pickletools

import numpy as np


def read_numbers(path):
    """Decode only the data opcodes present in this one protocol-3 file."""
    stack, mark = [], object()
    with gzip.open(path, "rb") as f:
        for opcode, value, pos in pickletools.genops(f):
            name = opcode.name
            if name in ("BINPUT", "LONG_BINPUT", "PROTO"):
                continue  # no object references are accepted
            if name in ("BINFLOAT", "BININT1", "BININT2", "BINUNICODE"):
                stack.append(value)
            elif name == "MARK":
                stack.append(mark)
            elif name == "EMPTY_LIST":
                stack.append([])
            elif name == "EMPTY_DICT":
                stack.append({})
            elif name == "APPEND":
                item = stack.pop()
                stack[-1].append(item)
            elif name in ("APPENDS", "SETITEMS", "TUPLE"):
                items = []
                while stack[-1] is not mark:
                    items.append(stack.pop())
                stack.pop()
                items.reverse()
                if name == "APPENDS":
                    stack[-1].extend(items)
                elif name == "SETITEMS":
                    stack[-1].update(zip(items[::2], items[1::2], strict=True))
                else:
                    stack.append(tuple(items))
            elif name == "STOP":
                if len(stack) == 1 and not f.read(1):
                    return stack[0]
                raise ValueError("Unexpected trailing data")
            else:
                raise ValueError((pos, name))
    raise ValueError("Incomplete log")


def original_functions(root):
    # Compile just these four unmodified function bodies from the pinned files.
    # There is a second _get2 in the training evaluator. Only line 426 is used.
    names = {}
    for file, wanted in [
        ("squad-utils.py", {33: "get_phrase", 61: "get_flat_idx", 82: "get_best_span"}),
        ("basic-evaluator.py", {426: "_get2"}),
    ]:
        tree = ast.parse((root / file).read_text(encoding="utf-8"))
        nodes = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)
                 and wanted.get(n.lineno) == n.name]
        if len(nodes) != len(wanted):
            raise ValueError(file)
        exec(compile(ast.Module(body=nodes, type_ignores=[]), file, "exec"), names)
    return names["get_best_span"], names["_get2"], names["get_phrase"]


def replay(root, questions, pred, prob, cutoff, out_csv):
    best, write, phrase = original_functions(root)
    # One end score moves from first position to last, start fixed.
    toy = []
    for end in ([1., 0.], [0., 1.]):
        span, _ = best([[1., 0.]], [end])
        args = ("blue lamp", [["blue", "lamp"]], span)
        toy.append([span[0][1], span[1][1], write(*args), phrase(*args)])
    assert toy == [[0, 1, "blue", "blue"], [0, 2, "", "blue lamp"]]

    log = read_numbers(root / "eval.pkl.gz")
    rows = json.loads((root / "data_single.json").read_bytes())
    book = json.loads((root / "shared_single.json").read_bytes())
    n = len(questions)
    assert log["global_step"] == 32550 and log["num_examples"] == n
    assert list(log["idxs"]) == rows["idxs"] == list(range(n))
    assert rows["ids"] == list(questions) and rows["*x"] == rows["*p"]
    assert log["na"] == [prob[q] for q in rows["ids"]]
    restored, tails = {}, []
    for i, q in enumerate(rows["ids"]):
        a, b = rows["*x"][i]
        text, tokens = book["p"][a][b], book["x"][a][b]
        start = np.asarray(log["yp"][i], dtype=np.float32)
        end = np.asarray(log["yp2"][i], dtype=np.float32)
        length = len(tokens[0])
        assert len(tokens) == 1 and start.shape == end.shape == (1, length)
        span, score = best(start, end)
        lo, hi = span[0][1], span[1][1]
        assert score == pred["scores"][q] and score > 0
        # Independent exhaustive search. First end, then first start in a tie.
        matrix = np.triu(np.outer(start[0], end[0]))
        j, k = divmod(int(matrix.T.argmax()), length)
        assert (k, j + 1) == (lo, hi) and 0 <= lo < hi <= length
        saved = write(text, tokens, span)
        assert saved == pred[q] and (saved == "") == (hi == length)
        # Counterfactual only: allow stop == length. All ranges are valid above.
        restored[q] = phrase(text, tokens, span)
        if hi == length:
            assert restored[q].strip()
            selected = tokens[0][lo:hi]
            if q.endswith("b14d21"):
                assert len(selected) == 12 and selected[-1] == "."
                assert all(word.isalpha() for word in selected[:-1])
            tails.append([q, i, a, b, length, lo, hi, hi - lo,
                          selected.count(""), int(not questions[q]), prob[q], int(prob[q] <= cutoff)])
        else:
            assert restored[q] == saved
    assert len(tails) == 10
    with out_csv.open("x", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["qid", "row0", "article0", "paragraph0", "length", "start0",
                         "stop_exclusive", "count", "empty_items", "unanswerable", "p", "p_le_f1_cut"])
        writer.writerows(tails)
    return restored, {"checkpoint_step": log["global_step"], "rows_matched": n,
                      "end_at_length": len(tails), "toy_start_stop_written_slice": toy}
