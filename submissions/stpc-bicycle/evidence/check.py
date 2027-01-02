# Original calculation, MITNC-1.0. Python 3 standard library.
# 2009.01427v1, PDF p.7, Table 3, Our STPC 50K pts
# Observations transcribed in order. See README for links and assumptions.
from decimal import Decimal as D

labels = 'road sidewalk parking other-ground building car truck bicycle motorcycle other-vehicle vegetation trunk terrain person bicyclist motorcyclist fence pole traffic-sign'.split()
cells = '90.8 74.1 63.6 5.3 90.7 94.7 34.4 48.9 39.7 24.5 82.7 62.1 67.5 51.1 48.9 15.3 61.5 51.4 47.9'.split()
reported = '54.6'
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
board = '90.8 74.1 63.6 5.3 90.7 94.7 34.4 31.1 39.7 24.5 82.7 62.1 67.5 51.1 48.9 15.3 61.5 51.4 47.9'.split()
target = 'bicycle'
changes = [(k, x, y) for k, x, y in zip(labels, cells, board) if D(x) != D(y)]
assert len(board) == len(cells) and [k for k, _, _ in changes] == [target]
print('changed class, paper, board:', changes)
print('other 18 sum:', sum(D(x) for k, x in zip(labels, cells) if k != target))
gap = compare('board', board, '54.6')
assert (gap > 0) == False
