"""从论文文本层抽取 8 张已逐页核对的成功率表数值，写出 reported_values.csv。

用法：python extract_values.py [论文文本层文件]
默认读取同目录的 rb_content.md（由 arXiv:2108.03298v2 的 PDF 文本层导出），
也可用命令行参数指定其他版本导出的文本层，例如正式版补充材料 supp.pdf 的文本。
"""
import re, csv
from collections import Counter
import sys
SRC = sys.argv[1] if len(sys.argv) > 1 else 'rb_content.md'
lines = open(SRC, encoding='utf-8').read().split('\n')
CELL = re.compile(r'^\d+\.\d±\d+\.\d$')
SPEC = {1:(3,["BC","BC-RNN","BCQ","CQL","HBC","IRIS"],6), 2:(4,["BC","BC-RNN","BCQ","CQL","HBC","IRIS"],6),
        23:(34,["BC","BC-RNN","BCQ","CQL","HBC","IRIS"],6), 24:(34,["BC","BC-RNN","BCQ","CQL"],4),
        26:(35,["Default","larger LR","no GMM","larger MLP","Shallow Conv","smaller RNN dim"],6),
        27:(35,["20%","50%","100%"],3), 28:(35,["20%","50%","100%"],3),
        29:(36,["Valid(BC)","Last(BC)","Max(BC)","Valid(BC-RNN)","Last(BC-RNN)","Max(BC-RNN)"],6)}
cap_idx = {}
for i, l in enumerate(lines):
    m = re.search(r'Table (\d+):', l)
    if m: cap_idx[int(m.group(1))] = i

def rows_from(text, ncols):
    """把 '名字 单元 单元 ... 名字 单元 ...' 切成 (行名, [单元])。"""
    toks = text.split(); rows = []; name = []
    i = 0
    while i < len(toks):
        if CELL.match(toks[i]) or toks[i] == '-':
            j = i; cells = []
            while j < len(toks) and (CELL.match(toks[j]) or toks[j] == '-') and len(cells) < ncols:
                cells.append(toks[j]); j += 1
            if len(cells) == ncols:
                rows.append((" ".join(name), cells)); name = []; i = j; continue
        name.append(toks[i]); i += 1
    return rows

out = []
for tno, (page, cols, ncols) in SPEC.items():
    i = cap_idx[tno]
    src = []
    if re.search(r'\d+\.\d±\d+\.\d', lines[i].split(f'Table {tno}:')[0]):
        src = [lines[i].split(f'Table {tno}:')[0]]
    else:
        j = i - 1; blanks = 0
        while j >= 0 and i - j < 20:
            if re.search(r'Table \d+:', lines[j]): break
            if re.search(r'\d+\.\d±\d+\.\d', lines[j]):
                src.insert(0, lines[j]); blanks = 0
            else:
                blanks += 1
                if blanks > 3: break
            j -= 1
    src = [s for s in src if not re.match(r'^\s*(Dataset|Default|Valid)\b', s.strip()) or True]
    for s in src:
        s = re.sub(r'^\s*Dataset(\s+[A-Za-z\-+]+)*\s+(?=[A-Za-z])', '', s.strip())
        for name, cells in rows_from(s, ncols):
            if name.strip() in ('Dataset',): continue
            for ci, c in enumerate(cells):
                if c == '-': continue
                v, sd = c.split('±')
                out.append(dict(table=tno, page=page, row=name.strip(),
                                col=cols[ci] if ci < len(cols) else str(ci), mean=float(v), std=float(sd)))
with open('mw_work/reported_values.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=["table","page","row","col","mean","std"]); w.writeheader(); w.writerows(out)
print("抽取数值:", len(out))
print(dict(sorted(Counter(r['table'] for r in out).items())))
