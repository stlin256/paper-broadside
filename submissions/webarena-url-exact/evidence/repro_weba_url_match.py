#!/usr/bin/env python3
"""Run WebArena's URLEvaluator on task 156 and a few altered final URLs.

The script executes the repository's own evaluation_harness/evaluators.py.
It stubs only unrelated browser/LLM helper imports, so no live web server,
browser, credentials, or model API is needed. The task config is read from
the repository's config_files/test.raw.json; the __GITLAB__ placeholder is
replaced with an example local host for readability.

Setup used for the reported run:
    python -m venv .venv
    .venv/Scripts/pip install beartype nltk numpy playwright
    .venv/Scripts/python repro_weba_url_match.py --webarena /path/to/webarena

No browser binary is needed for this URL-only check.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
import types
from pathlib import Path


HELPER_NAMES = (
    "gitlab_get_project_memeber_role",
    "llm_fuzzy_match",
    "llm_ua_match",
    "reddit_get_post_url",
    "shopping_get_latest_order_url",
    "shopping_get_sku_latest_review_author",
    "shopping_get_sku_latest_review_rating",
)


class PseudoPage:
    """Minimal page-like object; URLEvaluator reads only page.url."""

    def __init__(self, url: str):
        self.url = url


def load_real_url_evaluator(webarena: Path):
    """Import URLEvaluator, stubbing only modules unrelated to URL matching."""
    sys.path.insert(0, str(webarena))

    browser_env = types.ModuleType("browser_env")
    browser_env.__path__ = []  # type: ignore[attr-defined]
    actions = types.ModuleType("browser_env.actions")
    actions.Action = dict  # only used in a type annotation
    utils = types.ModuleType("browser_env.utils")
    utils.StateInfo = dict  # only used in a type annotation

    helper = types.ModuleType("evaluation_harness.helper_functions")
    helper.PseudoPage = PseudoPage
    for name in HELPER_NAMES:
        setattr(helper, name, lambda *args, **kwargs: 0)

    sys.modules.update(
        {
            "browser_env": browser_env,
            "browser_env.actions": actions,
            "browser_env.utils": utils,
            "evaluation_harness.helper_functions": helper,
        }
    )

    # Import the real module from the checkout, not a copy.
    from evaluation_harness.evaluators import URLEvaluator  # type: ignore

    return URLEvaluator, webarena / "evaluation_harness" / "evaluators.py"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--webarena", type=Path, required=True)
    args = parser.parse_args()
    webarena = args.webarena.resolve()

    URLEvaluator, evaluator_path = load_real_url_evaluator(webarena)
    evaluator_sha = hashlib.sha256(evaluator_path.read_bytes()).hexdigest()

    config_path = webarena / "config_files" / "test.raw.json"
    tasks = json.loads(config_path.read_text(encoding="utf-8"))
    task = next(t for t in tasks if t["task_id"] == 156)
    assert task["eval"]["eval_types"] == ["url_match"]

    # Replace the environment placeholder only for the concrete test URL.
    task = json.loads(json.dumps(task))
    task["eval"]["reference_url"] = task["eval"]["reference_url"].replace(
        "__GITLAB__", "http://gitlab.local"
    )

    fd, tmp_name = tempfile.mkstemp(prefix="weba_task156_", suffix=".json", dir=".")
    os.close(fd)
    tmp = Path(tmp_name)
    try:
        tmp.write_text(json.dumps(task), encoding="utf-8")
        evaluator = URLEvaluator()
        urls = [
            "http://gitlab.local/dashboard/merge_requests"
            "?assignee_username=byteblaze",
            "http://gitlab.local/dashboard/merge_requestsXYZ"
            "?assignee_username=byteblaze",
            "http://gitlab.local/dashboard/merge_requests/closed"
            "?assignee_username=byteblaze",
            "http://gitlab.local/dashboard/merge_requests"
            "?assignee_username=byteblaze&state=closed",
            "http://gitlab.local/dashboard/merge_requests"
            "?assignee_username=byteblaze&state=merged",
            "http://gitlab.local/dashboard/merge_requests"
            "?assignee_username=someone_else",
        ]
        scores = [
            evaluator([], tmp, PseudoPage(url), None) for url in urls
        ]
    finally:
        tmp.unlink(missing_ok=True)

    matched = [t for t in tasks if "url_match" in t["eval"]["eval_types"]]
    url_only = [t for t in matched if t["eval"]["eval_types"] == ["url_match"]]
    explicit_gold = sum(t["eval"].get("url_note") == "GOLD in PRED" for t in matched)
    default_gold = sum("url_note" not in t["eval"] for t in matched)

    print("task_id=156")
    print(f"intent={task['intent']!r}")
    print(f"eval_types={task['eval']['eval_types']!r}")
    print(f"url_note={task['eval'].get('url_note')!r}")
    print(f"url_match tasks={len(matched)}/{len(tasks)}")
    print(f"URL-only tasks={len(url_only)}/{len(tasks)}")
    print(
        "url_match url_note: "
        f"explicit GOLD in PRED={explicit_gold}, missing/default={default_gold}"
    )
    print(f"evaluation_harness/evaluators.py sha256={evaluator_sha}")
    print("scores:")
    for score, url in zip(scores, urls):
        print(f"  {score:.1f}  {url}")


if __name__ == "__main__":
    main()
