#!/usr/bin/env python3
"""Reproduce OfficeBench evaluator accepting prefix-extended wrong spreadsheet values.

Fixed commit: zlwang-cs/OfficeBench b978b808667c32b52ce19a67ce1def1de9ae02b7.
Downloads the pinned evaluator, Excel reader, 31 task configs that call
evaluate_excel_cell_value, and the five testbeds needed by the 21 configs whose
only evaluation method is that function. Verifies SHA-256 hashes, then runs the
repository's own utils/evaluate.py function on minimal mutated workbooks.

Dependencies: openpyxl (read/write xlsx); Python standard library.
"""
from __future__ import annotations

import concurrent.futures
import hashlib
import importlib.util
import json
import shutil
import sys
import tempfile
import types
import urllib.request
from pathlib import Path

COMMIT = "b978b808667c32b52ce19a67ce1def1de9ae02b7"
RAW = f"https://raw.githubusercontent.com/zlwang-cs/OfficeBench/{COMMIT}/"

USING_CONFIGS = ["tasks/1-10/subtasks/2.json", "tasks/1-10/subtasks/3.json", "tasks/1-4/subtasks/0.json", "tasks/1-4/subtasks/1.json", "tasks/1-4/subtasks/2.json", "tasks/1-4/subtasks/3.json", "tasks/1-5/subtasks/0.json", "tasks/1-5/subtasks/1.json", "tasks/1-5/subtasks/2.json", "tasks/1-5/subtasks/3.json", "tasks/1-6/subtasks/0.json", "tasks/1-6/subtasks/1.json", "tasks/1-6/subtasks/2.json", "tasks/1-6/subtasks/3.json", "tasks/1-6/subtasks/4.json", "tasks/1-6/subtasks/5.json", "tasks/1-9/subtasks/0.json", "tasks/1-9/subtasks/1.json", "tasks/1-9/subtasks/2.json", "tasks/1-9/subtasks/3.json", "tasks/1-9/subtasks/4.json", "tasks/1-9/subtasks/5.json", "tasks/2-42/subtasks/0.json", "tasks/2-48/subtasks/0.json", "tasks/2-49/subtasks/0.json", "tasks/2-50/subtasks/0.json", "tasks/3-29/subtasks/0.json", "tasks/3-30/subtasks/0.json", "tasks/3-32/subtasks/0.json", "tasks/3-8/subtasks/0.json", "tasks/3-98/subtasks/0.json"]
ONLY_CONFIGS = ["tasks/1-10/subtasks/2.json", "tasks/1-10/subtasks/3.json", "tasks/1-4/subtasks/0.json", "tasks/1-4/subtasks/1.json", "tasks/1-4/subtasks/2.json", "tasks/1-4/subtasks/3.json", "tasks/1-5/subtasks/0.json", "tasks/1-5/subtasks/1.json", "tasks/1-5/subtasks/2.json", "tasks/1-5/subtasks/3.json", "tasks/1-6/subtasks/1.json", "tasks/1-6/subtasks/2.json", "tasks/1-6/subtasks/3.json", "tasks/1-6/subtasks/4.json", "tasks/1-6/subtasks/5.json", "tasks/1-9/subtasks/0.json", "tasks/1-9/subtasks/1.json", "tasks/1-9/subtasks/2.json", "tasks/1-9/subtasks/3.json", "tasks/1-9/subtasks/4.json", "tasks/1-9/subtasks/5.json"]
HASHES = {
    "apps/excel_app/excel_read_file.py": "3d9cd1c3a6aefb94a3a9cb98fda186d1a88fe24bd7656f1e7bf905f5e295b089",
    "evaluation.py": "db9d7d44a3452de65135ac6eac1db8361ecfb0cb9d151ef69221584e3f899705",
    "tasks/1-10/subtasks/2.json": "2ff0ed39ccd48144f4fe3f5a4f97684b60820830bec95ab19425113b99f3fcbb",
    "tasks/1-10/subtasks/3.json": "96322b171e1c871e59bda546b4219b0b2acb9edef99f1cdd3eae4e852553fcef",
    "tasks/1-10/testbed/data/class_member.xlsx": "0cba4e5795d7eaec5f6a3cb8d4725f12ca4e9935dea04a32e4ed21ce162a7493",
    "tasks/1-10/testbed/data/company_budget.xlsx": "7b14e19c56e1b5185f61e16cda1f1b00d424d43cb41803ba5d7b9141a4a160a3",
    "tasks/1-10/testbed/data/salary.xlsx": "1034770fe3a70b151af2de32e14df5c23cca5bc0b37b8b996b96cd4abb1c6910",
    "tasks/1-10/testbed/data/score.xlsx": "a5c8026dc09f38411c6b8783dad74f7f66f08387eeb21b9d8eb7f28a90dd5b6e",
    "tasks/1-10/testbed/data/shopping_list.xlsx": "4126d0a1cfffb39ea11009ff9072dd22773415523e0387fe3725e1193ec53a30",
    "tasks/1-4/subtasks/0.json": "e614e0d97376d35e41d595d0268bdc92cbc84f21657213d9d30cb5363f97040c",
    "tasks/1-4/subtasks/1.json": "7f9f65ab81f630552772d9bb097c71093ad7a1e9a30f7b8eb2e28fe46deec1d3",
    "tasks/1-4/subtasks/2.json": "ad87acf51fa2318fe2b859308242a98cab5b8f86f88a137423d77830a87a344a",
    "tasks/1-4/subtasks/3.json": "88b9253ffc58476c7e3348cf469e942fc0766c3656949b560e9ddfea2c7932ee",
    "tasks/1-4/testbed/data/company_budget.xlsx": "7b14e19c56e1b5185f61e16cda1f1b00d424d43cb41803ba5d7b9141a4a160a3",
    "tasks/1-4/testbed/data/salary.xlsx": "1034770fe3a70b151af2de32e14df5c23cca5bc0b37b8b996b96cd4abb1c6910",
    "tasks/1-4/testbed/data/score.xlsx": "a5c8026dc09f38411c6b8783dad74f7f66f08387eeb21b9d8eb7f28a90dd5b6e",
    "tasks/1-4/testbed/data/shopping_list.xlsx": "e6468e5452830bc4bd8767fb9a95c0ea95a65d876e306581437889e43c2a821a",
    "tasks/1-5/subtasks/0.json": "226e298a16687afd47663acd09940750e1ca370fcc6f993413daa93882b315e6",
    "tasks/1-5/subtasks/1.json": "f08f630b13588a0528d677a81db757fb67ef2bb71f5be26ace022f3018c64062",
    "tasks/1-5/subtasks/2.json": "6784cca1c8873331c146218d8acaa1a039138aa47e646ab6334fe7ccf409acfa",
    "tasks/1-5/subtasks/3.json": "a78dc32c41a1ca34ecb1e1583995c44952b225d8972664c4b60b324913af58ff",
    "tasks/1-5/testbed/data/company_budget.xlsx": "7b14e19c56e1b5185f61e16cda1f1b00d424d43cb41803ba5d7b9141a4a160a3",
    "tasks/1-5/testbed/data/salary.xlsx": "1034770fe3a70b151af2de32e14df5c23cca5bc0b37b8b996b96cd4abb1c6910",
    "tasks/1-5/testbed/data/score.xlsx": "a5c8026dc09f38411c6b8783dad74f7f66f08387eeb21b9d8eb7f28a90dd5b6e",
    "tasks/1-5/testbed/data/shopping_list.xlsx": "e6468e5452830bc4bd8767fb9a95c0ea95a65d876e306581437889e43c2a821a",
    "tasks/1-6/subtasks/0.json": "e45acf3a69165a2a2dc2d33662d0f676e4da0fd1caf0bf55cc0c26649d9432da",
    "tasks/1-6/subtasks/1.json": "11fc0cc050088a0365bb4a0b1b58d3460e05694d2fb8b62dd9b5cfe8f68aef7f",
    "tasks/1-6/subtasks/2.json": "e24cdbae2b49434f51ec4d7f1e5e08078cad97df05de227c49b559e123892753",
    "tasks/1-6/subtasks/3.json": "93f81aa8a5f1211b43609411e2a8d5ec71ff940f4187317639a06824c30b19b2",
    "tasks/1-6/subtasks/4.json": "8bf69e99b28abcb9647efb9547927ad7b29fa375ecfc88845f03f95058fef4c3",
    "tasks/1-6/subtasks/5.json": "8930b9d52cbe773698e30c7f62c7e74db0e102c10d4d43f54823a34cd8257ec1",
    "tasks/1-6/testbed/data/class_member.xlsx": "7d62695b7c450cbe61059bf7e32e7dd0f901718e8f5de1e6fd34714123e2e85e",
    "tasks/1-6/testbed/data/company_budget.xlsx": "7b14e19c56e1b5185f61e16cda1f1b00d424d43cb41803ba5d7b9141a4a160a3",
    "tasks/1-6/testbed/data/salary.xlsx": "1034770fe3a70b151af2de32e14df5c23cca5bc0b37b8b996b96cd4abb1c6910",
    "tasks/1-6/testbed/data/score.xlsx": "a5c8026dc09f38411c6b8783dad74f7f66f08387eeb21b9d8eb7f28a90dd5b6e",
    "tasks/1-6/testbed/data/shopping_list.xlsx": "e6468e5452830bc4bd8767fb9a95c0ea95a65d876e306581437889e43c2a821a",
    "tasks/1-9/subtasks/0.json": "4fd4a59783ff5d94b85bf89aad911fa343911199d1cc0e3ffea774fc522628d0",
    "tasks/1-9/subtasks/1.json": "a3b739b8de42af74d3eb47c50e4b768ec290090ff8d4bc0a3afc44f23046ce68",
    "tasks/1-9/subtasks/2.json": "c4b846805a24d22f1ae671828d473de2d5fcd7fc5d4eca9fa7a9ad14ab66e4df",
    "tasks/1-9/subtasks/3.json": "8aaaab8b068499391bb5bd49044b90ba6befe0fc5e51f7f9f6b2f3d05b1c6edc",
    "tasks/1-9/subtasks/4.json": "67b75b6d8a56da370c340a34618924059c4fc6836a9fb439e1d8cba0e37d66c2",
    "tasks/1-9/subtasks/5.json": "68e06f84d4145dcc4541a6f8863584b3558d17b5e6ea4e7ba360b4b34060f6c8",
    "tasks/1-9/testbed/data/class_member.xlsx": "0cba4e5795d7eaec5f6a3cb8d4725f12ca4e9935dea04a32e4ed21ce162a7493",
    "tasks/1-9/testbed/data/company_budget.xlsx": "7b14e19c56e1b5185f61e16cda1f1b00d424d43cb41803ba5d7b9141a4a160a3",
    "tasks/1-9/testbed/data/salary.xlsx": "1034770fe3a70b151af2de32e14df5c23cca5bc0b37b8b996b96cd4abb1c6910",
    "tasks/1-9/testbed/data/score.xlsx": "12fce0b4e70006d9dc40745b532d75ee2e3c0ffc638cca2393bf2a9d5770226d",
    "tasks/1-9/testbed/data/shopping_list.xlsx": "e6468e5452830bc4bd8767fb9a95c0ea95a65d876e306581437889e43c2a821a",
    "tasks/2-42/subtasks/0.json": "482cac326a4cc7293e8680dbf743f375993eaf3c9851b06875fbb2ee8141ccb3",
    "tasks/2-48/subtasks/0.json": "866d9bf246808361c091649c4cc20d18bb071bdba09a18c3bb26be2f1fcaca31",
    "tasks/2-49/subtasks/0.json": "263818f48aecae07d2a06ad084abe0c15547aa7835f466df2ffbc320abe8bcb5",
    "tasks/2-50/subtasks/0.json": "bbd638ac64b3d117a1c7f970fe5fa3b1b756025be5433272f62fc413684737b4",
    "tasks/3-29/subtasks/0.json": "fd315c66f1f15aba83b56c23c475e47d3647d40a652bb4c9073216b3cd4db12b",
    "tasks/3-30/subtasks/0.json": "67c3ba3213ec33f5bb31f32b0ee87e5ad8894dc04c9ba057c1f15a40d60655b6",
    "tasks/3-32/subtasks/0.json": "76d63372687ff95c529f807a1b0771376c207554647900e04055695c1977b4f0",
    "tasks/3-8/subtasks/0.json": "becfadcdd2ad451b302919704b3802731286b0385f1d40efe778245b7a408d21",
    "tasks/3-98/subtasks/0.json": "6ed67ebb80452c84c72e38bd41940330cc8387219c0b757f42d04856743ec98f",
    "utils/evaluate.py": "f4a675a590a57844fd21d6d6660a00d8c69661b0f92dc26146f9b8869a26cc90"
}


def fetch(rel: str, dest: Path) -> None:
    url = RAW + rel
    with urllib.request.urlopen(url, timeout=60) as response:
        data = response.read()
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    actual = hashlib.sha256(data).hexdigest()
    if actual != HASHES[rel]:
        raise SystemExit(f"SHA-256 mismatch for {rel}: {actual} != {HASHES[rel]}")


def load_repo_evaluator(repo: Path):
    import openpyxl  # noqa: F401  (imported here to keep openpyxl requirement explicit)

    # Stub unrelated third-party imports used at module import time by the
    # upstream files (excel_read_file.py imports fire; evaluate.py imports
    # icalendar and pytz). None of those functions are called in this audit.
    fire_mod = types.ModuleType("fire")
    fire_mod.Fire = lambda *args, **kwargs: None
    sys.modules["fire"] = fire_mod
    sys.modules["icalendar"] = types.ModuleType("icalendar")
    sys.modules["pytz"] = types.ModuleType("pytz")

    # Stub the package tree so the original utils/evaluate.py can be imported
    # without importing unrelated app dependencies (OCR, pdf, word, ...).
    apps = types.ModuleType("apps")
    apps.__path__ = [str(repo / "apps")]
    sys.modules["apps"] = apps
    excel_pkg = types.ModuleType("apps.excel_app")
    excel_pkg.__path__ = [str(repo / "apps" / "excel_app")]
    sys.modules["apps.excel_app"] = excel_pkg
    spec = importlib.util.spec_from_file_location(
        "apps.excel_app.excel_read_file", repo / "apps" / "excel_app" / "excel_read_file.py"
    )
    excel_mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = excel_mod
    spec.loader.exec_module(excel_mod)
    excel_pkg.excel_read_file = excel_mod
    for pkgname, modname in [
        ("word_app", "word_read_file"),
        ("pdf_app", "pdf_read_file"),
        ("email_app", "email_list_emails"),
    ]:
        pkg = types.ModuleType("apps." + pkgname)
        pkg.__path__ = []
        sys.modules["apps." + pkgname] = pkg
        mod = types.ModuleType(f"apps.{pkgname}.{modname}")
        setattr(pkg, modname, mod)
        sys.modules[mod.__name__] = mod

    utils_pkg = types.ModuleType("utils")
    utils_pkg.__path__ = [str(repo / "utils")]
    sys.modules["utils"] = utils_pkg
    spec2 = importlib.util.spec_from_file_location("utils.evaluate", repo / "utils" / "evaluate.py")
    eval_mod = importlib.util.module_from_spec(spec2)
    sys.modules[spec2.name] = eval_mod
    spec2.loader.exec_module(eval_mod)
    return eval_mod, excel_mod


def evaluate_config(eval_mod, testbed_dir: Path, config: dict) -> bool:
    # Mirrors evaluation.py::evaluate_output for the single function used here.
    for item in config["evaluation"]:
        if item["function"] != "evaluate_excel_cell_value":
            raise AssertionError(f"unexpected evaluator: {item['function']}")
        if not eval_mod.evaluate_excel_cell_value(str(testbed_dir), item["args"]):
            return False
    return True


def plausible_wrong(value) -> object:
    s = str(value)
    if s == "98":
        return 980
    if s.isdigit() and int(s) != 0:
        return int(s) * 10
    if s == "Y":
        return "Yes"
    if s == "N":
        return "No"
    if s == "0":
        return "00"
    return s + " "


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="officebench-audit-") as tmp:
        root = Path(tmp)
        repo = root / "repo"
        files = sorted(HASHES)
        with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
            list(pool.map(lambda rel: fetch(rel, repo / rel), files))

        eval_mod, excel_mod = load_repo_evaluator(repo)
        import openpyxl

        # Showcase 1: paper's Table 6 exact-match example task (1-5/subtasks/0).
        config_15 = json.loads((repo / "tasks/1-5/subtasks/0.json").read_text())
        showcase_1 = {}
        for wrong in [98, 980, 98.5, 99]:
            with tempfile.TemporaryDirectory() as d:
                testbed = Path(d) / "testbed"
                shutil.copytree(repo / "tasks/1-5/testbed", testbed)
                path = testbed / "data/score.xlsx"
                wb = openpyxl.load_workbook(path)
                wb.active.cell(row=21, column=2, value=wrong)
                wb.save(path)
                content = excel_mod.excel_read_file(str(path))
                token = next(x for x in content.split("\t") if x.startswith("(21, 2)"))
                showcase_1[str(wrong)] = {
                    "cell_token": token,
                    "evaluate_excel_cell_value": eval_mod.evaluate_excel_cell_value(
                        str(testbed), config_15["evaluation"][0]["args"]
                    ),
                }

        # Showcase 2: task 1-6/subtasks/1 asks for literal value Y; Yes also passes.
        config_16 = json.loads((repo / "tasks/1-6/subtasks/1.json").read_text())
        showcase_2 = {}
        for wrong in ["Y", "Yes", "No"]:
            with tempfile.TemporaryDirectory() as d:
                testbed = Path(d) / "testbed"
                shutil.copytree(repo / "tasks/1-6/testbed", testbed)
                path = testbed / "data/class_member.xlsx"
                wb = openpyxl.load_workbook(path)
                ws = wb.active
                ws.cell(row=1, column=2, value="Attendance")
                for row in range(2, 7):
                    ws.cell(row=row, column=2, value=wrong)
                wb.save(path)
                showcase_2[wrong] = {
                    "evaluate_both_items": evaluate_config(eval_mod, testbed, config_16)
                }

        # Full check: all 21 configs whose only evaluator is evaluate_excel_cell_value.
        accepted = 0
        matched_cells = 0
        only_results = {}
        for rel in ONLY_CONFIGS:
            task_dir = rel.split("/")[1]
            sub = rel.split("/")[3].split(".")[0]
            config = json.loads((repo / rel).read_text())
            with tempfile.TemporaryDirectory() as d:
                testbed = Path(d) / "testbed"
                shutil.copytree(repo / f"tasks/{task_dir}/testbed", testbed)
                per_file = {}
                for item in config["evaluation"]:
                    per_file.setdefault(item["args"]["file"], []).extend(item["args"]["matches"])
                for file_rel, matches in per_file.items():
                    path = (testbed / file_rel).resolve()
                    wb = openpyxl.load_workbook(path)
                    ws = wb.active
                    for match in matches:
                        ws.cell(row=int(match["row"]), column=int(match["col"]),
                                value=plausible_wrong(match["value"]))
                        matched_cells += 1
                    wb.save(path)
                ok = evaluate_config(eval_mod, testbed, config)
                only_results[f"{task_dir}/{sub}"] = ok
                accepted += int(ok)

        out = {
            "commit": COMMIT,
            "files_downloaded": len(files),
            "using_config_count": len(USING_CONFIGS),
            "only_cell_value_config_count": len(ONLY_CONFIGS),
            "showcase_1_5_0": showcase_1,
            "showcase_1_6_1": showcase_2,
            "only_configs_wrong_value_accepted": accepted,
            "only_configs_total": len(ONLY_CONFIGS),
            "only_configs_matched_cells": matched_cells,
            "only_results": only_results,
        }
        print(json.dumps(out, ensure_ascii=False, indent=2))
        if not (
            showcase_1["98"]["evaluate_excel_cell_value"] is True
            and showcase_1["980"]["evaluate_excel_cell_value"] is True
            and showcase_1["98.5"]["evaluate_excel_cell_value"] is True
            and showcase_1["99"]["evaluate_excel_cell_value"] is False
            and showcase_2["Y"]["evaluate_both_items"] is True
            and showcase_2["Yes"]["evaluate_both_items"] is True
            and showcase_2["No"]["evaluate_both_items"] is False
            and accepted == len(ONLY_CONFIGS)
        ):
            raise SystemExit("Unexpected result; see JSON above")


if __name__ == "__main__":
    main()
