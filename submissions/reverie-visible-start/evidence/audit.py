#!/usr/bin/env python3
"""Audit real REVERIE v2 start viewpoints using the published challenge scorer.

Original audit program under MITNC-1.0. Original aggregate output under CC BY 4.0.
Upstream data and source remain under their own terms and are not redistributed.
Install numpy and networkx. No simulator, image data or model is required.
"""

from __future__ import annotations

import argparse
import ast
import contextlib
import hashlib
import io
import json
import math
import os.path as osp
import platform
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace
import urllib.request
import zipfile

import networkx as nx
import numpy as np

REVERIE_SHA = "56f77b3ef0c647c33f7c61c58ab015c75dbd5469"
HOP_SHA = "74738b314e1fc9defb570ce3598dab3989b9be51"
ROOT = f"REVERIE-{REVERIE_SHA}/"
RESOURCES = {
    "repo.zip": {
        "url": f"https://codeload.github.com/YuankaiQi/REVERIE/zip/{REVERIE_SHA}",
        "sha256": "16ce423521cade328d3960c4bcf64f9349c3da354d9958f4b739cc965eb94921",
    },
    "boxes-v2.zip": {
        "url": "https://drive.usercontent.google.com/download?id=1QXvcfIdxCyMxuamg2rTSZjLqdz5pVUyV&export=download&confirm=t",
        "sha256": "ed5e2964408be67ab0c11f6008228a7f7e5f2d9d0327a16be661aa33aa3a0885",
    },
    "objpos.json": {
        "url": "https://drive.usercontent.google.com/download?id=1F0e1x43JZwjrqLSCmN0emMMxX7FRQbkL&export=download&confirm=t",
        "sha256": "f212e0deb9618f7687b4ef0efaa7a24e1515264f2654101d9d5924faa3478c63",
    },
    "hop-eval.py": {
        "url": f"https://raw.githubusercontent.com/YanyuanQiao/HOP-REVERIE-Challenge/{HOP_SHA}/r2r_src/eval.py",
        "sha256": "825d6f9e42ccf51bab3f01dbd2dd0dd1e262dd6d6cf9c85ef60f84e36845fe66",
    },
}


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def resource(cache, name):
    spec = RESOURCES[name]
    path = cache / name
    if not path.exists():
        with urllib.request.urlopen(spec["url"], timeout=180) as response:
            raw = response.read()
        if sha256(raw) != spec["sha256"]:
            raise ValueError(f"Unexpected upstream bytes for {name}")
        path.write_bytes(raw)
    raw = path.read_bytes()
    if sha256(raw) != spec["sha256"]:
        raise ValueError(f"Cached upstream hash mismatch for {name}")
    return raw


class FrozenIO:
    """Expose immutable ZIP members to the original unmodified loader functions."""

    def __init__(self, repo_raw, box_raw, object_raw, version="v2"):
        self.repo = zipfile.ZipFile(io.BytesIO(repo_raw))
        self.boxes = zipfile.ZipFile(io.BytesIO(box_raw))
        self.object_raw = object_raw
        self.version = version

    def open(self, path, *args, **kwargs):
        path = str(path).replace("\\", "/")
        if path == "data_v2/objpos.json":
            raw = self.object_raw
        elif path.startswith("data_v2/BBoxes_v2/"):
            raw = self.boxes.read("BBoxes_v2/" + path.rsplit("/", 1)[1])
        elif path.startswith("connectivity/"):
            raw = self.repo.read(ROOT + path)
        elif path.startswith("data_v2/REVERIE_"):
            data = "data_v2" if self.version == "v2" else "data"
            raw = self.repo.read(ROOT + "tasks/REVERIE/" + data + "/" + path.rsplit("/", 1)[1])
        else:
            raise ValueError(f"Unexpected read requested by original source: {path}")
        return io.StringIO(raw.decode("utf-8"))

    def listdir(self, path):
        if path != "data_v2/BBoxes_v2":
            raise ValueError(f"Unexpected directory: {path}")
        return [n.split("/")[-1] for n in self.boxes.namelist() if n.endswith(".json")]


def compile_original(source, frozen):
    tree = ast.parse(source.decode("utf-8"), filename="HOP/r2r_src/eval.py")
    wanted = {"Evaluation", "loadObjProposals", "load_datasets", "load_nav_graphs"}
    nodes = [
        n for n in tree.body if isinstance(n, (ast.ClassDef, ast.FunctionDef)) and n.name in wanted
    ]
    assert {n.name for n in nodes} == wanted
    module = ast.Module(body=nodes, type_ignores=[])
    scope = {
        "json": json,
        "os": SimpleNamespace(listdir=frozen.listdir),
        "osp": osp,
        "open": frozen.open,
        "nx": nx,
        "np": np,
        "defaultdict": defaultdict,
    }
    exec(compile(ast.fix_missing_locations(module), "HOP/r2r_src/eval.py", "exec"), scope)
    locations = {}
    for node in nodes:
        locations[node.name] = [node.lineno, node.end_lineno]
        if isinstance(node, ast.ClassDef):
            for child in node.body:
                if isinstance(child, ast.FunctionDef):
                    locations[node.name + "." + child.name] = [child.lineno, child.end_lineno]
    return scope, locations


def independent_visibility(frozen, item, endpoint, objpos, graph):
    vp = item["path"][endpoint]
    key = item["scan"] + "_" + vp
    annotation = json.loads(frozen.boxes.read("BBoxes_v2/" + key + ".json"))[vp].get(
        str(item["objId"]), {}
    )
    views = annotation.get("visible_pos", [])
    boxes = annotation.get("bbox2d", [])
    valid_boxes = len(views) == len(boxes) and all(0 <= int(v) < 36 for v in views)
    valid_boxes = valid_boxes and all(len(box) == 4 and box[2] > 0 and box[3] > 0 for box in boxes)
    p = graph.nodes[vp]["position"]
    distance = math.dist(p, objpos[item["scan"]][str(item["objId"])])
    return bool(views) and distance <= 3.0, bool(views), distance, len(views), valid_boxes


def aggregate_score(evaluator, trajectories):
    with contextlib.redirect_stdout(io.StringIO()):
        summary, detail = evaluator.score(trajectories)
    return {k: float(v) for k, v in summary.items()}, {k: list(v) for k, v in detail.items()}


def run_split(scope, frozen, split):
    evaluator = scope["Evaluation"]([split])
    items = scope["load_datasets"]([split])
    objpos = json.loads(frozen.object_raw)
    stop, reference = [], []
    witnesses, raw_visible, expected_ids = [], 0, set()
    outside_3m_visible = 0
    no_initial_candidates = 0
    for index, item in enumerate(items):
        scan = item["scan"]
        graph = evaluator.graphs[scan]
        inside, visible, distance, views, boxes_ok = independent_visibility(
            frozen, item, 0, objpos, graph
        )
        end_inside, _, _, _, _ = independent_visibility(frozen, item, -1, objpos, graph)
        count = len(item["instructions"])
        raw_visible += count if visible else 0
        outside_3m_visible += count if visible and not inside else 0
        proposal_key = scan + "_" + item["path"][0]
        initial_ids = evaluator.objProposals.get(proposal_key, {}).get("objId", [])
        predicted_object = min(map(int, initial_ids)) if initial_ids else -1
        no_initial_candidates += count if not initial_ids else 0
        original_visible = str(item["objId"]) in initial_ids
        assert inside == original_visible
        assert end_inside, (split, index, "reference endpoint fails published condition")
        if inside:
            assert boxes_ok
            assert item["path"][0] != item["path"][-1]
            ref_length = sum(graph[a][b]["weight"] for a, b in zip(item["path"], item["path"][1:]))
            witnesses.append(
                {
                    "task_index_zero_based": index,
                    "public_task_id": item["id"],
                    "instruction_count": count,
                    "visible_view_count": views,
                    "positive_bboxes_and_valid_view_indices": boxes_ok,
                    "selected_object_is_initial_candidate": str(predicted_object) in initial_ids,
                    "selected_object_correct": predicted_object == item["objId"],
                    "start_to_object_euclidean_m": distance,
                    "reference_edges": len(item["path"]) - 1,
                    "reference_length_m": float(ref_length),
                    "reference_shortest_length_m": float(
                        evaluator.distances[scan][item["path"][0]][item["path"][-1]]
                    ),
                }
            )
        for j in range(count):
            instr_id = f"{item['id']}_{j}"
            if inside:
                expected_ids.add(instr_id)
            # The deterministic choice uses current candidate IDs, never the instruction or target label.
            assert isinstance(item["objId"], int) and item["objId"] >= 0
            start_pose = [item["path"][0], float(item["heading"]), 0.0]
            stop.append(
                {"instr_id": instr_id, "trajectory": [start_pose], "predObjId": predicted_object}
            )
            reference.append(
                {
                    "instr_id": instr_id,
                    "trajectory": [
                        [vp, float(item["heading"]) if k == 0 else 0.0, 0.0]
                        for k, vp in enumerate(item["path"])
                    ],
                    "predObjId": predicted_object,
                }
            )
    stop_summary, stop_details = aggregate_score(evaluator, stop)
    reference_summary, _ = aggregate_score(evaluator, reference)
    # score() traverses submissions in order and visits each previously unseen ID.
    assert len({s["instr_id"] for s in stop}) == len(stop) == len(stop_details["visible"])
    actual_ids = {s["instr_id"] for s, ok in zip(stop, stop_details["visible"]) if ok}
    assert actual_ids == expected_ids
    # Label-aware positive control at valid reference endpoints only. No oracle
    # label is read by the stop decision or by the fixed candidate selection.
    targets = {
        f"{item['id']}_{j}": item["objId"]
        for item in items
        for j in range(len(item["instructions"]))
    }
    oracle = [dict(s, predObjId=targets[s["instr_id"]]) for s in reference]
    positive_summary, _ = aggregate_score(evaluator, oracle)
    assert positive_summary["rgs"] == positive_summary["success_rate"] == 1.0
    successes = int(sum(stop_details["visible"]))
    assert successes == len(expected_ids)
    assert stop_summary["steps"] == 0.0 and stop_summary["lengths"] == 0.0
    assert stop_summary["rgs"] == 0.0 and stop_summary["rgspl"] == 0.0
    assert math.isclose(stop_summary["success_rate"], successes / len(stop), abs_tol=1e-14)
    assert math.isclose(reference_summary["success_rate"], 1.0, abs_tol=1e-14)
    assert 0.0 < reference_summary["spl"] <= 1.0
    return {
        "split": split,
        "task_count": len(items),
        "instruction_count": len(stop),
        "raw_panorama_visible_instruction_count": raw_visible,
        "no_initial_candidates_instruction_count": no_initial_candidates,
        "raw_visible_but_farther_than_3m_instruction_count": outside_3m_visible,
        "stop_success_task_count": len(witnesses),
        "stop_success_instruction_count": successes,
        "stop_score": stop_summary,
        "reference_path_score": reference_summary,
        "reference_plus_gold_object_control_rgs": positive_summary["rgs"],
        "actual_stop_success_ids_equal_predicted_ids": actual_ids == expected_ids,
        "all_independent_labels_match_original_loader": True,
        "single_viewpoint_output_accepted_by_published_local_scorer": True,
        "successful_start_tasks": witnesses,
    }


def old_data_control(frozen):
    output = []
    for split in ["train", "val_seen", "val_unseen"]:
        member = ROOT + f"tasks/REVERIE/data/REVERIE_{split}.json"
        items = json.loads(frozen.repo.read(member))
        start_tasks = start_instructions = 0
        for item in items:
            vp = item["path"][0]
            raw = frozen.repo.read(
                ROOT + "tasks/REVERIE/data/BBox/" + item["scan"] + "_" + vp + ".json"
            )
            annotation = json.loads(raw)[vp].get(str(item["objId"]), {})
            if annotation.get("visible_pos"):
                start_tasks += 1
                start_instructions += len(item["instructions"])
        output.append(
            {
                "split": split,
                "task_count": len(items),
                "instruction_count": sum(len(i["instructions"]) for i in items),
                "old_bbox_start_visible_tasks": start_tasks,
                "old_bbox_start_visible_instructions": start_instructions,
            }
        )
    return output


def main():
    if not __debug__:
        raise RuntimeError("Run without -O so that verification remains enabled.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", default=".reverie-audit-cache")
    parser.add_argument("--out", default="results.json")
    args = parser.parse_args()
    cache = Path(args.cache)
    cache.mkdir(parents=True, exist_ok=True)
    raw = {name: resource(cache, name) for name in RESOURCES}
    frozen = FrozenIO(raw["repo.zip"], raw["boxes-v2.zip"], raw["objpos.json"])
    scope, locations = compile_original(raw["hop-eval.py"], frozen)
    splits = [run_split(scope, frozen, s) for s in ["val_seen", "val_unseen"]]
    expected = {"val_seen": (2, 5), "val_unseen": (1, 2)}
    for split in splits:
        assert (
            split["stop_success_task_count"],
            split["stop_success_instruction_count"],
        ) == expected[split["split"]]
    controls = old_data_control(frozen)
    assert [
        (x["old_bbox_start_visible_tasks"], x["old_bbox_start_visible_instructions"])
        for x in controls
    ] == [(7, 16), (0, 0), (0, 0)]
    manifest = {}
    for version in ["data", "data_v2"]:
        for split in ["train", "val_seen", "val_unseen"]:
            name = f"tasks/REVERIE/{version}/REVERIE_{split}.json"
            manifest[name] = sha256(frozen.repo.read(ROOT + name))
    payload = {
        "finding": "Seven v2 validation instructions have a target visible within 3m at the initial panoramic viewpoint and receive navigation success from a zero-movement local submission.",
        "runtime": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "networkx": nx.__version__,
        },
        "inputs": RESOURCES,
        "reverie_commit": REVERIE_SHA,
        "hop_commit": HOP_SHA,
        "annotation_sha256": manifest,
        "original_source_locations": locations,
        "execution": "Unmodified original HOP Evaluation constructor, loaders, score and _score_item via AST. Only file/directory reads are mapped to frozen ZIP members.",
        "original_scorer_not_modified": True,
        "stop_policy_uses_instruction_or_target": False,
        "predicted_object_rule": "Smallest numeric current-viewpoint proposal ID, or -1 if the viewpoint has no proposals",
        "online_submission_made": False,
        "images_or_simulator_loaded": False,
        "model_inference_run": False,
        "v2": splits,
        "original_data_controls": controls,
        "summary": {
            "v2_validation_tasks": sum(x["task_count"] for x in splits),
            "v2_validation_instructions": sum(x["instruction_count"] for x in splits),
            "successful_stop_validation_tasks": sum(x["stop_success_task_count"] for x in splits),
            "successful_stop_validation_instructions": sum(
                x["stop_success_instruction_count"] for x in splits
            ),
            "all_assertions_passed": True,
        },
        "limits": [
            "This is an offline real-annotation and original-local-scorer audit, not image verification or robot rollout.",
            "Navigation success does not establish correct object grounding. Grounding success here is zero.",
            "The small counts describe the frozen v2 release. They do not reconstruct the CVPR 2020 model scores or current remote-server behavior.",
            "All visible annotations without the 3m filter are a separate descriptive count, not a navigation success estimate.",
        ],
    }
    Path(args.out).write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(payload["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main()
