# Original calculation, MITNC-1.0. Python 3 standard library.
# 1801.07791v5, PDF p.14, Table 3, PointCNN
# Observations transcribed in order. See README for links and assumptions.
from decimal import Decimal as D

labels = 'ceiling floor wall beam column window door table chair sofa bookcase board clutter'.split()
cells = '92.31 98.24 79.41 0.00 17.60 22.77 62.09 74.39 80.59 31.67 66.67 62.05 56.74'.split()
reported = '57.26'
assert len(cells) == len(labels) == 13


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

# Closed single-label setting with the same evaluated points in all columns.
def micro(accuracy):
    return 100*accuracy/(200-accuracy)


a = D('85.91')
lo, hi = bounds(str(a), False)
print(f'micro from OA={micro(a):.8f}, range=[{micro(lo):.8f},{micro(hi):.8f}]')
assert micro(lo) > bounds(reported, False)[1]
# Full-script reproduction (optional). Supply only your own verified upstream file.
import sys
import subprocess
import tempfile
from pathlib import Path
import re


def synthetic(perfect):
    gt = [0]*3 + list(range(1, 13))
    pred = gt.copy()
    if not perfect:
        pred[3] = 0
    ious = []
    for k in range(13):
        tp = sum(x == y == k for x, y in zip(pred, gt))
        union = sum(x == k or y == k for x, y in zip(pred, gt))
        ious.append(100*D(tp)/union)
    acc = 100*D(sum(x == y for x, y in zip(pred, gt)))/len(gt)
    macro = sum(ious)/13
    print(f'fixture perfect={perfect}: OA={acc:.8f}, macro={macro:.8f}, micro={micro(acc):.8f}')
    if len(sys.argv) == 2:
        import hashlib
        import numpy as np
        script = Path(sys.argv[1]).resolve()
        data = script.read_bytes().replace(bytes([13, 10]), bytes([10]))
        if hashlib.sha256(data).hexdigest() != 'da5e1acd625054aefcd474eb4b0abb6bdc9f2c23add8b541050f02f612a77233':
            raise ValueError('unexpected evaluator file')
        with tempfile.TemporaryDirectory() as tmp:
            room = Path(tmp, 'Area_5', 'room')
            room.mkdir(parents=True)
            np.save(room/'label.npy', gt)
            np.savetxt(room/'pred.npy', pred, fmt='%d')
            out = subprocess.check_output([sys.executable, str(script), '-d', tmp], text=True)
            observed = 100*D(re.search('Average IoU: ([0-9.]+)', out)[1])
            assert abs(observed-macro) < D('1e-8')
            print(f'upstream Average IoU={observed:.8f}')


synthetic(False)
synthetic(True)
