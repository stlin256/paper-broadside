#!/usr/bin/env python3
"""Original CALVIN persistence audit. No model, simulator, training or network.
Verified local source method bodies execute unchanged, after SHA256 checking.
CALVIN: copyright (c) 2021 Oier Mees, MIT. Lightning source: Apache-2.0.
Original audit: MITNC-1.0; original artificial inputs/results: CC BY 4.0.
"""

import argparse
import ast
from collections import Counter
from contextlib import redirect_stdout
import copy
import hashlib
import io
from itertools import permutations
import json
import os
from pathlib import Path
import re
import sys
from types import SimpleNamespace
import numpy as np

COMMIT = "fa03f01f19c65920e18cf37398a9ce859274af76"
PATCH = "9498dea3eecf7a0bd23a52149ca6d294517f6bfa"
PATCH_HASH = "60aec4815cf734fd8751e00551a24fff412500ed936569e62ee080a85116c616"
PL_COMMIT = "caa3329b79965f7712e49bd9f8933f7a4686c49b"
EVAL = "calvin_models/calvin_agent/evaluation/evaluate_policy.py"
UTIL = "calvin_models/calvin_agent/evaluation/utils.py"
MODEL_UTIL = "calvin_models/calvin_agent/utils/utils.py"
PL = "lightning/src/pytorch_lightning/callbacks/model_checkpoint.py"
CALLBACK = "calvin_models/conf/callbacks/checkpoint/save_all.yaml"
SHA256 = {
    EVAL: "b85dfdbfe5dffc79c75ee744a946eeeb04142bbd8a832ba45842a9fb3ad7aacf",
    UTIL: "35e444a68a4a2cc9a8b3195a4f9ad957c2384d7096306e113557d3c0dd8788e8",
    MODEL_UTIL: "0b0b3c838d70c06b8184a547ae150cd439d6e767f43501885e9f3ea122eb2507",
    "LICENSE": "526460b2b673b436f6486f4540a1dc51189d18814d456e107d6d03d656c5ef38",
    "calvin_models/conf/callbacks/default.yaml": "baa723733b9ce6d3d3c204b19f44f6891d18264855626704f7ae078b93f88a1c",
    CALLBACK: "de6cfdd6619c82ee8aa0b5b329d1a519f4d960105b72c1e0adc4182ac3e76071",
    "calvin_models/requirements.txt": "0086f1a54f234b59fb59fe8c2aa755c38e28efb2f67f0faad9600526f643b44f",
    PL: "efb26faa38fdb0039b95673c01facf87ae87de06d63b015ee5f1cb02eadb6861",
}
FUNCTIONS = {
    EVAL: {"get_epoch", "main"},
    UTIL: {"count_success", "print_and_save", "get_log_dir"},
    MODEL_UTIL: {"get_all_checkpoints", "get_last_checkpoint", "get_checkpoints_for_epochs"},
}
FILENAMES = ["epoch=11.ckpt", "epoch=22.ckpt", "epoch=33.ckpt"]
SCORES = {
    "epoch=11.ckpt": 5,
    "epoch=22.ckpt": 1,
    "epoch=33.ckpt": 3,
    "epoch=44-step=100.ckpt": 4,
    "epoch=55.pth": 2,
}
SEQUENCE = (
    "open_drawer",
    "turn_on_led",
    "move_slider_left",
    "lift_red_block_table",
    "place_in_drawer",
)


def prepare(root, kind):
    items = (
        [("default/saved_models/" + n, 1100 * (i + 1)) for i, n in enumerate(FILENAMES)]
        if kind == "default"
        else [
            ("boundary/saved_models/epoch=44-step=100.ckpt", 4400),
            ("boundary/saved_models/epoch=55.pth", 5500),
        ]
    )
    assert all(not (root / "fixtures" / n).exists() for n, _ in items)
    for n, stamp in items:
        path = root / "fixtures" / n
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("Artificial filename fixture; no model weights.")
        os.utime(path, (stamp, stamp))
    print(json.dumps({"created_inert_filename_fixtures": len(items)}))


def load_native(args):
    if args.source_cache:
        sources = json.loads(Path(args.source_cache).read_text())
    else:
        assert args.source_root and args.lightning_source
        sources = {p: (Path(args.source_root) / p).read_text() for p in SHA256 if p != PL}
        sources[PL] = Path(args.lightning_source).read_text()
    for name, expected in SHA256.items():
        assert hashlib.sha256(sources[name].encode()).hexdigest() == expected, name
    ns = {
        "np": np,
        "Counter": Counter,
        "json": json,
        "argparse": argparse,
        "Path": Path,
        "os": os,
        "sys": sys,
        "re": re,
    }
    ranges = {}
    for name, selected_names in FUNCTIONS.items():
        nodes = [
            n
            for n in ast.parse(sources[name]).body
            if isinstance(n, ast.FunctionDef) and n.name in selected_names
        ]
        assert {n.name for n in nodes} == selected_names
        ranges[name] = {n.name: [n.lineno, n.end_lineno] for n in nodes}
        # Postponed annotations isolate optional packages; no method body changes.
        future = ast.ImportFrom(
            module="__future__", names=[ast.alias(name="annotations")], level=0
        )
        module = ast.fix_missing_locations(ast.Module(body=[future, *nodes], type_ignores=[]))
        exec(compile(module, name, "exec"), ns)
    assert "pytorch-lightning==1.8.6" in sources["calvin_models/requirements.txt"]
    assert "checkpoint: save_all" in sources["calvin_models/conf/callbacks/default.yaml"]
    assert "filename: '{epoch}'" in sources[CALLBACK]
    return ns, sources, ranges


def callback_names(sources):
    original = next(
        n
        for n in ast.parse(sources[PL]).body
        if isinstance(n, ast.ClassDef) and n.name == "ModelCheckpoint"
    )
    init = next(
        n for n in original.body if isinstance(n, ast.FunctionDef) and n.name == "__init__"
    )
    defaults = dict(
        zip([x.arg for x in init.args.args][-len(init.args.defaults) :], init.args.defaults)
    )
    assert ast.literal_eval(defaults["auto_insert_metric_name"]) is True
    host = copy.deepcopy(original)
    host.bases = []
    host.decorator_list = []
    host.body = [
        n
        for n in host.body
        if (
            isinstance(n, ast.FunctionDef)
            and n.name in {"_format_checkpoint_name", "format_checkpoint_name"}
        )
        or (
            isinstance(n, ast.Assign)
            and any(
                isinstance(t, ast.Name) and t.id in {"CHECKPOINT_JOIN_CHAR", "FILE_EXTENSION"}
                for t in n.targets
            )
        )
    ]
    future = ast.ImportFrom(module="__future__", names=[ast.alias(name="annotations")], level=0)
    module = ast.fix_missing_locations(ast.Module(body=[future, host], type_ignores=[]))
    ns = {"re": re, "os": os}
    exec(compile(module, PL, "exec"), ns)
    cls = ns["ModelCheckpoint"]
    callback = cls.__new__(cls)  # no heavy callback constructor or training
    callback.filename, callback.dirpath, callback.auto_insert_metric_name = "{epoch}", None, True
    normal = [callback.format_checkpoint_name({"epoch": n}) for n in (11, 22, 33)]
    extra = callback.format_checkpoint_name({"epoch": 44, "step": 100}, filename="{epoch}-{step}")
    version = callback.format_checkpoint_name({"epoch": 11}, ver=1)
    assert normal == FILENAMES and extra == "epoch=44-step=100.ckpt"
    assert version == "epoch=11-v1.ckpt"
    return {
        "default_callback_names": normal,
        "extra_field_example": extra,
        "version_suffix_example": version,
        "extension": cls.FILE_EXTENSION,
        "lightning_commit": PL_COMMIT,
        "constructor_executed": False,
    }


def snapshot(path, text):
    raw = path.read_text()
    keys = [key for key, _ in json.loads(raw, object_pairs_hook=lambda pairs: pairs)]
    parsed = json.loads(raw)
    lines = text.strip().splitlines()
    best = next((s for s in reversed(lines) if s.startswith("Best model:")), None)
    return {
        "raw_top_level_keys": keys,
        "parsed_entries": {k: v["avg_seq_len"] for k, v in parsed.items()},
        "duplicate_names": len(keys) != len(set(keys)),
        "raw_results_json": raw,
        "current_mean_lines": [s for s in lines if s.startswith("Average successful")],
        "best_line": best,
        "best_mean": None if best is None else float(best.rsplit(" ", 1)[1]),
    }


def clear_own_scratch(path):
    # Paths are verified absent once at audit start. Only this audit creates them.
    # Reinitialize these two owned scratch files between cases; snapshots of every
    # prior value remain in the aggregate output. No file is deleted.
    if path.exists():
        path.write_text("{}")


def write_series(ns, folder, names, distinct):
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "results.json"
    clear_own_scratch(path)
    records = []
    for name in names:
        label = Path(name).stem.split("=")[1] if distinct else ns["get_epoch"](Path(name))
        stream = io.StringIO()
        with redirect_stdout(stream):
            ns["print_and_save"]([SCORES[name]] * 4, [({}, SEQUENCE)] * 4, folder, label)
        s = snapshot(path, stream.getvalue())
        records.append(
            {
                "checkpoint": name,
                "writer_epoch": label,
                "synthetic_prefix_lengths": [SCORES[name]] * 4,
                **s,
            }
        )
    return records


def dispatch_case(ns, root, native_folder, argv, reset=True):
    output = native_folder / "results.json"
    if reset:
        clear_own_scratch(output)
    calls = []
    ns["seed_everything"] = lambda *args, **kwargs: None

    def loader(train_folder, dataset_path, checkpoint, env=None, device_id=0):
        calls.append({"checkpoint": checkpoint.name, "epoch": ns["get_epoch"](checkpoint)})
        return SimpleNamespace(filename=checkpoint.name), None, None

    def evaluate(model, env, epoch, eval_log_dir=None, **kwargs):
        folder = ns["get_log_dir"](eval_log_dir)
        assert folder == native_folder
        ns["print_and_save"]([SCORES[model.filename]] * 4, [({}, SEQUENCE)] * 4, folder, epoch)

    ns["get_default_model_and_env"], ns["evaluate_policy"] = loader, evaluate
    previous_argv = sys.argv
    stream = io.StringIO()
    error = None
    try:
        sys.argv = ["evaluate_policy.py", "--dataset_path", "unused", *argv]
        with redirect_stdout(stream):
            ns["main"]()
    except (ValueError, IndexError) as exc:
        error = {"type": type(exc).__name__, "message": str(exc)}
    finally:
        sys.argv = previous_argv
    state = snapshot(output, stream.getvalue()) if output.exists() else None
    return {
        "arguments": ["<WORK>" if str(root) in s else s for s in argv],
        "selected_checkpoints": calls,
        "error": error,
        "file": state,
    }


def fixed_reader(path, original):
    patch = Path(path).read_bytes()
    assert hashlib.sha256(patch).hexdigest() == PATCH_HASH
    old = [ln for ln in original.splitlines() if ln.strip().startswith("checkpoint.stem.split(")]
    assert len(old) == 1
    expected = original.replace(old[0], "    return " + old[0].strip())
    assert expected == patch.decode()
    (getter,) = [
        n
        for n in ast.parse(patch).body
        if isinstance(n, ast.FunctionDef) and n.name == "get_epoch"
    ]
    scope = {}
    exec(
        compile(
            ast.Module(body=[getter], type_ignores=[]), "<reviewed getter from PR 127>", "exec"
        ),
        scope,
    )
    return scope["get_epoch"]


def collision_test(ns, fixed, native_folder, control_folder):
    """Can two distinct three-evaluation histories become byte-for-byte indistinguishable?"""

    def save(folder, getter, number, length):
        label = getter(Path(f"epoch={number}.ckpt"))
        stream = io.StringIO()
        with redirect_stdout(stream):
            ns["print_and_save"]([length] * 4, [({}, SEQUENCE)] * 4, folder, label)
        return snapshot(folder / "results.json", stream.getvalue())

    histories = []
    raw = []
    before_fixed = []
    after_fixed = []
    for lengths in ([5, 1, 3], [2, 1, 3]):
        for folder in (native_folder, control_folder):
            clear_own_scratch(folder / "results.json")
        for epoch, score in zip((11, 22, 33), lengths, strict=True):
            legacy = save(native_folder, ns["get_epoch"], epoch, score)
            fresh = save(control_folder, fixed, epoch, score)
        raw.append((native_folder / "results.json").read_bytes())
        before_fixed.append((control_folder / "results.json").read_bytes())
        assert legacy["parsed_entries"] == {"null": 3} and legacy["best_mean"] == 3
        assert fresh["parsed_entries"] == dict(zip(("11", "22", "33"), lengths, strict=True))
        assert fresh["best_mean"] == max(lengths)
        # Simulate upgrading just the getter without repairing the old log.
        append = save(native_folder, fixed, 44, 2)
        after_fixed.append((native_folder / "results.json").read_bytes())
        assert append["parsed_entries"] == {"null": 3, "44": 2}
        assert append["best_mean"] == 3 and "epoch null" in append["best_line"]
        histories.append(
            {
                "scores_11_22_33": lengths,
                "true_best": max(lengths),
                "unpatched_bytes_sha256": hashlib.sha256(raw[-1]).hexdigest(),
                "unpatched_raw": legacy["raw_results_json"],
                "fresh_fixed_entries": fresh["parsed_entries"],
                "fresh_fixed_best": fresh["best_mean"],
                "fresh_fixed_bytes_sha256": hashlib.sha256(before_fixed[-1]).hexdigest(),
                "then_fixed_append_44_score_2": append["parsed_entries"],
                "then_fixed_append_best": append["best_line"],
            }
        )
    assert (
        raw[0] == raw[1]
        and before_fixed[0] != before_fixed[1]
        and after_fixed[0] == after_fixed[1]
    )
    return {
        "upstream_pr_127_commit": PATCH,
        "patched_file_sha256": PATCH_HASH,
        "unpatched_byte_identical": True,
        "patched_from_start_byte_identical": False,
        "append_one_after_patch_byte_identical": True,
        "histories": histories,
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source-cache")
    p.add_argument("--fixed-source")
    p.add_argument("--source-root")
    p.add_argument("--lightning-source")
    p.add_argument("--work-dir", required=True)
    p.add_argument("--prepare-fixtures", choices=["default", "boundary"])
    args = p.parse_args()
    root = Path(args.work_dir).resolve()
    if args.prepare_fixtures:
        prepare(root, args.prepare_fixtures)
        return
    ns, sources, ranges = load_native(args)
    if not args.fixed_source:
        p.error("supply --fixed-source with the pinned PR file")
    fixed = fixed_reader(args.fixed_source, sources[EVAL])
    names_proof = callback_names(sources)
    default = root / "fixtures/default"
    boundary = root / "fixtures/boundary"
    assert [c.name for c in ns["get_all_checkpoints"](default)] == FILENAMES
    assert ns["get_last_checkpoint"](default).name == "epoch=33.ckpt"
    assert [c.name for c in ns["get_checkpoints_for_epochs"](default, "33,11")] == [
        "epoch=11.ckpt",
        "epoch=33.ckpt",
    ]
    assert [c.name for c in ns["get_all_checkpoints"](boundary)] == ["epoch=44-step=100.ckpt"]
    native_folder = root / "expanded/repository/evaluation"
    control_folder = root / "expanded/distinct-label-control"
    assert not (native_folder / "results.json").exists()
    assert not (control_folder / "results.json").exists()
    native_folder.mkdir(parents=True)
    control_folder.mkdir(parents=True)
    # Relocate only __file__ so the native default-path branch uses an isolated
    # repository/evaluation folder. The fallback /tmp/evaluation is not written.
    ns["__file__"] = str(
        root / "expanded/repository/calvin_models/calvin_agent/evaluation/utils.py"
    )
    stream = io.StringIO()
    with redirect_stdout(stream):
        default_a = ns["get_log_dir"](None)
        default_b = ns["get_log_dir"](None)
    assert default_a == default_b == native_folder
    defaults = dispatch_case(ns, root, native_folder, ["--train_folder", str(default)])
    last_three = dispatch_case(
        ns, root, native_folder, ["--train_folder", str(default), "--last_k_checkpoints", "3"]
    )
    requested = dispatch_case(
        ns, root, native_folder, ["--train_folder", str(default), "--checkpoints", "33,11"]
    )
    explicit_pth = dispatch_case(
        ns,
        root,
        native_folder,
        [
            "--train_folder",
            str(default),
            "--checkpoint",
            str(boundary / "saved_models/epoch=55.pth"),
        ],
    )
    malformed = dispatch_case(
        ns, root, native_folder, ["--train_folder", str(boundary), "--checkpoints", "44"]
    )
    assert [x["checkpoint"] for x in defaults["selected_checkpoints"]] == ["epoch=33.ckpt"]
    assert [x["checkpoint"] for x in last_three["selected_checkpoints"]] == FILENAMES
    assert last_three["file"]["parsed_entries"] == {"null": 3.0}
    assert last_three["file"]["best_mean"] == 3.0
    assert [x["checkpoint"] for x in requested["selected_checkpoints"]] == [
        FILENAMES[0],
        FILENAMES[2],
    ]
    assert explicit_pth["selected_checkpoints"] == [{"checkpoint": "epoch=55.pth", "epoch": None}]
    assert malformed["error"]["type"] == "ValueError" and not malformed["selected_checkpoints"]
    filename_cases = [
        *FILENAMES,
        "epoch=44-step=100.ckpt",
        "epoch=11-v1.ckpt",
        "epoch=55.pth",
        "last.ckpt",
        "weights.pth",
    ]
    filename_table = [
        {
            "filename": name,
            "get_epoch": ns["get_epoch"](Path(name)),
            "automatically_selected_extension": Path(name).suffix == ".ckpt",
        }
        for name in filename_cases
    ]
    assert [r["get_epoch"] for r in filename_table] == [None] * 6 + ["0", "0"]
    order_matrix = []
    for order in permutations(FILENAMES):
        native = write_series(ns, native_folder, order, False)
        control = write_series(ns, control_folder, order, True)
        assert len(native[-1]["parsed_entries"]) == 1
        assert len(control[-1]["parsed_entries"]) == 3
        assert control[-1]["best_mean"] == 5.0
        for n, c in zip(native, control):
            assert n["current_mean_lines"] == c["current_mean_lines"]
            assert (
                json.loads(n["raw_results_json"])["null"]
                == json.loads(c["raw_results_json"])[c["writer_epoch"]]
            )
        order_matrix.append(
            {
                "order": list(order),
                "native": native,
                "distinct_label_control": control,
                "native_final_best": native[-1]["best_mean"],
                "retained_best_control": 5.0,
                "best_summary_loses_global_best": native[-1]["best_mean"] < 5.0,
            }
        )
    assert sum(r["best_summary_loses_global_best"] for r in order_matrix) == 2
    histories = collision_test(ns, fixed, native_folder, control_folder)
    # Two independent command invocations, without a directory override, share
    # one results file. This is path behaviour, not a separate metric claim.
    first = dispatch_case(ns, root, native_folder, ["--train_folder", str(default)])
    second = dispatch_case(
        ns,
        root,
        native_folder,
        [
            "--train_folder",
            str(default),
            "--checkpoint",
            str(boundary / "saved_models/epoch=55.pth"),
        ],
        reset=False,
    )
    assert second["file"]["current_mean_lines"] == ["Average successful sequence length: 2.0"]
    assert second["file"]["best_mean"] == 3.0
    print(
        json.dumps(
            {
                "status": "all_assertions_passed",
                "calvin_commit": COMMIT,
                "python": sys.version.split()[0],
                "numpy": np.__version__,
                "source_sha256": SHA256,
                "executed_function_lines": ranges,
                "callback_naming": names_proof,
                "filename_applicability": filename_table,
                "dispatch": {
                    "default": defaults,
                    "last_k_3": last_three,
                    "checkpoints_33_11": requested,
                    "explicit_pth": explicit_pth,
                    "extra_fields_via_checkpoints": malformed,
                },
                "file_collision": histories,
                "six_orders": order_matrix,
                "order_summary": {
                    "orders": 6,
                    "native_final_entries_each": 1,
                    "control_entries_each": 3,
                    "best_understates_global_max": 2,
                    "individual_score_change": False,
                },
                "default_log_directory": {
                    "same_path_on_two_calls": True,
                    "relocated_private_relative_path": str(native_folder.relative_to(root)),
                    "native_fallback_when_repo_folder_absent": "/tmp/evaluation",
                    "shared_invocations": [first, second],
                },
                "scope": [
                    "Five checkpoint files contain only inert fixture text, not model weights.",
                    "Native main and selection helpers execute; model loading and evaluation are explicit stand-ins.",
                    "Only native filename, checkpoint-loop, logging and JSON-writing code execute from locked sources.",
                    "Six order cases use the same two owned scratch files, reinitialized between cases; every raw snapshot for those six permutations is retained.",
                    "No files are deleted, and no existing research files are overwritten at audit start.",
                    "No model, environment, simulator, GPU, training or network evaluation is run.",
                    "The main three artificial means are 5/1/3; a second history replaces 5 with 2. No empirical model scores.",
                    "The flaw was reported earlier upstream in issue 126 and PR 127; this is an independent order/applicability audit.",
                ],
                "attribution": "CALVIN: copyright (c) 2021 Oier Mees, MIT; Lightning 1.8.6: Apache-2.0.",
                "ai": "OpenAI Codex, gpt-6.1-sol and GPT-6; no independent human confirmation claimed.",
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    main()
