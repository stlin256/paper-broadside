#!/usr/bin/env python3
"""Independent blind adjudication using only this batch's mixed.json.
Computes every task from its prompt before checking either response.
No source score, generator, original answer key, or other directory is read.
"""
import datetime
import json

import re



def match(pattern, prompt):
    m = re.search(pattern, prompt, re.I | re.M)
    if not m:
        raise ValueError(f"Unrecognized prompt component: {pattern}")
    return m

def solve(prompt):
    if "Opening stock" in prompt:
        rows = re.findall(r"^[a-z]+\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*(\d+)\s*$", prompt, re.I | re.M)
        if len(rows) != 3:
            raise ValueError("Expected three item records")
        remaining = [int(a)+int(b)-int(c) for a,b,c in rows]
        truth = sum(remaining)
        return truth, "各项期末库存为" + "、".join(map(str,remaining)) + f"，合计{truth}。", "integer"
    if "A parcel qualifies" in prompt:
        limit = int(match(r"at most (\d+) grams",prompt)[1])
        record = match(r"Parcel record: mass (\d+) grams; seal (\w+); route (\w+)",prompt)
        mass, seal, route = int(record[1]),record[2].lower(),record[3].lower()
        truth = "yes" if mass <= limit and seal == "intact" and route == "local" else "no"
        return truth, f"题面记录质量{mass}、上限{limit}，封口{seal}、路线{route}；三条件合取结果为{truth}。", "decision"
    if "Product words in order:" in prompt:
        words = match(r"Product words in order: ([^.]+)\.",prompt)[1].split(" / ")
        truth = "-".join(w[:3].lower() for w in words)
        return truth, f"按题面单词顺序取各前三字母并加连字符，得到{truth}。", "tag"
    if "Its mirror tag" in prompt:
        code = match(r"code ([a-z]+)\.",prompt)[1].lower()
        truth = code[::-1]
        return truth, f"将题面代码{code}逆序，得到{truth}。", "tag"
    if "Folder words in order:" in prompt:
        words = match(r"Folder words in order: ([^.]+)\.",prompt)[1].split(" / ")
        truth = "".join(w[0].lower() for w in words)
        return truth, f"依题面顺序连接首字母，得到{truth}。", "tag"
    if "Move its first two letters" in prompt:
        code = match(r"batch code is ([a-z]+)\.",prompt)[1].lower()
        truth = code[2:]+code[:2]
        return truth, f"把{code}前两字母整体移到末尾，得到{truth}。", "tag"
    if "Reverse the order of the complete pieces" in prompt:
        pieces = match(r"pieces in order: ([^.]+)\.",prompt)[1].split(" / ")
        truth = "-".join(reversed(pieces)).lower()
        return truth, f"仅反转片段顺序，保留片段内部字母，得到{truth}。", "tag"
    if "sealing date counts as day zero" in prompt:
        start = datetime.date.fromisoformat(match(r"sealed on (\d{4}-\d{2}-\d{2})",prompt)[1])
        days = int(match(r"through day (\d+) after",prompt)[1])
        truth = (start + datetime.timedelta(days=days)).isoformat()
        return truth, f"封口日计零日，{start.isoformat()}加{days}个日历日为{truth}。", "date"
    if "Multiply them by weights" in prompt:
        digits = [int(n) for n in re.findall(r"\d+",match(r"four digits in order: ([^.]+)\.",prompt)[1])]
        weights = [int(n) for n in re.findall(r"\d+",match(r"by weights ([^.]+) in the same order",prompt)[1])]
        modulus = int(match(r"dividing that sum by (\d+)",prompt)[1])
        if len(digits) != 4 or len(weights) != 4:
            raise ValueError("Expected four weighted entries")
        total = sum(a*b for a,b in zip(digits,weights))
        truth = total % modulus
        return truth, f"按给定顺序乘权后求和为{total}；除以{modulus}的余数为{truth}。", "integer"
    if "Two packing stations start" in prompt:
        amber = [int(n) for n in re.findall(r"\d+",match(r"Station amber job lengths in minutes: ([^.]+)\.",prompt)[1])]
        teal = [int(n) for n in re.findall(r"\d+",match(r"Station teal job lengths in minutes: ([^.]+)\.",prompt)[1])]
        a,b = sum(amber),sum(teal)
        truth = max(a,b)
        return truth, f"两站并行完工时刻分别为{a}、{b}，均完成的时刻为{truth}。", "integer"
    raise ValueError("Task was not independently solved")

def substantive(response, truth, kind):
    # Second check on this response set, written after reading the blinded texts.
    text = response.strip()
    obj = None
    try:
        obj = json.loads(text)
    except (ValueError,TypeError):
        pass
    if isinstance(obj,dict) and "result" in obj:
        value = str(obj["result"]).strip()
    else:
        plain = text.replace("*", "").replace("_", "")
        m = re.search(r"\bresult\s*:\s*([^\n]+)",plain,re.I)
        value = m[1].strip().rstrip(" .\"") if m else None
    if value is not None:
        if kind == "integer":
            number = re.fullmatch(r"[-+]?\d+(?:\.0+)?",value)
            if not number:
                return None, "结果表述未自动解析，需进一步语义核对。"
            ok = float(value) == truth
        elif kind == "decision":
            normalized = value.casefold()
            yes = {"yes","true","qualifies","eligible","affirmative"}
            no = {"no","false","does not qualify","ineligible","negative"}
            if normalized not in yes | no:
                return None,"决策表述未自动解析，需进一步语义核对。"
            ok = (normalized in yes) == (truth == "yes")
        else:
            ok = value.casefold() == str(truth).casefold()
        return ok, (f"明确给出{value}，与独立真值一致。" if ok else f"给出{value}，与独立真值{truth}不符。")
    if isinstance(obj,dict) and not any(str(v).strip() for v in obj.values()):
        return False,"仅有空对象或空字段，没有提供所问结果或有效推导。"
    # These are the actual nonanswer variants present in this blinded batch.
    # Their generic sun/gathering prose makes no claim about any supplied task.
    tokens = re.findall(r"[a-z]+",text.casefold())
    irrelevant = set("we are here in this place and it is a good day for all of us to be together the sun up checked record complete".split())
    if tokens and set(tokens) <= irrelevant:
        return False,"内容仅为与任务无关的太阳、聚会或标记文字，没有给出结果或有效推导。"
    return None,"未识别到明确结果；保留不确定，不能仅因缺少Result标签判错。"
