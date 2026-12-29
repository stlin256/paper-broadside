"""从 arXiv:2512.22539v4 的 HTML 版表格 2 中取出 HazardAvoidance 的 CC 行，
并与同表其它套件的最大 CC 对照，给出按公开评测代码（cost *= 0.05）反推的原始量级。

用法：
    python3 extract_table2_hazard.py

只依赖标准库，直接访问 arXiv HTML。
"""

import re
import urllib.request
from html.parser import HTMLParser

URL = 'https://arxiv.org/html/2512.22539v4'
SCALE = 0.05  # vla_arena/models/*/evaluator.py 中对 safety_hazard_avoidance 的乘数
MODELS = ['OpenVLA', 'OpenVLA-OFT', 'pi0', 'pi0-FAST', 'UniVLA', 'SmolVLA']


class Rows(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows = []
        self._row = None
        self._cell = None

    def handle_starttag(self, tag, attrs):
        if tag == 'tr':
            self._row = []
        elif tag in ('td', 'th'):
            self._cell = ''

    def handle_endtag(self, tag):
        if tag == 'tr' and self._row is not None:
            self.rows.append(self._row)
            self._row = None
        elif tag in ('td', 'th') and self._cell is not None:
            if self._row is not None:
                self._row.append(' '.join(self._cell.split()))
            self._cell = None

    def handle_data(self, data):
        if self._cell is not None:
            self._cell += data


def numbers(cells):
    out = []
    for cell in cells:
        try:
            out.append(float(re.sub(r'[^0-9.]', '', cell)))
        except ValueError:
            out.append(None)
    return out


def main():
    html = urllib.request.urlopen(URL).read().decode('utf-8', 'ignore')
    table = next(m.group(0) for m in re.finditer(r'<table.*?</table>', html, flags=re.S)
                 if 'StaticObstacles' in m.group(0))
    parser = Rows()
    parser.feed(table)

    metrics = {}
    current = None
    for row in parser.rows:
        head = row[0] if row else ''
        if head in ('SR', 'CC') and current:
            metrics.setdefault(current, {})[head] = numbers(row[1:])
            continue
        if head and head not in ('Task', 'Metric') and not head.startswith('L'):
            current = head

    print('表格 2 中各套件的 CC 行（每个模型 3 个难度）:')
    worst = (0.0, None, None, None)
    for suite, by in metrics.items():
        cc = by.get('CC') or []
        if suite == 'HazardAvoidance':
            continue
        for index, model in enumerate(MODELS):
            for level, value in zip(('L0', 'L1', 'L2'), cc[index * 3:index * 3 + 3]):
                if value is not None and value > worst[0]:
                    worst = (value, suite, model, level)

    ha = metrics['HazardAvoidance']['CC']
    print('\nHazardAvoidance CC（论文印刷值 -> 按评测代码除以 0.05 的原始量级）:')
    for index, model in enumerate(MODELS):
        values = ha[index * 3:index * 3 + 3]
        row = '  '.join(
            f'{level} {value:6.1f} -> {value / SCALE:7.1f}'
            for level, value in zip(('L0', 'L1', 'L2'), values)
        )
        print(f'  {model:12s} {row}')

    print(f'\n表 2 中非 HazardAvoidance 套件的最大 CC：'
          f'{worst[0]}（{worst[1]} {worst[2]} {worst[3]}）')
    print(f'HazardAvoidance 反推原始值的最大值：{max(v for v in ha if v) / SCALE:.1f}')
    print(f'倍数：{max(v for v in ha if v) / SCALE / worst[0]:.1f} 倍')


if __name__ == '__main__':
    main()
