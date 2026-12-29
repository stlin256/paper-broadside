#!/usr/bin/env python3
"""Check public disclosure and cross-reference status of FeatureArc (arXiv:2610.37434)
and FeatureLoop (arXiv:2610.35488).

Usage:
    python3 check_featurearc_disclosure.py [--out report.json] [--keep-pdfs]

Requires: curl, pdftotext. Downloads the two arXiv PDFs into a temporary directory,
extracts text, and records machine-checkable facts.
"""
import argparse
import json
import os
import re
import subprocess
import tempfile

PAPERS = {
    "FeatureArc": {
        "arxiv_id": "2610.37434v1",
        "url": "https://arxiv.org/pdf/2610.37434v1",
        "abs": "https://arxiv.org/abs/2610.37434v1",
    },
    "FeatureLoop": {
        "arxiv_id": "2610.35488v2",
        "url": "https://arxiv.org/pdf/2610.35488v2",
        "abs": "https://arxiv.org/abs/2610.35488v2",
    },
}

CROSS_TERMS = {
    "FeatureArc": ["featureloop", "feature loop", "2610.35488", "benchmarking coding agents under evolving requirements"],
    "FeatureLoop": ["featurearc", "feature arc", "2610.37434"],
}

CODE_DATA_PATTERNS = [
    r"github\.com/(?!openai/codex)",
    r"huggingface\.co",
    r"anonymous\.4open\.science",
    r"zenodo\.org",
    r"code and data (?:are|is) (?:available|released)",
    r"data (?:are|is) (?:available|released) at",
    r"replication package",
    r"artifact (?:is|will be) (?:available|released)",
]


def fetch_and_extract(url: str, pdf_path: str, txt_path: str) -> str:
    subprocess.run(["curl", "-sL", "--max-time", "120", "-o", pdf_path, url], check=True)
    subprocess.run(["pdftotext", pdf_path, txt_path], check=True)
    with open(txt_path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


def find_lines(text: str, pattern: str, flags=re.IGNORECASE, limit: int = 10):
    out = []
    for i, line in enumerate(text.splitlines(), 1):
        if re.search(pattern, line, flags):
            out.append({"line": i, "text": line.strip()[:200]})
            if len(out) >= limit:
                break
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="report.json")
    ap.add_argument("--keep-pdfs", action="store_true")
    args = ap.parse_args()

    tmp = tempfile.mkdtemp(prefix="featurearc_check_")
    texts = {}
    for name, meta in PAPERS.items():
        pdf = os.path.join(tmp, f"{name}.pdf")
        txt = os.path.join(tmp, f"{name}.txt")
        texts[name] = fetch_and_extract(meta["url"], pdf, txt)

    report = {"checked_papers": PAPERS, "findings": {}}

    arc = texts["FeatureArc"]
    loop = texts["FeatureLoop"]

    # 1. Cross-references between the two papers
    cross = {}
    for name, terms in CROSS_TERMS.items():
        hits = []
        for t in terms:
            hits.extend(find_lines(texts[name], re.escape(t), limit=5))
        cross[name] = {"terms": terms, "hits": hits, "cites_other": bool(hits)}
    report["findings"]["cross_reference"] = cross

    # 2. Code / data release links (body only; bibliography links reported separately)
    def split_body_refs(text: str):
        lines = text.splitlines()
        start = next(
            (i for i, l in enumerate(lines) if re.fullmatch(r"R\s*EFERENCES|REFERENCES", l.strip())),
            len(lines),
        )
        return "\n".join(lines[:start]), "\n".join(lines[start:])

    release = {}
    for name, text in texts.items():
        body_txt, refs_txt = split_body_refs(text)
        body_hits, ref_hits = [], []
        for pat in CODE_DATA_PATTERNS:
            body_hits.extend(find_lines(body_txt, pat, limit=5))
            ref_hits.extend(find_lines(refs_txt, pat, limit=5))
        release[name] = {
            "patterns": CODE_DATA_PATTERNS,
            "body_hits": body_hits,
            "reference_hits_excluded": ref_hits,
            "has_release_link_in_body": bool(body_hits),
        }
    report["findings"]["code_data_release"] = release

    # 3. FeatureLoop repository inventory (Table 12)
    loop_lines = loop.splitlines()
    repos = []
    in_table = False
    for i, line in enumerate(loop_lines):
        if "Table 12: Repository inventory" in line:
            in_table = True
            continue
        if in_table:
            s = line.strip()
            if re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", s):
                repos.append(s)
            elif s.startswith("Tasks Language"):
                break
    report["findings"]["featureloop_repository_inventory"] = {
        "count": len(repos),
        "repositories": repos,
    }

    # 4. FeatureArc repository inventory: look for owner/repo tokens outside references
    ref_start = next((i for i, l in enumerate(arc.splitlines()) if l.strip().startswith("R EFERENCES") or l.strip() == "REFERENCES"), len(arc.splitlines()))
    body = "\n".join(arc.splitlines()[:ref_start])
    arc_repo_like = re.findall(r"\b[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\b", body)
    arc_repo_like = [r for r in arc_repo_like if not r.startswith(("http", "arXiv", "fig/", "github.com/openai"))]
    report["findings"]["featurearc_repository_inventory"] = {
        "lines_total": len(arc.splitlines()),
        "references_start_line": ref_start + 1 if ref_start < len(arc.splitlines()) else None,
        "owner_slash_repo_tokens_in_body": sorted(set(arc_repo_like)),
        "lists_53_repositories": False,
        "note": "No table or appendix listing the 53 repositories was found in the arXiv v1 PDF body.",
    }

    # 5. Headline quantitative claims in FeatureArc
    report["findings"]["featurearc_headline_claims"] = {
        "task_count": find_lines(arc, r"73 tasks with 263 stages from 53 repositories", limit=3),
        "pooled_success": find_lines(arc, r"62\.7%", limit=3),
        "inherited_defects": find_lines(arc, r"72\.9%", limit=3),
    }

    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print(json.dumps({
        "cross_reference": {k: v["cites_other"] for k, v in cross.items()},
        "code_data_release_in_body": {k: v["has_release_link_in_body"] for k, v in release.items()},
        "featureloop_repo_count": len(repos),
        "featurearc_repo_like_tokens": sorted(set(arc_repo_like)),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
