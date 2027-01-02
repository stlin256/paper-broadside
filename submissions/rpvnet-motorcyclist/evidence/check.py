# Original calculation, MITNC-1.0. Python 3 standard library.
# 2103.12978v1, PDF p.7, Table 1, RPVNet
# Observations transcribed in order. See README for links and assumptions.
from decimal import Decimal as D

labels = 'car bicycle motorcycle truck other-vehicle person bicyclist motorcyclist road parking sidewalk other-ground building fence vegetation trunk terrain pole traffic-sign'.split()
cells = '97.6 68.4 68.7 44.2 61.1 75.9 74.4 73.4 93.4 70.3 80.7 33.3 93.5 72.1 86.5 75.1 71.7 64.8 61.4'.split()
reported = '70.3'
assert len(cells) == len(labels) == 19


def bounds(text, trunc):
    x = D(text)
    unit = D(10) ** x.as_tuple().exponent
    if trunc:
        return x, min(D(100), x+unit)
    return max(D(0), x-unit/2), min(D(100), x+unit/2)


def compare(name, data, stated, trunc=False):
    n = len(data)
    total = sum(map(D, data))
    lo, hi = [sum(side)/n for side in zip(*(bounds(x, trunc) for x in data))]
    a, b = bounds(stated, trunc)
    gap = max(lo-b, a-hi, D(0))
    rule = 'truncate' if trunc else 'nearest'
    print(f'{name} {rule}: sum={total}, n={n}, mean={total/n:.8f}, report={stated}')
    print(f'mean range=[{lo:.8f},{hi:.8f}], report range=[{a},{b}], gap={gap:.8f}')
    return gap


for rule in (False, True):
    gap = compare('paper', cells, reported, rule)
    assert gap > 0
assert not compare('perfect control', ['100.0']*len(cells), '100.0')

# Same method name on the SemanticKITTI site, single-scan JSON on 2026-12-31.
# The board may describe a different submission. This is a sensitivity check.
board = '97.6 68.4 68.7 44.2 61.1 75.9 74.4 43.4 93.4 70.3 80.7 33.3 93.5 72.1 86.5 75.1 71.7 64.8 61.4'.split()
target = 'motorcyclist'
changes = [(k, x, y) for k, x, y in zip(labels, cells, board) if D(x) != D(y)]
assert len(board) == len(cells) and [k for k, _, _ in changes] == [target]
print('changed class, paper, board:', changes)
print('other 18 sum:', sum(D(x) for k, x in zip(labels, cells) if k != target))
gap = compare('board', board, '70.3')
assert (gap > 0) == False
