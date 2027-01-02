"""Local re-implementation of paper-broadside's submission parser checks (src/submission.mjs and
src/excerpts.mjs at commit bd1a157) so the draft can be validated without Node.

Usage: python -I pb_validate.py <README.md>
"""
import re
import sys

FIELDS = [("一句话标题", 50), ("一分钟读懂", 240), ("原说法", 180), ("动手核对", 200), ("核对结果", 180), ("证据边界", 180), ("来源定位", 400), ("调查记录", 0)]
KINDS = ["文本", "代码", "公式", "表格", "数据", "图片"]
ROLES = ["原文", "对照", "差异", "澄清"]

md = open(sys.argv[1], encoding="utf-8").read()
errors = []


def open_fence(line):
    m = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", line)
    if not m:
        return None
    if m.group(1)[0] == "`" and "`" in m.group(2):
        return None
    return (m.group(1)[0], len(m.group(1)))


def is_closing(line, fence):
    m = re.match(r"^ {0,3}(`{3,}|~{3,})[ \t]*$", line)
    return bool(m and m.group(1)[0] == fence[0] and len(m.group(1)) >= fence[1])


def strip_comments(text):
    lines = text.replace("\r", "").split("\n")
    parts, fence, in_comment, plain = [], None, False, []

    def flush():
        nonlocal plain
        if plain:
            parts.append("\n".join(plain))
            plain = []

    for line in lines:
        if not fence:
            if not in_comment:
                o = open_fence(line)
                if o:
                    flush()
                    fence = o
                    parts.append(line)
                    continue
            plain.append(line)
            cur = 0
            while cur < len(line):
                if not in_comment:
                    s = line.find("<!--", cur)
                    if s < 0:
                        break
                    in_comment, cur = True, s + 4
                else:
                    e = line.find("-->", cur)
                    if e < 0:
                        break
                    in_comment, cur = False, e + 3
        else:
            parts.append(line)
            if is_closing(line, fence):
                fence = None
    flush()
    return re.sub(r"<!--[\s\S]*?-->", "", "\n".join(parts))


def headings(text):
    out, fence, off = [], None, 0
    for line in text.split("\n"):
        if not fence:
            o = open_fence(line)
            if o:
                fence = o
            else:
                m = re.match(r"^## +(.+?)[ \t]*$", line)
                if m:
                    out.append((m.group(1), off, len(line)))
        elif is_closing(line, fence):
            fence = None
        off += len(line) + 1
    return out


text = strip_comments(md)
hs = headings(text)
result, last = {}, -1
for key, mx in FIELDS:
    idxs = [i for i, h in enumerate(hs) if h[0] == key]
    if len(idxs) != 1 or idxs[0] <= last:
        errors.append(f"标题「{key}」缺失、重复或顺序错误")
        continue
    i = idxs[0]
    if key == "调查记录":
        nxt = next((h for h in hs[i + 1:] if h[0] in ("证据摘抄", "互动配图", "证据附件")), None)
    else:
        nxt = hs[i + 1] if i + 1 < len(hs) else None
    value = text[hs[i][1] + hs[i][2]: nxt[1] if nxt else len(text)].strip()
    if not value or re.match(r"^(示例|暂无|略|同上|待填.*|TODO.*|N/A|无|见附件|占位.*)$", value, re.I):
        errors.append(f"「{key}」为空")
    n = len(value)
    if mx and (n > mx or re.search(r"^#|^(?:`{3,}|~{3,})", value, re.M)):
        errors.append(f"「{key}」应为 {mx} 字以内（当前 {n}）且不含标题/围栏")
    result[key] = value
    last = i
    print(f"{key:8s} {n:4d} / {mx if mx else '∞'}")
if "原说法" in result and "核对结果" in result and "动手核对" in result:
    if result["原说法"] == result["核对结果"] or result["动手核对"] == result["核对结果"]:
        errors.append("原说法/动手核对/核对结果 不能相同")
if "来源定位" in result:
    urls = re.findall(r"https://[^\s<>，。；、）)\]]+", result["来源定位"])
    rest = re.sub(r"[\s()[\]（）<>，。；、]+", "", re.sub(r"https://[^\s<>，。；、）)\]]+", "", result["来源定位"])).strip()
    if not urls or not rest:
        errors.append("来源定位需含 HTTPS 链接和原文位置")
    print("来源定位 URLs:", len(urls), "| non-URL chars:", len(rest))

# excerpts
hits = [i for i, h in enumerate(hs) if h[0] == "证据摘抄"]
if len(hits) != 1:
    errors.append("需要恰好一个「## 证据摘抄」")
else:
    i = hits[0]
    if not any(h[0] == "调查记录" for h in hs[:i]):
        errors.append("证据摘抄必须在调查记录之后")
    end = hs[i + 1][1] if i + 1 < len(hs) else len(text)
    lines = text[hs[i][1] + hs[i][2]: end].strip().split("\n")
    j, count = 0, 0
    while j < len(lines):
        if not lines[j].strip():
            j += 1
            continue
        if not lines[j].startswith("### "):
            errors.append(f"摘抄标题格式错误: {lines[j][:40]}")
            break
        parts_ = lines[j][4:].split(" · ")
        if len(parts_) != 2:
            errors.append(f"摘抄标题格式错误: {lines[j][:40]}")
            break
        role, kind = parts_[0], parts_[1]
        if role not in ROLES or kind not in KINDS:
            errors.append(f"摘抄用途/类型错误: {role}/{kind}")
        try:
            src = lines[j + 1]; loc = lines[j + 2]; note = lines[j + 3]
        except IndexError:
            errors.append("摘抄字段缺失")
            break
        for name, val in (("来源", src), ("定位", loc), ("批注", note)):
            if not val.startswith(name + " "):
                errors.append(f"摘抄缺少「{name}」: {val[:30]}")
        url = src[len("来源 "):].strip()
        if not re.match(r"^https://[^\s<>\\]+$", url):
            errors.append(f"摘抄来源 URL 非法: {url[:60]}")
        if len(loc[len("定位 "):].strip()) > 140:
            errors.append(f"定位超过 140 字（{len(loc) - 3}）")
        if len(note[len("批注 "):].strip()) > 180:
            errors.append(f"批注超过 180 字（{len(note) - 3}）")
        if kind != "图片":
            if lines[j + 4] != "~~~":
                errors.append("摘抄需以单独一行 ~~~ 开始")
            k = lines.index("~~~", j + 5)
            body = "\n".join(lines[j + 5: k])
            print(f"  excerpt {count + 1}: {role}/{kind} body={len(body)} chars, highlight={'ok' if '⟦' in body else 'MISSING'}")
            if len(body) > 600:
                errors.append(f"摘抄超过 600 字（{len(body)}）")
            m = re.match(r"^([^⟦⟧]*)⟦([^⟦⟧]+)⟧([^⟦⟧]*)$", body)
            if not m:
                errors.append("摘抄须恰好一对 ⟦ ⟧")
            if re.search(r"^ {0,3}~{3,}", body, re.M):
                errors.append("摘抄内不能嵌套围栏")
            j = k + 1
        count += 1
    print("证据摘抄 条目:", count)
    if count < 1:
        errors.append("至少一条证据摘抄")

print("\n".join(["ERROR: " + e for e in errors]) if errors else "ALL CHECKS PASSED")
sys.exit(1 if errors else 0)
