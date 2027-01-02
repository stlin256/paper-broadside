#!/usr/bin/env python3
"""Independent verification script for RoboPoint (CoRL 2024, PMLR 270:4005-4020 / arXiv:2406.10721v1)
Where2Place bounding-box coordinate-order mismatch between:

  - Official HuggingFace benchmark `wentao-yuan/where2place`
    (pinned commit `54e4be4680a4f6c3b9348e5af3497cc36dedc08d`):
      `bbox_questions.jsonl` (100/100 questions instruct models to output normalized coordinates
      in `(min_x, max_x, min_y, max_y)` order).
  - Official GitHub evaluator `wentaoyuan/RoboPoint`
    (pinned commit `206cb1e086fc3960a8673725a8540766655cd9c5`):
      `robopoint/eval/summarize_vqa.py#L23-L33` (and `visualize_vqa.py#L28-L39`,
      `gradio_web_server.py#L248-L257`) unpack every 4-tuple as `x0, y0, x1, y1 = vector`
      (`(min_x, min_y, max_x, max_y)`) and rasterize `mask[y0:y1, x0:x1] = 1`, while
      `robopoint/eval/model_vqa.py#L44-L55` passes `question_file`'s `text` field verbatim.
      By contrast, `robopoint/eval/gpt_vqa.py#L19-L26,#L51` strips `" Your answer..."` and
      requests integer pixel coordinates `(min_x, min_y, max_x, max_y)`.

Usage:
  1. Self-contained offline unit verification (Python 3 stdlib only, no downloads needed):
       python3 verify_robopoint_bbox.py

  2. Full verification executing the UNMODIFIED `robopoint/eval/summarize_vqa.py` CLI
     against local checkouts of `wentaoyuan/RoboPoint` and `wentao-yuan/where2place`
     (requires `numpy`, `Pillow`, `tqdm`):
       python3 verify_robopoint_bbox.py \
         --robopoint-repo /path/to/RoboPoint \
         --where2place-dir /path/to/where2place \
         --output-json verification_report.json
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Tuple

PINNED_ROBOPOINT_COMMIT = "206cb1e086fc3960a8673725a8540766655cd9c5"
PINNED_WHERE2PLACE_COMMIT = "54e4be4680a4f6c3b9348e5af3497cc36dedc08d"
EXPECTED_BBOX_SUFFIX = (
    "Your answer should be a tuple (min_x, max_x, min_y, max_y) indicating the "
    "bounding box of the target region. min_x, max_x, min_y, max_y are normalized "
    "image coordinates between 0 and 1."
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_bbox_slice_stdlib(text: str, width: int = 640, height: int = 480) -> Dict[str, Any]:
    """Pure-stdlib mirror of `summarize_vqa.py#L9-L34` for offline unit checks."""
    pattern = r"\(([-+]?\d+\.?\d*(?:,\s*[-+]?\d+\.?\d*)*?)\)"
    matches = re.findall(pattern, text)
    assert len(matches) == 1, f"Expected 1 tuple in {text!r}, found {len(matches)}"
    vector = [float(num) if "." in num else int(num) for num in matches[0].split(",")]
    assert len(vector) == 4, f"Expected 4-tuple, got {vector!r}"
    x0, y0, x1, y1 = vector
    if isinstance(x0, float):
        x0 = int(x0 * width)
        y0 = int(y0 * height)
        x1 = int(x1 * width)
        y1 = int(y1 * height)
    if not all(isinstance(v, int) for v in (x0, y0, x1, y1)):
        raise TypeError(f"Non-integer slice bounds after x0-only float guard: {(x0, y0, x1, y1)!r}")
    nx = max(0, min(width, x1) - max(0, x0))
    ny = max(0, min(height, y1) - max(0, y0))
    return {
        "input_text": text,
        "unpacked_pixels": {"x0": x0, "y0": y0, "x1": x1, "y1": y1},
        "selected_pixel_count": nx * ny,
        "is_empty_slice": (nx * ny) == 0,
    }


def run_offline_checks() -> Dict[str, Any]:
    """Offline arithmetic checks matching `summarize_vqa.py#L23-L33` on 640x480 masks."""
    # Case 1 (q03): Pure-white rectangle strictly inside masks/03.jpg:
    #   min_x=0.75, max_x=0.95, min_y=0.25, max_y=0.40
    q03_prompt_order = parse_bbox_slice_stdlib("(0.75, 0.95, 0.25, 0.40)")
    q03_xyxy_order = parse_bbox_slice_stdlib("(0.75, 0.25, 0.95, 0.40)")
    assert q03_prompt_order["unpacked_pixels"] == {"x0": 480, "y0": 456, "x1": 160, "y1": 192}
    assert q03_prompt_order["selected_pixel_count"] == 0 and q03_prompt_order["is_empty_slice"]
    assert q03_xyxy_order["unpacked_pixels"] == {"x0": 480, "y0": 120, "x1": 608, "y1": 192}
    assert q03_xyxy_order["selected_pixel_count"] == (608 - 480) * (192 - 120) == 9216

    # Case 2 (q59): Non-empty transposed rectangle outside the true target mask
    #   Exact 6-decimal tight GT box of masks/59.jpg: min_x=0.139063, max_x=0.618750, min_y=0.268750, max_y=0.677083
    q59_prompt_order = parse_bbox_slice_stdlib("(0.139063, 0.618750, 0.268750, 0.677083)")
    q59_xyxy_order = parse_bbox_slice_stdlib("(0.139063, 0.268750, 0.618750, 0.677083)")
    assert q59_prompt_order["unpacked_pixels"] == {"x0": 89, "y0": 297, "x1": 172, "y1": 324}
    assert q59_prompt_order["selected_pixel_count"] == (172 - 89) * (324 - 297) == 2241
    assert q59_xyxy_order["unpacked_pixels"] == {"x0": 89, "y0": 129, "x1": 396, "y1": 324}
    assert q59_xyxy_order["selected_pixel_count"] == (396 - 89) * (324 - 129) == 59865

    # Case 3 (secondary): `if isinstance(x0, float):` skips conversion when x0 is integer `0`
    x0_int_error = None
    try:
        parse_bbox_slice_stdlib("(0, 0.3453, 0.7792, 1.0)")
    except TypeError as exc:
        x0_int_error = str(exc)
    assert x0_int_error is not None

    return {
        "passed": True,
        "q03_prompt_order_empty_slice": q03_prompt_order,
        "q03_xyxy_order_normal_control": q03_xyxy_order,
        "q59_prompt_order_transposed_nonempty": q59_prompt_order,
        "q59_xyxy_order_normal_control": q59_xyxy_order,
        "secondary_x0_int_float_guard_type_error": x0_int_error,
    }


def largest_inscribed_rectangle(binary_2d: Any) -> Tuple[int, int, int, int]:
    """Exact O(H*W) largest axis-aligned all-True rectangle `(x0, y0, x1, y1)` (exclusive right/bottom)."""
    import numpy as np

    h_img, w_img = binary_2d.shape
    heights = np.zeros(w_img, dtype=int)
    best_area = 0
    best_rect = (0, 0, 0, 0)
    for y in range(h_img):
        heights = np.where(binary_2d[y], heights + 1, 0)
        stack: List[Tuple[int, int]] = []
        for x in range(w_img + 1):
            cur_h = int(heights[x]) if x < w_img else 0
            start = x
            while stack and stack[-1][1] > cur_h:
                idx, h = stack.pop()
                area = h * (x - idx)
                if area > best_area:
                    best_area = area
                    best_rect = (idx, y - h + 1, x, y + 1)
                start = idx
            stack.append((start, cur_h))
    return best_rect


def load_unmodified_module(script_path: Path, module_name: str) -> Any:
    spec = importlib.util.spec_from_file_location(module_name, script_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_full_audit(robopoint_repo: Path, where2place_dir: Path) -> Dict[str, Any]:
    import numpy as np
    from PIL import Image

    eval_script = robopoint_repo / "robopoint/eval/summarize_vqa.py"
    vis_script = robopoint_repo / "robopoint/eval/visualize_vqa.py"
    model_vqa = robopoint_repo / "robopoint/eval/model_vqa.py"
    gpt_vqa = robopoint_repo / "robopoint/eval/gpt_vqa.py"
    gradio_srv = robopoint_repo / "robopoint/serve/gradio_web_server.py"
    bbox_jsonl = where2place_dir / "bbox_questions.jsonl"
    point_jsonl = where2place_dir / "point_questions.jsonl"
    masks_dir = where2place_dir / "masks"

    for req in [eval_script, vis_script, model_vqa, gpt_vqa, bbox_jsonl, point_jsonl, masks_dir]:
        if not req.exists():
            raise FileNotFoundError(f"Missing required path: {req}")

    # 1. SHA-256 manifest of inspected source files and mask directory digest
    source_sha256 = {
        "RoboPoint/robopoint/eval/summarize_vqa.py": sha256_file(eval_script),
        "RoboPoint/robopoint/eval/visualize_vqa.py": sha256_file(vis_script),
        "RoboPoint/robopoint/eval/model_vqa.py": sha256_file(model_vqa),
        "RoboPoint/robopoint/eval/gpt_vqa.py": sha256_file(gpt_vqa),
        "RoboPoint/robopoint/serve/gradio_web_server.py": sha256_file(gradio_srv),
        "where2place/bbox_questions.jsonl": sha256_file(bbox_jsonl),
        "where2place/point_questions.jsonl": sha256_file(point_jsonl),
    }

    # 2. Verify all 100 prompts in bbox_questions.jsonl
    q_bbox = [json.loads(line) for line in bbox_jsonl.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(q_bbox) == 100, f"Expected 100 bbox questions, got {len(q_bbox)}"
    suffix_matches = sum(q["text"].endswith(EXPECTED_BBOX_SUFFIX) for q in q_bbox)
    xyxy_mentions = sum("(min_x, min_y, max_x, max_y)" in q["text"] for q in q_bbox)
    categories = {
        "seen": sum(q["category"] == "seen" for q in q_bbox),
        "unseen": sum(q["category"] == "unseen" for q in q_bbox),
    }
    assert suffix_matches == 100 and xyxy_mentions == 0

    # 3. Load unmodified summarize_vqa module directly
    summarize_mod = load_unmodified_module(eval_script, "unmodified_summarize_vqa")

    # 4. Inspect all 100 masks (verify real JPEG binary, 640x480, build oracle answers)
    mask_sha256_hasher = hashlib.sha256()
    ans_inscribed_xyxy: List[Dict[str, Any]] = []
    ans_inscribed_prompt: List[Dict[str, Any]] = []
    ans_tight_xyxy: List[Dict[str, Any]] = []
    ans_tight_prompt: List[Dict[str, Any]] = []
    per_question: List[Dict[str, Any]] = []

    def score_with_unmodified_text2pts(txt: str, mask_norm: Any) -> Tuple[float, int]:
        pts = summarize_mod.text2pts(txt)
        if len(pts) == 0:
            return 0.0, 0
        in_range = (
            (pts[:, 0] >= 0)
            & (pts[:, 0] < mask_norm.shape[1])
            & (pts[:, 1] >= 0)
            & (pts[:, 1] < mask_norm.shape[0])
        )
        acc = float(
            np.concatenate(
                [mask_norm[pts[in_range, 1], pts[in_range, 0]], np.zeros(pts.shape[0] - in_range.sum())]
            ).mean()
        )
        return acc, int(len(pts))

    for i in range(100):
        mpath = masks_dir / f"{i:02d}.jpg"
        mhash = sha256_file(mpath)
        mask_sha256_hasher.update(f"{i:02d}.jpg:{mhash}\n".encode("utf-8"))

        raw = np.array(Image.open(mpath))
        assert raw.shape == (480, 640), f"Unexpected mask shape on {mpath.name}: {raw.shape}"
        h_img, w_img = raw.shape
        mask_norm = raw / 255.0

        # Oracle 1: Largest pure-white (pixel == 255) axis-aligned inscribed rectangle
        ix0, iy0, ix1, iy1 = largest_inscribed_rectangle(raw == 255)
        assert ix1 > ix0 and iy1 > iy0, f"Empty pure-255 inscribed rect on q{i:02d}"
        # Offset +0.1 px ensures `int(coord * W) == ix0` exactly without floating-point boundary drift
        c_ix0 = (ix0 + 0.1) / w_img
        c_ix1 = (ix1 + 0.1) / w_img if ix1 < w_img else 1.0
        c_iy0 = (iy0 + 0.1) / h_img
        c_iy1 = (iy1 + 0.1) / h_img if iy1 < h_img else 1.0
        s_insc_xyxy = f"({c_ix0:.6f}, {c_iy0:.6f}, {c_ix1:.6f}, {c_iy1:.6f})"
        s_insc_prompt = f"({c_ix0:.6f}, {c_ix1:.6f}, {c_iy0:.6f}, {c_iy1:.6f})"

        # Oracle 2: Tight bounding box of mask pixels > 0.5
        ys, xs = np.where(mask_norm > 0.5)
        tx0, tx1 = float(xs.min()) / w_img, float(xs.max() + 1) / w_img
        ty0, ty1 = float(ys.min()) / h_img, float(ys.max() + 1) / h_img
        s_tight_xyxy = f"({tx0:.6f}, {ty0:.6f}, {tx1:.6f}, {ty1:.6f})"
        s_tight_prompt = f"({tx0:.6f}, {tx1:.6f}, {ty0:.6f}, {ty1:.6f})"

        ans_inscribed_xyxy.append({"question_id": i, "text": s_insc_xyxy})
        ans_inscribed_prompt.append({"question_id": i, "text": s_insc_prompt})
        ans_tight_xyxy.append({"question_id": i, "text": s_tight_xyxy})
        ans_tight_prompt.append({"question_id": i, "text": s_tight_prompt})

        ix_acc, ix_n = score_with_unmodified_text2pts(s_insc_xyxy, mask_norm)
        ip_acc, ip_n = score_with_unmodified_text2pts(s_insc_prompt, mask_norm)
        tx_acc, tx_n = score_with_unmodified_text2pts(s_tight_xyxy, mask_norm)
        tp_acc, tp_n = score_with_unmodified_text2pts(s_tight_prompt, mask_norm)
        assert ix_acc == 1.0, f"Inscribed pure-255 rect failed to score 1.0 on q{i:02d}: {ix_acc}"

        per_question.append(
            {
                "question_id": i,
                "image": q_bbox[i]["image"],
                "category": q_bbox[i]["category"],
                "inscribed_px_xyxy": [int(ix0), int(iy0), int(ix1), int(iy1)],
                "tight_norm_minmax": [round(tx0, 6), round(tx1, 6), round(ty0, 6), round(ty1, 6)],
                "inscribed_xyxy_acc": round(ix_acc, 6),
                "inscribed_xyxy_pts": ix_n,
                "inscribed_prompt_acc": round(ip_acc, 6),
                "inscribed_prompt_pts": ip_n,
                "tight_xyxy_acc": round(tx_acc, 6),
                "tight_xyxy_pts": tx_n,
                "tight_prompt_acc": round(tp_acc, 6),
                "tight_prompt_pts": tp_n,
            }
        )

    source_sha256["where2place/masks_00_to_99_combined_manifest"] = mask_sha256_hasher.hexdigest()

    # 5. Execute the ACTUAL UNMODIFIED `robopoint/eval/summarize_vqa.py` CLI on all 4 answer files
    cli_outputs: Dict[str, Any] = {}
    with tempfile.TemporaryDirectory(prefix="robopoint_eval_") as tmpdir:
        tmp = Path(tmpdir)
        for key, rows in [
            ("inscribed_xyxy_order", ans_inscribed_xyxy),
            ("inscribed_prompt_order", ans_inscribed_prompt),
            ("tight_xyxy_order", ans_tight_xyxy),
            ("tight_prompt_order", ans_tight_prompt),
        ]:
            ans_path = tmp / f"{key}.jsonl"
            ans_path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
            proc = subprocess.run(
                [
                    sys.executable,
                    str(eval_script),
                    "--answer_file",
                    str(ans_path),
                    "--data_dir",
                    str(where2place_dir),
                    "--question_file",
                    "bbox_questions.jsonl",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            stdout_line = proc.stdout.strip()
            m_acc = re.search(r"Accuracy:\s*([0-9.]+)", stdout_line)
            assert m_acc is not None, f"Could not parse CLI stdout: {stdout_line!r}"
            cli_outputs[key] = {
                "stdout": stdout_line,
                "accuracy_float": float(m_acc.group(1)),
                "accuracy_pct_2dp": round(float(m_acc.group(1)) * 100.0, 2),
            }

        # Secondary check: verify `x0 = 0` integer + float others triggers TypeError & silent denominator drop in CLI
        x0_int_rows = [{"question_id": 0, "text": "(0.4625, 0.5500, 0.7188, 0.7937)"}, {"question_id": 1, "text": "(0, 0.7083, 0.7250, 0.8396)"}]
        x0_path = tmp / "x0_int_test.jsonl"
        x0_path.write_text("\n".join(json.dumps(r) for r in x0_int_rows) + "\n", encoding="utf-8")
        proc_x0 = subprocess.run(
            [
                sys.executable,
                str(eval_script),
                "--answer_file",
                str(x0_path),
                "--data_dir",
                str(where2place_dir),
                "--question_file",
                "bbox_questions.jsonl",
                "--num_questions",
                "2",
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        cli_outputs["secondary_x0_int_skip_demo_2q"] = {
            "stdout_lines": proc_x0.stdout.strip().splitlines(),
            "failed_parse_logged": "Failed to parse answer for question 1" in proc_x0.stdout,
        }

    # 6. Verify q03 clean 2-decimal example directly through unmodified text2pts
    m3 = np.array(Image.open(masks_dir / "03.jpg")) / 255.0
    q03_prompt_acc, q03_prompt_n = score_with_unmodified_text2pts("(0.75, 0.95, 0.25, 0.40)", m3)
    q03_xyxy_acc, q03_xyxy_n = score_with_unmodified_text2pts("(0.75, 0.25, 0.95, 0.40)", m3)
    assert q03_prompt_n == 0 and q03_prompt_acc == 0.0
    assert q03_xyxy_n == 9216 and q03_xyxy_acc == 1.0

    # 7. Split summary (all / seen / unseen)
    def split_summary(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
        n = len(rows)
        return {
            "n": n,
            "inscribed_xyxy_pct": round(sum(r["inscribed_xyxy_acc"] for r in rows) / n * 100.0, 2),
            "inscribed_prompt_pct": round(sum(r["inscribed_prompt_acc"] for r in rows) / n * 100.0, 2),
            "inscribed_prompt_empty_count": sum(r["inscribed_prompt_pts"] == 0 for r in rows),
            "inscribed_prompt_zero_acc_count": sum(r["inscribed_prompt_acc"] == 0.0 for r in rows),
            "tight_xyxy_pct": round(sum(r["tight_xyxy_acc"] for r in rows) / n * 100.0, 2),
            "tight_prompt_pct": round(sum(r["tight_prompt_acc"] for r in rows) / n * 100.0, 2),
            "tight_prompt_empty_count": sum(r["tight_prompt_pts"] == 0 for r in rows),
            "tight_prompt_zero_acc_count": sum(r["tight_prompt_acc"] == 0.0 for r in rows),
        }

    splits = {
        "all": split_summary(per_question),
        "seen": split_summary([r for r in per_question if r["category"] == "seen"]),
        "unseen_where2place_h": split_summary([r for r in per_question if r["category"] == "unseen"]),
    }

    # Verify split means match unmodified CLI stdout within 1e-6
    assert abs(splits["all"]["inscribed_xyxy_pct"] - cli_outputs["inscribed_xyxy_order"]["accuracy_pct_2dp"]) < 0.01
    assert abs(splits["all"]["inscribed_prompt_pct"] - cli_outputs["inscribed_prompt_order"]["accuracy_pct_2dp"]) < 0.01
    assert abs(splits["all"]["tight_xyxy_pct"] - cli_outputs["tight_xyxy_order"]["accuracy_pct_2dp"]) < 0.01
    assert abs(splits["all"]["tight_prompt_pct"] - cli_outputs["tight_prompt_order"]["accuracy_pct_2dp"]) < 0.01

    return {
        "pinned_versions": {
            "robopoint_repo_commit": PINNED_ROBOPOINT_COMMIT,
            "where2place_dataset_commit": PINNED_WHERE2PLACE_COMMIT,
        },
        "input_sha256": source_sha256,
        "bbox_questions_audit": {
            "total_questions": len(q_bbox),
            "questions_requesting_minx_maxx_miny_maxy": suffix_matches,
            "questions_requesting_minx_miny_maxx_maxy": xyxy_mentions,
            "categories": categories,
            "mask_dimensions_all_640x480": True,
        },
        "minimal_q03_two_decimal_example": {
            "question_id": 3,
            "image": "03.jpg",
            "category": q_bbox[3]["category"],
            "prompt_order_tuple": "(0.75, 0.95, 0.25, 0.40)",
            "prompt_order_pixels": q03_prompt_n,
            "prompt_order_accuracy_pct": round(q03_prompt_acc * 100.0, 2),
            "xyxy_order_tuple": "(0.75, 0.25, 0.95, 0.40)",
            "xyxy_order_pixels": q03_xyxy_n,
            "xyxy_order_accuracy_pct": round(q03_xyxy_acc * 100.0, 2),
        },
        "unmodified_summarize_vqa_cli_runs": cli_outputs,
        "split_summaries": splits,
        "notable_nonempty_misplaced_examples": [
            r for r in per_question if r["question_id"] in (3, 8, 59, 72, 90)
        ],
        "per_question_summary": per_question,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Verify RoboPoint Where2Place bbox_questions.jsonl vs summarize_vqa.py coordinate-order mismatch."
    )
    parser.add_argument("--robopoint-repo", type=Path, default=None, help="Path to local wentaoyuan/RoboPoint checkout")
    parser.add_argument("--where2place-dir", type=Path, default=None, help="Path to local wentao-yuan/where2place directory (with real masks/*.jpg)")
    parser.add_argument("--output-json", type=Path, default=None, help="Optional path to write full structured JSON report")
    args = parser.parse_args()

    offline = run_offline_checks()
    print("[OK] Offline unit checks passed (q03 empty slice 0 px vs 9216 px; q59 transposed slice; x0-int TypeError).")

    if args.robopoint_repo is None or args.where2place_dir is None:
        print(json.dumps(offline, indent=2, ensure_ascii=False))
        return 0

    full = run_full_audit(args.robopoint_repo, args.where2place_dir)
    report = {"offline_unit_checks": offline, "full_where2place_audit": full}

    cli = full["unmodified_summarize_vqa_cli_runs"]
    sp = full["split_summaries"]["all"]
    print(
        f"[OK] Unmodified summarize_vqa.py CLI (100 Where2Place masks):\n"
        f"     Pure-255 Inscribed Rect: xyxy={cli['inscribed_xyxy_order']['accuracy_pct_2dp']:.2f}% -> "
        f"prompt-order={cli['inscribed_prompt_order']['accuracy_pct_2dp']:.2f}% "
        f"(empty={sp['inscribed_prompt_empty_count']}/100)\n"
        f"     Tight GT BBox:           xyxy={cli['tight_xyxy_order']['accuracy_pct_2dp']:.2f}% -> "
        f"prompt-order={cli['tight_prompt_order']['accuracy_pct_2dp']:.2f}% "
        f"(empty={sp['tight_prompt_empty_count']}/100, zero={sp['tight_prompt_zero_acc_count']}/100)"
    )

    if args.output_json is not None:
        args.output_json.parent.mkdir(parents=True, exist_ok=True)
        args.output_json.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"[OK] Wrote structured report to {args.output_json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
