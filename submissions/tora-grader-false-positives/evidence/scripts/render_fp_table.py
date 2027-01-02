"""Render the false-positive CSV as a Markdown table for the investigation record."""
import csv
import sys

csv_path, out_path = sys.argv[1:3]
AB = {"A": {("34b_math", 508), ("34b_math", 2163), ("34b_math", 2175), ("34b_math", 2530), ("34b_math", 4658),
            ("70b_math", 2163), ("70b_math", 2175), ("70b_math", 2228), ("70b_math", 4771)}}
FILES = {"34b_math": "ToRA-Code-34B / MATH", "70b_math": "ToRA-70B / MATH", "34b_gsm8k": "ToRA-Code-34B / GSM8K", "70b_gsm8k": "ToRA-70B / GSM8K"}
CAT = {"numeric_x100_or_div100": "百倍", "numeric_reltol_offbyone": "容差", "list_missing_or_extra": "列表", "interval_open_closed": "区间"}
rows = list(csv.DictReader(open(csv_path, encoding="utf-8-sig")))
order = ["numeric_x100_or_div100", "numeric_reltol_offbyone", "list_missing_or_extra", "interval_open_closed"]
with open(out_path, "w", encoding="utf-8") as f:
    f.write("| 文件 | 行号 | idx | 类别 | 预测 | 参考 | 说明 |\n|---|---:|---:|---|---|---|---|\n")
    for tag in ["34b_math", "70b_math", "34b_gsm8k", "70b_gsm8k"]:
        for cat in order:
            for r in rows:
                if r["file"] != tag or r["category"] != cat:
                    continue
                note = ""
                if cat == "list_missing_or_extra":
                    note = "轨迹含全部值，分两个 \\boxed 被 extract_answer 只取最后一个" if (tag, int(r["idx"])) in AB["A"] else "轨迹本身缺值或多值"
                elif cat == "numeric_reltol_offbyone":
                    note = "参考值 >10000 时 rel_tol=1e-4 容忍 ±1"
                elif cat == "numeric_x100_or_div100":
                    note = "预测 = 参考×100 或 ÷100"
                elif cat == "interval_open_closed":
                    note = "端点开闭不同，去括号后字串相同"
                p = r["pred"].replace("|", "\\|")
                g = r["gt"].replace("|", "\\|")
                if len(p) > 70:
                    p = p[:67] + "…"
                f.write(f"| {FILES[tag]} | {r['line_in_jsonl']} | {r['idx']} | {CAT[cat]} | `{p}` | `{g}` | {note} |\n")
print("rows:", len(rows), "->", out_path)
