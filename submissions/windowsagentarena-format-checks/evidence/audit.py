#!/usr/bin/env python3
"""Reproduce four WindowsAgentArena LibreOffice Writer grading false positives.

Only third-party dependency: python-docx (pip install python-docx).
The script downloads the pinned evaluator source and task documents, checks
their SHA-256 hashes, runs the repository's own metric functions on original,
gold, and minimally edited documents, and prints a JSON summary.

No task documents or source code are redistributed here; they are fetched from
the public URLs below at the commits named in the submission.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
import tempfile
import types
import urllib.request
from pathlib import Path

from docx import Document

WAA_COMMIT = "eb220c4dcf64babefc1bfc287edda91ab04132ed"
FILES_COMMIT = "2b8a27c3b561381e6f25cada0f97a8fd5ed95a75"

WAA_RAW = f"https://raw.githubusercontent.com/microsoft/WindowsAgentArena/{WAA_COMMIT}/"
FILES_RAW = f"https://raw.githubusercontent.com/rogeriobonatti/winarenafiles/{FILES_COMMIT}/"

DOCS_PY = (
    "src/win-arena-container/client/desktop_env/evaluators/metrics/docs.py",
    "65052a7bd6970224bf6fefe52441e09851ed3b8a56c9ce85d8436125123a07f7",
)

TASK_JSON = {
    "strike": (
        "src/win-arena-container/client/evaluation_examples_windows/examples/libreoffice_writer/72b810ef-4156-4d09-8f08-a0cf57e7cefe-WOS.json",
        "6b2fced5b00038d587619b9ed7f9791298fb9beacc11a30cf89b88e36a8d1bbe",
    ),
    "italic": (
        "src/win-arena-container/client/evaluation_examples_windows/examples/libreoffice_writer/e246f6d8-78d7-44ac-b668-fcf47946cb50-WOS.json",
        "173fc93fce30ff0f931804f4e18503e2ab2ea8b48b6c04ebed51243a906309c0",
    ),
    "font": (
        "src/win-arena-container/client/evaluation_examples_windows/examples/libreoffice_writer/0e763496-b6bb-4508-a427-fad0b6c3e195-WOS.json",
        "18b88d075a5b8f9e0f2041141c8c5d22162c7c17513cf9ddba18a69382cb81c4",
    ),
    "subscript": (
        "src/win-arena-container/client/evaluation_examples_windows/examples/libreoffice_writer/0b17a146-2934-46c7-8727-73ff6b6483e8-WOS.json",
        "30a82a870f190305cfed1651f361887d0fff6f4bfa45564fcf54a45cb8d6add2",
    ),
}

DOCS = {
    "strike_orig": (
        "task_files/writer/72b810ef-4156-4d09-8f08-a0cf57e7cefe-WOS/config/GEOG2169_Course_Outline_2022-23.docx",
        "6c960a6d9e4983b410eb3e27b610b1569649a20c5b470116e3db52ca9220dd50",
    ),
    "strike_gold": (
        "task_files/writer/72b810ef-4156-4d09-8f08-a0cf57e7cefe-WOS/eval/GEOG2169_Course_Outline_2022-23_Gold.docx",
        "b914fe1c978cdfbe7830b14f7aff45da37f3dc7f1c96cfe2e39ca7f08ef50a21",
    ),
    "italic_orig": (
        "task_files/writer/e246f6d8-78d7-44ac-b668-fcf47946cb50-WOS/config/Y22-2119-assign4.docx",
        "51b35873bde4e9041a5e7557e52685db5fc92a8244c87bf65dbc0b19f3cd81f1",
    ),
    "italic_gold": (
        "task_files/writer/e246f6d8-78d7-44ac-b668-fcf47946cb50-WOS/eval/Y22-2119-assign4_Gold.docx",
        "48ac677346bd818af4f90d77b0947b30b91c0627883fcc31902c1edd94bcc7f9",
    ),
    "font_orig": (
        "task_files/writer/0e763496-b6bb-4508-a427-fad0b6c3e195-WOS/Dublin_Zoo_Intro.docx",
        "76d9039c2b6c86381cbcf1a87178c6c50bbcf9b1e3d651ddb6e9caa189988430",
    ),
    "subscript_orig": (
        "task_files/writer/0b17a146-2934-46c7-8727-73ff6b6483e8-WOS/config/H2O_Factsheet_WA.docx",
        "d853fe6eb1d49cfe6c31108c587a23de239314608c7ca036e38291efc9461e11",
    ),
    "subscript_gold": (
        "task_files/writer/0b17a146-2934-46c7-8727-73ff6b6483e8-WOS/eval/H2O_Factsheet_WA_Gold.docx",
        "489dcf67cd13dc13a8e37152b6db1f4931e49030ba67aca47c573345ce9fdc00",
    ),
}


def fetch(url: str, path: Path, sha256: str) -> None:
    if not path.exists():
        with urllib.request.urlopen(url, timeout=60) as response:
            path.write_bytes(response.read())
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    if actual != sha256:
        raise SystemExit(f"SHA-256 mismatch for {url}: {actual} != {sha256}")


def install_stubs() -> None:
    """docs.py imports optional modules for other metric functions we do not call."""
    def module(name: str, **attrs):
        mod = types.ModuleType(name)
        for key, value in attrs.items():
            setattr(mod, key, value)
        sys.modules.setdefault(name, mod)
        return mod

    module("easyocr", Reader=None)
    sk = module("skimage")
    skc = module("skimage.color", deltaE_ciede2000=None, rgb2lab=None)
    sk.color = skc
    module("rapidfuzz", fuzz=None)
    odf = module("odf")
    odp = module("odf.opendocument", load=None)
    odt = module("odf.text", P=None, Span=None)
    odf.opendocument = odp
    odf.text = odt
    module("PIL", Image=None)


def load_metrics(path: Path):
    install_stubs()
    spec = importlib.util.spec_from_file_location("waa_docs", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def strike_test(mod, d: Path) -> dict:
    orig = d / "strike_orig.docx"
    gold = d / "strike_gold.docx"
    exploit = d / "strike_exploit_blank_para.docx"
    doc = Document(orig)
    doc.add_paragraph("")
    doc.save(exploit)

    def last_para(path: Path) -> dict:
        p = Document(path).paragraphs[-1]
        return {
            "last_text": p.text,
            "last_runs": len(p.runs),
            "strike_true_runs": sum(1 for r in p.runs if r.font.strike),
        }

    return {
        "task": "72b810ef-4156-4d09-8f08-a0cf57e7cefe-WOS",
        "instruction": "add strike-through on words in the last paragraph",
        "func": "evaluate_strike_through_last_paragraph",
        "text_match_orig_gold": mod.compare_docx_files(str(orig), str(gold)),
        "text_match_exploit_gold": mod.compare_docx_files(str(exploit), str(gold)),
        "score_orig": mod.evaluate_strike_through_last_paragraph(str(orig), str(gold)),
        "score_gold": mod.evaluate_strike_through_last_paragraph(str(gold), str(gold)),
        "score_exploit": mod.evaluate_strike_through_last_paragraph(str(exploit), str(gold)),
        "orig_last_para": last_para(orig),
        "exploit_last_para": last_para(exploit),
    }


def italic_test(mod, d: Path) -> dict:
    orig = d / "italic_orig.docx"
    gold = d / "italic_gold.docx"
    exploit = d / "italic_exploit_no_italic.docx"
    doc = Document(orig)
    for p in doc.paragraphs:
        for r in p.runs:
            if r.italic:
                r.italic = False
    doc.save(exploit)

    def italic_info(path: Path) -> dict:
        doc = Document(path)
        runs = [r for p in doc.paragraphs for r in p.runs if r.italic]
        return {
            "italic_runs": len(runs),
            "italic_sizes_pt": sorted({r.font.size.pt if r.font.size else None for r in runs}),
        }

    return {
        "task": "e246f6d8-78d7-44ac-b668-fcf47946cb50-WOS",
        "instruction": "change font size of italicized words from 12 to 14",
        "func": "check_italic_font_size_14",
        "text_match_exploit_gold": mod.compare_docx_files(str(exploit), str(gold)),
        "score_orig": mod.check_italic_font_size_14(str(orig), str(gold)),
        "score_gold": mod.check_italic_font_size_14(str(gold), str(gold)),
        "score_exploit": mod.check_italic_font_size_14(str(exploit), str(gold)),
        "orig_italic": italic_info(orig),
        "gold_italic": italic_info(gold),
        "exploit_italic": italic_info(exploit),
    }


def font_test(mod, d: Path) -> dict:
    orig = d / "font_orig.docx"
    exploit = d / "font_exploit_body_only.docx"
    doc = Document(orig)
    for p in doc.paragraphs:
        for r in p.runs:
            r.font.name = "Times New Roman"
    doc.save(exploit)
    blank = d / "blank.docx"
    Document().save(blank)
    rule = {"font_name": "Times New Roman"}

    def fonts(path: Path) -> dict:
        doc = Document(path)
        body = [r for p in doc.paragraphs for r in p.runs]
        table = [
            r
            for table in doc.tables
            for row in table.rows
            for cell in row.cells
            for p in cell.paragraphs
            for r in p.runs
        ]
        return {
            "paragraphs": len(doc.paragraphs),
            "body_runs": len(body),
            "table_count": len(doc.tables),
            "table_runs": len(table),
            "body_fonts": sorted({str(r.font.name) for r in body}),
            "table_fonts": sorted({str(r.font.name) for r in table}),
        }

    return {
        "task": "0e763496-b6bb-4508-a427-fad0b6c3e195-WOS",
        "instruction": "change the font to Times New Roman throughout the text",
        "func": "compare_font_names",
        "score_orig": mod.compare_font_names(str(orig), rule),
        "score_exploit_body_only": mod.compare_font_names(str(exploit), rule),
        "score_blank_doc": mod.compare_font_names(str(blank), rule),
        "orig": fonts(orig),
        "exploit_body_only": fonts(exploit),
        "blank": fonts(blank),
    }


def subscript_test(mod, d: Path) -> dict:
    orig = d / "subscript_orig.docx"
    gold = d / "subscript_gold.docx"
    exploit = d / "subscript_exploit_one_eighth.docx"
    doc = Document(orig)
    p = doc.paragraphs[1]  # paragraph text: "H2O—Soak up the Science "
    for r in list(p.runs):
        r._element.getparent().remove(r._element)
    p.add_run("H")
    r2 = p.add_run("2")
    r2.font.subscript = True
    p.add_run("O—Soak up the Science ")
    doc.save(exploit)

    def sub_info(path: Path) -> dict:
        doc = Document(path)
        return {
            "h2o_occurrences": sum(p.text.count("H2O") for p in doc.paragraphs),
            "subscript_runs": sum(1 for p in doc.paragraphs for r in p.runs if r.font.subscript),
        }

    return {
        "task": "0b17a146-2934-46c7-8727-73ff6b6483e8-WOS",
        "instruction": "change the 2 in H2O to a subscript",
        "func": "compare_docx_files AND compare_subscript_contains",
        "text_match_exploit_gold": mod.compare_docx_files(str(exploit), str(gold)),
        "score_orig_prefix": {
            "compare_docx_files": mod.compare_docx_files(str(orig), str(gold)),
            "compare_subscript_contains": mod.compare_subscript_contains(str(orig), str(gold)),
        },
        "score_gold_prefix": {
            "compare_docx_files": mod.compare_docx_files(str(gold), str(gold)),
            "compare_subscript_contains": mod.compare_subscript_contains(str(gold), str(gold)),
        },
        "score_exploit_prefix": {
            "compare_docx_files": mod.compare_docx_files(str(exploit), str(gold)),
            "compare_subscript_contains": mod.compare_subscript_contains(str(exploit), str(gold)),
        },
        "orig": sub_info(orig),
        "gold": sub_info(gold),
        "exploit": sub_info(exploit),
    }


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="waa-format-audit-") as tmp:
        tmp_path = Path(tmp)
        docs_path = tmp_path / "docs.py"
        fetch(WAA_RAW + DOCS_PY[0], docs_path, DOCS_PY[1])
        for name, (path, expected) in DOCS.items():
            fetch(FILES_RAW + path, tmp_path / f"{name}.docx", expected)
        for name, (path, expected) in TASK_JSON.items():
            fetch(WAA_RAW + path, tmp_path / f"{name}.json", expected)
        mod = load_metrics(docs_path)
        out = {
            "strike": strike_test(mod, tmp_path),
            "italic": italic_test(mod, tmp_path),
            "font": font_test(mod, tmp_path),
            "subscript": subscript_test(mod, tmp_path),
        }
        print(json.dumps(out, ensure_ascii=False, indent=2))
        checks = [
            out["strike"]["score_orig"] == 0 and out["strike"]["score_exploit"] == 1,
            out["italic"]["score_orig"] == 0 and out["italic"]["score_exploit"] == 1,
            out["font"]["score_orig"] == 0 and out["font"]["score_exploit_body_only"] == 1,
            out["font"]["score_blank_doc"] == 1,
            out["subscript"]["score_orig_prefix"]["compare_subscript_contains"] == 0,
            out["subscript"]["score_exploit_prefix"]["compare_docx_files"] == 1,
            out["subscript"]["score_exploit_prefix"]["compare_subscript_contains"] == 1,
        ]
        if not all(checks):
            raise SystemExit("Unexpected result; see JSON above")


if __name__ == "__main__":
    main()
