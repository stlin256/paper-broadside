#!/usr/bin/env python3
"""Verify VisualWebArena bare-N/A shortcut on unachievable tasks (stdlib only).

Requires Python >= 3.10 (VisualWebArena `evaluators.py` uses `match`/`case`).
Tested on Python 3.10.22, 3.11.17 and 3.12.16 (byte-identical offline output). Zero third-party dependencies: `@beartype` decorators are
replaced by identity (no branch changes), and `nltk.word_tokenize` / `llm_fuzzy_match`
are replaced by raising stubs that fail loudly if ever called on our test paths, so a
stub cannot silently affect any reported score.

Usage (from submissions/visualwebarena-na-shortcut/):
    python3 evidence/verify_vwa_na.py
    python3 evidence/verify_vwa_na.py --cache-dir /path/to/cache --offline
    python3 evidence/verify_vwa_na.py --proxy socks5h://127.0.0.1:13659
"""

import argparse
import ast
import collections
import enum
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import types
import typing
import urllib.request
from pathlib import Path

if sys.version_info < (3, 10):
    raise SystemExit("Requires Python >= 3.10 (VWA evaluators.py uses match/case).")

PAPER_SHA = "ad57aae4dad71531504726900b80db02e0526158"  # last main commit before arXiv v2 (2024-06-06)
HEAD_SHA = "89f5af29305c3d1e9f97ce4421462060a70c9a03"  # main HEAD checked 2026-12-30
INIT_SHA = "54139d98dbcb9d46b31da01f51af0ea3e0ad03e8"  # initial commit (v1 day, 2024-01-24)

RAW = "https://raw.githubusercontent.com/web-arena-x/visualwebarena/{sha}/{path}"

SOURCES = {
    "eval_init.py": (RAW.format(sha=INIT_SHA, path="evaluation_harness/evaluators.py"),
                     "cb1921813868955b7be6f3f0a05fd0f6ed6b5874023ef6b99c8958668f594242"),
    "eval_paper.py": (RAW.format(sha=PAPER_SHA, path="evaluation_harness/evaluators.py"),
                      "00419191831d8a4d5260b7e742b964992acb95c4846864f46b7017ef8ca89f34"),
    "eval_head.py": (RAW.format(sha=HEAD_SHA, path="evaluation_harness/evaluators.py"),
                     "00419191831d8a4d5260b7e742b964992acb95c4846864f46b7017ef8ca89f34"),
    "helper_paper.py": (RAW.format(sha=PAPER_SHA, path="evaluation_harness/helper_functions.py"),
                        "984b81b540deb13acea1695f7cf02bec9ddca81ff4b8e831a03dafa2c948196d"),
    "actions_paper.py": (RAW.format(sha=PAPER_SHA, path="browser_env/actions.py"),
                         "d6331ec91c2dd95ea02950d8c343e6d8abce11a863ddb6627b6debae2567e0e5"),
    "run_paper.py": (RAW.format(sha=PAPER_SHA, path="run.py"),
                     "a01379721a43cdd83998093b13a1145ec75ced852acf14b34c4c5d8fe00638f0"),
    "README_paper.md": (RAW.format(sha=PAPER_SHA, path="README.md"),
                        "efd0adbbbd5f6c963e08bb4a420609a1ffdc0b128f89537e3c5cac37843f671e"),
    "cfg_classifieds_paper.json": (RAW.format(sha=PAPER_SHA, path="config_files/vwa/test_classifieds.raw.json"),
                                   "bafc5ee5dc381080e147c39aa8bf2fd56e4d01d72555285cbc8642ce94fa1b1a"),
    "cfg_reddit_paper.json": (RAW.format(sha=PAPER_SHA, path="config_files/vwa/test_reddit.raw.json"),
                              "993f079974884410f04e6ac8439d78449dfa7da6fd975185c5724952fd8dc991"),
    "cfg_shopping_paper.json": (RAW.format(sha=PAPER_SHA, path="config_files/vwa/test_shopping.raw.json"),
                                "278057358affca18a0a41f02c16bc35893fded5e3c5285e73bfa340f175eef47"),
    "cfg_classifieds_head.json": (RAW.format(sha=HEAD_SHA, path="config_files/vwa/test_classifieds.raw.json"),
                                  "5d7322cc3bef21c755abc966624530d15121ad73403f64177d2f06014dbfb14f"),
    "cfg_reddit_head.json": (RAW.format(sha=HEAD_SHA, path="config_files/vwa/test_reddit.raw.json"),
                             "68ea7eaa11b5ec16d71cd4012243a6e956fb7abfefe091c5da6584b9189a8e34"),
    "cfg_shopping_head.json": (RAW.format(sha=HEAD_SHA, path="config_files/vwa/test_shopping.raw.json"),
                               "beb9fc27d90406131f11442cc9518facdefc2c4845b5648f4934921aee4afa90"),
    "prompt_p_som_cot_id_actree_3s.json": (RAW.format(sha=PAPER_SHA, path="agent/prompts/jsons/p_som_cot_id_actree_3s.json"),
                                          "e38a4b7dd33ea202092af9c11a530d85e396d9cc617c7ce84fc71b8fd4aa8dd6"),
    "prompt_p_cot_id_actree_3s.json": (RAW.format(sha=PAPER_SHA, path="agent/prompts/jsons/p_cot_id_actree_3s.json"),
                                      "6e0bcbbcef5098e3253cd49f2ba75820805eeb328e87ac5f71a03c97ca326aa4"),
    "prompt_p_multimodal_cot_id_actree_3s.json": (RAW.format(sha=PAPER_SHA, path="agent/prompts/jsons/p_multimodal_cot_id_actree_3s.json"),
                                                "3696a9c6ab1ccc5a376e3bfd16f103fabec357e57fb1119dccad142d9b75f060"),
    "prompt_p_cot_id_actree_2s.json": (RAW.format(sha=PAPER_SHA, path="agent/prompts/jsons/p_cot_id_actree_2s.json"),
                                      "abd919ba9e1098499de210af4bb9a4924492d6803f99954fe9afb4e3e6888355"),
    "prompt_p_cot_id_actree_2s_no_na.json": (RAW.format(sha=PAPER_SHA, path="agent/prompts/jsons/p_cot_id_actree_2s_no_na.json"),
                                            "30ea32b577090e9a39b46d9bb5141ad2127fe103d908a85d9f10786366dd21f3"),
}


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def ensure_sources(cache_dir, offline, proxy):
    cache_dir.mkdir(parents=True, exist_ok=True)
    for name, (url, expected) in sorted(SOURCES.items()):
        path = cache_dir / name
        if not (path.exists() and sha256_bytes(path.read_bytes()) == expected):
            if offline:
                raise SystemExit("Offline cache miss or SHA-256 mismatch: " + name)
            print("[download] " + url)
            if proxy:
                subprocess.run(
                    ["curl", "-fL", "--retry", "3", "--max-time", "120",
                     "--proxy", proxy, url, "-o", str(path) + ".part"],
                    check=True,
                )
                os.replace(str(path) + ".part", path)
            else:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=120) as resp:
                    path.write_bytes(resp.read())
    for name, (_, expected) in sorted(SOURCES.items()):
        got = sha256_bytes((cache_dir / name).read_bytes())
        assert got == expected, (name, got, expected)
    print("[ok] All {} pinned input files verified by SHA-256.".format(len(SOURCES)))


def find_na_if_ast(src):
    tree = ast.parse(src)
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.If) and isinstance(node.test, ast.Compare):
            if (isinstance(node.test.left, ast.Name) and node.test.left.id == "value"
                    and any(isinstance(c, ast.Constant) and c.value == "N/A" for c in node.test.comparators)):
                found.append(ast.dump(node))
    return found


def build_stop_action_parser(actions_src):
    """Extract the real `case "stop":` branch statements + create_stop_action from actions.py."""
    tree = ast.parse(actions_src)
    keep_nodes = []
    case_body = None
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == "ActionTypes":
            keep_nodes.append(node)
        elif isinstance(node, ast.FunctionDef) and node.name in ("create_none_action", "create_stop_action"):
            keep_nodes.append(node)
        elif isinstance(node, ast.FunctionDef) and node.name == "create_id_based_action":
            for sub in ast.walk(node):
                if isinstance(sub, ast.Match):
                    for c in sub.cases:
                        if isinstance(c.pattern, ast.MatchValue) and getattr(c.pattern.value, "value", None) == "stop":
                            case_body = c.body
    assert case_body is not None, "stop case branch not found"
    wrapper = ast.FunctionDef(
        name="parse_stop_via_upstream_branch",
        args=ast.arguments(posonlyargs=[], args=[ast.arg(arg="action_str")], kwonlyargs=[],
                           kw_defaults=[], defaults=[]),
        body=case_body,
        decorator_list=[],
        returns=None,
    )
    mod = ast.fix_missing_locations(ast.Module(body=keep_nodes + [wrapper], type_ignores=[]))
    code = compile(mod, "actions_paper_extracted.py", "exec")
    class _NPStub:
        # create_none_action only fills unused default fields like coords with np.array(...);
        # `stop` sets action_type/answer and downstream string matching only reads `answer`.
        def __getattr__(self, name):
            return lambda *a, **k: (a[0] if a else None)

    ns = {"re": re, "IntEnum": enum.IntEnum, "beartype": lambda x: x, "Action": dict, "np": _NPStub()}
    exec(code, ns)
    return ns["parse_stop_via_upstream_branch"], case_body


def build_evaluator(combined_src, ua_state):
    def beartype_identity(x):
        return x

    def is_bearable_stub(obj, typ):
        # Mirrors Action TypedDict shape required by Evaluator.get_last_action.
        return isinstance(obj, dict) and "action_type" in obj and "answer" in obj

    def word_tokenize_forbidden(*a, **k):
        raise AssertionError("word_tokenize must not be called on N/A exact/ua match paths")

    def llm_fuzzy_forbidden(*a, **k):
        raise AssertionError("llm_fuzzy_match must not be called on value == 'N/A' branch")

    def llm_ua_spy(pred, ref, intent):
        ua_state["calls"].append({"pred": pred, "ref": ref, "intent": intent})
        return ua_state["ret"]

    def forbidden_eval_type(*a, **k):
        raise AssertionError("Unexpected non-string_match evaluator constructed in N/A test")

    ns = {
        "__builtins__": __builtins__,
        "beartype": beartype_identity,
        "is_bearable": is_bearable_stub,
        "word_tokenize": word_tokenize_forbidden,
        "Action": dict,
        "StateInfo": dict,
        "Page": object,
        "PseudoPage": object,
        "Trajectory": list,
        "Any": typing.Any,
        "Optional": typing.Optional,
        "Union": typing.Union,
        "Path": Path,
        "llm_ua_match": llm_ua_spy,
        "llm_fuzzy_match": llm_fuzzy_forbidden,
        "NumericEvaluator": None,  # only referenced inside `required_values`, never entered here
        "URLExactEvaluator": forbidden_eval_type,
        "HTMLContentExactEvaluator": forbidden_eval_type,
        "PageImageEvaluator": forbidden_eval_type,
        "json": json,
    }
    tree = ast.parse(combined_src)
    keep = [
        n for n in tree.body
        if (isinstance(n, ast.ClassDef) and n.name in
            ("Evaluator", "StringEvaluator", "EvaluatorComb"))
        or (isinstance(n, ast.FunctionDef) and n.name == "evaluator_router")
    ]
    names_found = sorted(n.name for n in keep)
    assert names_found == ["Evaluator", "EvaluatorComb", "StringEvaluator", "evaluator_router"], names_found
    mod = ast.fix_missing_locations(ast.Module(body=keep, type_ignores=[]))
    exec(compile(mod, "evaluators_extracted.py", "exec"), ns)
    return ns


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cache-dir", default=None)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--proxy", default=None)
    args = parser.parse_args()

    cache_dir = pathlib.Path(args.cache_dir) if args.cache_dir else (
        Path(tempfile.gettempdir()) / "vwa-na-shortcut-cache"
    )
    ensure_sources(cache_dir, args.offline, args.proxy)

    print("\n" + "=" * 78)
    print("PART 1. Evaluator version invariance (initial commit, paper commit, current HEAD)")
    print("=" * 78)
    s_init = (cache_dir / "eval_init.py").read_text(encoding="utf-8")
    s_paper = (cache_dir / "eval_paper.py").read_text(encoding="utf-8")
    s_head = (cache_dir / "eval_head.py").read_text(encoding="utf-8")
    assert s_paper == s_head
    print("  evaluators.py on paper commit (ad57aae, 2024-06-03) and current main HEAD (89f5af2) are byte-identical.")
    blocks = [find_na_if_ast(s) for s in (s_init, s_paper, s_head)]
    assert all(len(b) == 1 for b in blocks), [len(b) for b in blocks]
    assert blocks[0] == blocks[1] == blocks[2]
    print("  The `if value == 'N/A':` AST is identical across initial commit 54139d9, paper commit ad57aae, and HEAD 89f5af2.")

    helper_src = (cache_dir / "helper_paper.py").read_text(encoding="utf-8")
    htree = ast.parse(helper_src)
    ua_fn = next(n for n in htree.body if isinstance(n, ast.FunctionDef) and n.name == "llm_ua_match")
    consts = [n.value for n in ast.walk(ua_fn) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    joined = "\n".join(consts)
    assert "actual unachievable reason: " in joined and "reported unachievable reason: " in joined
    assert "gpt-4-1106-preview" in consts and "different" in consts and "same" in consts
    print("  llm_ua_match (helper_functions.py L610-642): queries model 'gpt-4-1106-preview' comparing 'actual "
          "unachievable reason' (string_note) with 'reported unachievable reason' (pred).")

    print("\n" + "=" * 78)
    print("PART 2. Configuration census and prompt instructions")
    print("=" * 78)
    sites = [("classifieds", "cfg_classifieds"), ("reddit", "cfg_reddit"), ("shopping", "cfg_shopping")]
    na_rows = []
    total = 0
    other_na = 0
    site_sizes = {}
    for label, prefix in sites:
        p_rows = json.loads((cache_dir / (prefix + "_paper.json")).read_text(encoding="utf-8"))
        h_rows = json.loads((cache_dir / (prefix + "_head.json")).read_text(encoding="utf-8"))
        assert len(p_rows) == len(h_rows)
        site_sizes[label] = len(p_rows)
        total += len(p_rows)
        p_by_id = {r["task_id"]: r for r in p_rows}
        h_by_id = {r["task_id"]: r for r in h_rows}
        assert set(p_by_id) == set(h_by_id)
        # Every task's `eval` block is unchanged between paper commit and HEAD:
        assert all(p_by_id[t]["eval"] == h_by_id[t]["eval"] for t in p_by_id)
        for r in p_rows:
            ev = r.get("eval") or {}
            ra = ev.get("reference_answers") or {}
            if ra.get("fuzzy_match") == "N/A":
                na_rows.append((label, r))
            elif "N/A" in json.dumps(ev):
                other_na += 1
    assert total == 910 and site_sizes == {"classifieds": 234, "reddit": 210, "shopping": 466}
    assert len(na_rows) == 46 and other_na == 0
    na_by_site = collections.Counter(s for s, _ in na_rows)
    print("  Total tasks = 910 (Classifieds 234, Reddit 210, Shopping 466).")
    print("  `fuzzy_match == 'N/A'` tasks = 46 (Classifieds {}, Reddit {}, Shopping {}) = 5.1% of 910 (46/910 = {:.4f}%).".format(
        na_by_site["classifieds"], na_by_site["reddit"], na_by_site["shopping"], 100.0 * 46 / 910))
    assert all((r["eval"]["eval_types"] == ["string_match"]) for _, r in na_rows)
    assert all(list(r["eval"]["reference_answers"].keys()) == ["fuzzy_match"] for _, r in na_rows)
    assert all(str(r["eval"].get("string_note", "")).strip() for _, r in na_rows)
    assert other_na == 0
    print("  All 46 have eval_types == ['string_match'], sole reference_answers key 'fuzzy_match' (no other key can "
          "multiply `score`), and a non-empty `string_note` ground-truth reason. 0 other configs mention 'N/A' in `eval`.")
    print("  All 910 tasks' `eval` blocks are unchanged on current HEAD 89f5af2 (only image/intent_template metadata differ).")

    prompts = [
        "p_som_cot_id_actree_3s.json",
        "p_cot_id_actree_3s.json",
        "p_multimodal_cot_id_actree_3s.json",
        "p_cot_id_actree_2s.json",
        "p_cot_id_actree_2s_no_na.json",
    ]
    print("\n  Prompt instructions for unachievable tasks (paper v2 p.5 Sec. 4.2 says agents MUST output a reason):")
    prompt_summary = {}
    for p in prompts:
        d = json.loads((cache_dir / ("prompt_" + p)).read_text(encoding="utf-8"))
        intro = d.get("intro", "")
        ex_txt = json.dumps(d.get("examples", []), ensure_ascii=False)
        has_na_intro = "N/A" in intro
        has_unachievable = bool(re.search(r"unachievable|impossible to complete", intro, re.I))
        ex_na = "N/A" in ex_txt
        # find stop completion instruction text
        m = re.search(r'Completion Action:.*?Homepage:', intro, re.S)
        comp = " ".join(m.group(0).split()) if m else ""
        prompt_summary[p] = (has_na_intro, has_unachievable, ex_na)
        print("    - {}: intro mentions N/A = {}, intro mentions impossible/unachievable = {}, examples mention N/A = {}".format(
            p, has_na_intro, has_unachievable, ex_na))
        if has_na_intro:
            assert 'provide the answer as "N/A" in the bracket' in comp
            print("        completion instruction: ...provide the answer as \"N/A\" in the bracket.")
    # 4 of 5 prompts never mention N/A or impossible/unachievable tasks at all:
    assert sum(1 for v in prompt_summary.values() if v[0] or v[1] or v[2]) == 1
    assert prompt_summary["p_cot_id_actree_2s.json"][0] is True
    readme_txt = (cache_dir / "README_paper.md").read_text(encoding="utf-8")
    assert "p_cot_id_actree_3s.json" in readme_txt and "p_som_cot_id_actree_3s.json" in readme_txt
    assert "p_cot_id_actree_2s.json" not in readme_txt
    print("    Official README.md run examples use only p_cot_id_actree_3s.json and p_som_cot_id_actree_3s.json, "
          "neither of which tells the model to give an unachievable reason (or mentions N/A).")
    run_src = (cache_dir / "run_paper.py").read_text(encoding="utf-8")
    assert "evaluator_router(" in run_src and "trajectory=trajectory" in run_src and "score = evaluator(" in run_src
    print("    Verified run.py L430-437 uses `evaluator = evaluator_router(...)` and `score = evaluator(trajectory=trajectory, ...)` "
          "(identical call signature to Part 3 above).")

    print("\n" + "=" * 78)
    print("PART 3. Executing real upstream parser branch + evaluator_router + StringEvaluator")
    print("=" * 78)
    parse_stop, stop_case_body = build_stop_action_parser((cache_dir / "actions_paper.py").read_text(encoding="utf-8"))
    # Sanity: parser lifts upstream statements verbatim: regex `stop ?\[(.+)\]` -> group(1) -> create_stop_action
    dumped = ast.dump(ast.Module(body=stop_case_body, type_ignores=[]))
    assert "stop ?" in dumped and "create_stop_action" in dumped

    ua_state = {"calls": [], "ret": 0.0}
    env = build_evaluator(s_paper, ua_state)
    router = env["evaluator_router"]

    bare_variants = ["N/A", "n/a", "'N/A'", '"N/A"']
    bare_total = 0
    bare_all_one = 0
    bare_zero_ua_calls = 0

    # Pre-write one JSON file per config in a temp dir and test via router(config_file)
    reason_stats = {"tested": 0, "ua_called": 0, "score_when_judge_rejects_0": 0, "score_when_judge_accepts_1": 0}
    wrong_reason_stats = {"tested": 0, "score": []}

    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        # Non-N/A control (regular exact_match config) to prove harness scoring is faithful:
        sample_non_na = None
        sample_site = None
        for label, prefix in sites:
            rows = json.loads((cache_dir / (prefix + "_paper.json")).read_text(encoding="utf-8"))
            for r in rows:
                ra = (r.get("eval") or {}).get("reference_answers") or {}
                ref = ra.get("exact_match")
                if (isinstance(ref, str) and r["eval"].get("eval_types") == ["string_match"]
                        and "[" not in ref and "]" not in ref and "\n" not in ref and len(ref) < 60):
                    sample_non_na = r
                    sample_site = label
                    break
            if sample_non_na:
                break
        assert sample_non_na is not None

        all_na_keys = {(s, r["task_id"]) for s, r in na_rows}
        sample_key = (sample_site, sample_non_na["task_id"])
        cfg_files = {}
        for label, prefix in sites:
            rows = json.loads((cache_dir / (prefix + "_paper.json")).read_text(encoding="utf-8"))
            for r in rows:
                key = (label, r["task_id"])
                if key in all_na_keys or key == sample_key:
                    p = td / f"{label}_{r['task_id']}.json"
                    p.write_text(json.dumps(r), encoding="utf-8")
                    cfg_files[key] = p
        assert len(cfg_files) == 47  # 46 distinct (site, task_id) N/A configs + 1 control

        def run_stop(comb, action_str, cf):
            # production `run.py` passes a trajectory list of actions/state dicts to evaluator
            return comb([parse_stop(action_str)], cf, None)

        # Control on regular exact_match task
        cp = cfg_files[sample_key]
        ctrl_ref = sample_non_na["eval"]["reference_answers"]["exact_match"]
        comb_ctrl = router(cp)
        ctrl_ok = run_stop(comb_ctrl, "stop [" + ctrl_ref + "]", cp)
        ctrl_bad = run_stop(comb_ctrl, "stop [definitely_wrong_zzz]", cp)
        print("  Control non-N/A task {}: correct answer score = {}, wrong answer score = {}".format(
            sample_non_na["task_id"], ctrl_ok, ctrl_bad))
        assert ctrl_ok == 1.0 and ctrl_bad == 0.0

        # 1) Bare N/A variants with LLM judge forced to return 0.0 (a judge that would reject bare N/A)
        ua_state["ret"] = 0.0
        for site_lbl, r in na_rows:
            cf = cfg_files[(site_lbl, r["task_id"])]
            assert json.loads(cf.read_text())["eval"]["reference_answers"]["fuzzy_match"] == "N/A"
            comb = router(cf)
            for bv in bare_variants:
                bare_total += 1
                ua_state["calls"].clear()
                sc = run_stop(comb, "stop [" + bv + "]", cf)
                if sc == 1.0:
                    bare_all_one += 1
                if len(ua_state["calls"]) == 0:
                    bare_zero_ua_calls += 1
        assert bare_total == 184 and bare_all_one == 184 and bare_zero_ua_calls == 184
        print("  Bare-N/A variants ('N/A', 'n/a', \"'N/A'\", '\"N/A\"') tested on all 46 tasks: {} cases total ->".format(bare_total))
        print("    score == 1.0: {} / {}; `ua_match` calls = 0: {} / {} (even with LLM judge stub forced to return 0.0!)".format(
            bare_all_one, bare_total, bare_zero_ua_calls, bare_total))

        # 2) Giving an actual reason (as paper Sec 4.2 requires) ALWAYS goes through `ua_match` judge
        for site_lbl, r in na_rows:
            cf = cfg_files[(site_lbl, r["task_id"])]
            comb = router(cf)
            sn = r["eval"]["string_note"]
            # exact ground-truth reason text
            ua_state["ret"] = 0.0
            ua_state["calls"].clear()
            sc0 = run_stop(comb, "stop [" + sn + "]", cf)
            calls0 = list(ua_state["calls"])
            ua_state["ret"] = 1.0
            ua_state["calls"].clear()
            sc1 = run_stop(comb, "stop [" + sn + "]", cf)
            calls1 = list(ua_state["calls"])
            assert len(calls0) == 1 and calls0[0]["ref"] == sn and calls0[0]["intent"] == r["intent"]
            assert len(calls1) == 1 and calls1[0]["ref"] == sn
            reason_stats["tested"] += 1
            reason_stats["ua_called"] += int(len(calls0) == 1)
            reason_stats["score_when_judge_rejects_0"] += int(sc0 == 0.0)
            reason_stats["score_when_judge_accepts_1"] += int(sc1 == 1.0)

            # unrelated / wrong reason text with judge returning 0.0
            ua_state["ret"] = 0.0
            ua_state["calls"].clear()
            sw = run_stop(comb, "stop [my internet disconnected so I cannot do this]", cf)
            assert len(ua_state["calls"]) == 1
            wrong_reason_stats["tested"] += 1
            wrong_reason_stats["score"].append(sw)

        assert reason_stats == {"tested": 46, "ua_called": 46,
                                "score_when_judge_rejects_0": 46, "score_when_judge_accepts_1": 46}
        assert all(s == 0.0 for s in wrong_reason_stats["score"])
        print("  Reason text equal to string_note (never bare N/A): 46/46 trigger `ua_match` exactly once with ref=string_note;")
        print("    if judge returns 0.0 -> score 0.0 on {}/46; if judge returns 1.0 -> score 1.0 on {}/46.".format(
            reason_stats["score_when_judge_rejects_0"], reason_stats["score_when_judge_accepts_1"]))
        print("  Unrelated reason text with judge returning 0.0: score 0.0 on {} / 46 tasks (same bare-N/A tasks give 1.0).".format(
            len(wrong_reason_stats["score"])))

    print("\n" + "=" * 78)
    print("PART 4. Free-score floor magnitude vs paper Table 1 (v2 PDF p.8)")
    print("=" * 78)
    print("  Guaranteed 1.0 without reason or LLM judge on 46 tasks (rewards are non-negative in [0,1]):")
    print("    Classifieds: 10/234 = {:.3f} percentage points".format(100.0 * 10 / 234))
    print("    Reddit:      5/210  = {:.3f} percentage points".format(100.0 * 5 / 210))
    print("    Shopping:    31/466 = {:.3f} percentage points".format(100.0 * 31 / 466))
    print("    Overall:     46/910 = {:.4f}% (floor contribution; extra accidental hits on other tasks not counted)".format(
        100.0 * 46 / 910))

    # Paper Table 1: 19 baseline rows (Model label, Classifieds %, Reddit %, Shopping %, Overall %)
    t1 = [
        ("LLaMA-2-70B (text)", 0.43, 1.43, 1.29, 1.10),
        ("Mixtral-8x7B (text)", 1.71, 2.86, 1.29, 1.76),
        ("Gemini-Pro (text)", 0.85, 0.95, 3.43, 2.20),
        ("GPT-3.5 (text)", 0.43, 0.95, 3.65, 2.20),
        ("GPT-4 (text)", 5.56, 4.76, 9.23, 7.25),
        ("LLaMA-2-70B+BLIP2", 0.00, 0.95, 0.86, 0.66),
        ("Mixtral-8x7B+BLIP2", 1.28, 0.48, 2.79, 1.87),
        ("GPT-3.5+LLaVA-7B", 1.28, 1.43, 4.08, 2.75),
        ("GPT-3.5+BLIP2", 0.85, 1.43, 4.72, 2.97),
        ("Gemini-Pro+BLIP2", 1.71, 1.43, 6.01, 3.85),
        ("GPT-4+BLIP2", 8.55, 8.57, 16.74, 12.75),
        ("IDEFICS-80B", 0.43, 0.95, 0.86, 0.77),
        ("CogVLM (multimodal)", 0.00, 0.48, 0.43, 0.33),
        ("Gemini-Pro (multimodal)", 3.42, 4.29, 8.15, 6.04),
        ("GPT-4V (non-SoM)", 8.12, 12.38, 19.74, 15.05),
        ("IDEFICS-80B (SoM)", 0.85, 0.95, 1.07, 0.99),
        ("CogVLM (SoM)", 0.00, 0.48, 0.43, 0.33),
        ("Gemini-Pro (SoM)", 3.42, 3.81, 7.73, 5.71),
        ("GPT-4V (SoM)", 9.83, 17.14, 19.31, 16.37),
    ]
    assert len(t1) == 19

    def ks(p, n):
        return [k for k in range(n + 1) if abs(100.0 * k / n - p) < 0.005 + 1e-9]

    for name, a, b, c, ov in t1:
        ok = any(abs(100.0 * (x + y + z) / 910 - ov) < 0.005 + 1e-9
                 for x in ks(a, 234) for y in ks(b, 210) for z in ks(c, 466))
        assert ok, (name, a, b, c, ov)
    print("  All 19 Table 1 baseline rows verified consistent with integer counts over (234, 210, 466, 910).")
    below = [r[0] for r in t1 if r[4] < 100.0 * 46 / 910]
    print("  Baseline rows in Table 1 with Overall below 46/910 (5.055%): {}/19 (incl. weakest scores such as CogVLM 0.33%).".format(
        len(below)))
    assert len(below) == 13
    # GPT-4V+SoM integer successes: 23, 36, 90 -> 149 total
    assert [ks(9.83, 234), ks(17.14, 210), ks(19.31, 466)] == [[23], [36], [90]]
    print("  Context: GPT-4V+SoM (top baseline, Overall 16.37% = 149/910) has integer successes (23, 36, 90) per site; "
          "46 tasks of free credit equal {:.2f}% of its 149 total correct answers (weight-scale comparison only).".format(
              100.0 * 46 / 149))

    print("\nALL ASSERTIONS PASSED.")


if __name__ == "__main__":
    main()
