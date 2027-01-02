#!/usr/bin/env python3
"""Run the pinned CLIPScore scoring path on synthetic embeddings, not CLIP itself."""

import argparse
import ast
import collections
import json
import math
import os
import sys
import warnings
from contextlib import redirect_stdout
from fractions import Fraction
from hashlib import sha256
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from packaging import version


SOURCE_SHA256 = "203b63b680b6a5207ebc7b169a4cce164221a76e8d0adb78e8f6bd4220dfce72"
FUNCTIONS = {"parse_args", "get_clip_score", "get_refonlyclipscore", "main"}
# second reference cosine, expected paper result, expected upstream result
CASES = {
    "mixed": (0.25, 1 / 3, 1 / 3),
    "zero": (0.0, 0.0, 0.0),
    "all_negative": (-0.25, 0.0, -1.0),
}


def embedding(cosine):
    """A unit vector with this cosine against candidate e1."""
    result = np.zeros(512, dtype=np.float32)
    result[:2] = (cosine, math.sqrt(1 - cosine**2))
    return result


def paper_score(second_cosine):
    x = Fraction(5, 2) * max(0, Fraction(1, 5))
    y = max(0, Fraction(-1, 2), Fraction(second_cosine))
    return float(2 * x * y / (x + y))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="pinned upstream clipscore.py")
    source = parser.parse_args().source
    raw = source.read_bytes()
    if sha256(raw).hexdigest() != SOURCE_SHA256:
        parser.error("upstream source SHA-256 mismatch")
    if version.parse(np.__version__) < version.parse("1.21"):
        parser.error("this fixture runs the NumPy >= 1.21 path")
    tree = ast.parse(raw, filename=str(source))
    selected = [
        node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in FUNCTIONS
    ]
    assert len(selected) == len(FUNCTIONS)

    captions = {"candidate": embedding(1), "first_ref": embedding(-0.5)}
    captions.update({f"second_{key}": embedding(cosine) for key, (cosine, _, _) in CASES.items()})
    model = SimpleNamespace(eval=lambda: None)
    scope = dict(
        argparse=argparse,
        clip=SimpleNamespace(load=lambda *a, **kw: (model, None)),
        torch=SimpleNamespace(cuda=SimpleNamespace(is_available=lambda: False)),
        np=np,
        tqdm=SimpleNamespace(tqdm=lambda it: it),
        os=os,
        pathlib=SimpleNamespace(Path=Path),
        collections=collections,
        json=json,
        version=version,
        warnings=warnings,
        extract_all_captions=lambda texts, *_: np.stack([captions[t] for t in texts]),
        extract_all_images=lambda paths, *a, **kw: np.stack([embedding(0.2) for _ in paths]),
    )
    # Load only the scoring functions from the exact file: no upstream imports,
    # weight loads, or dataset/CLIP execution. Function bodies are not rewritten.
    exec(compile(ast.Module(body=selected, type_ignores=[]), str(source), "exec"), scope)

    output = StringIO()
    with TemporaryDirectory() as folder:
        folder = Path(folder)
        images = folder / "images"
        images.mkdir()
        for key in CASES:
            (images / f"{key}.png").touch()  # filenames only; no image is decoded
        candidates = folder / "candidates.json"
        refs = folder / "refs.json"
        result = folder / "scores.json"
        candidates.write_text(json.dumps({key: "candidate" for key in CASES}), encoding="utf-8")
        refs.write_text(
            json.dumps({key: ["first_ref", f"second_{key}"] for key in CASES}), encoding="utf-8"
        )
        argv = [
            str(source), str(candidates), str(images),
            "--references_json", str(refs),
            "--compute_other_ref_metrics", "0",
            "--save_per_instance", str(result),
        ]
        with (
            patch.object(sys, "argv", argv),
            redirect_stdout(output),
            warnings.catch_warnings(record=True) as logged,
        ):
            warnings.simplefilter("always")
            scope["main"]()
        scores = json.loads(result.read_text(encoding="utf-8"))

    messages = [str(item.message) for item in logged]
    assert len(messages) == 3 and sum("CLIP runs in full float32 on CPU" in m for m in messages) == 1
    assert sum("new numpy normalization" in m for m in messages) == 2
    print(f"Python {sys.version.split()[0]}, NumPy {np.__version__}; synthetic float32")
    print(f"Upstream SHA-256: {SOURCE_SHA256}")
    print("Expected upstream warnings: CPU mode (1), NumPy normalization (2)")
    assert scores.keys() == CASES.keys()
    for key, (cosine, expected_paper, expected_upstream) in CASES.items():
        x = scores[key]["CLIPScore"]
        observed = scores[key]["RefCLIPScore"]
        predicted_paper = paper_score(cosine)
        assert predicted_paper == expected_paper
        assert math.isclose(x, 0.5, abs_tol=1e-6, rel_tol=0)
        assert math.isclose(observed, expected_upstream, abs_tol=1e-6, rel_tol=0)
        print(
            f"{key:12} refs=(-0.50, {cosine:+.2f}) CLIPScore={x:.6f} "
            f"paper={predicted_paper:.6f} upstream={observed:.6f}"
        )
    print("Upstream CLI corpus summaries (synthetic 3 rows):")
    print(output.getvalue().strip())


if __name__ == "__main__":
    main()
