"""Python 3 + Poppler. Compare arXiv 2504.00711v2 with NeurIPS 2025."""
import re
import subprocess
import sys
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

models = ['GCN', 'JKNet', 'GraphSAGE', 'GAT']
datasets = ['Cora', 'Citeseer', 'Wikics', 'History', 'Arxiv2023', 'Children']

def extract(path):
    print('SHA256', sha256(Path(path).read_bytes()).hexdigest())
    raw = subprocess.check_output(['pdftotext', '-layout', path, '-']).decode()
    rows = {'GraphMaster': [], 'LLM4NG': []}
    for line in raw.splitlines():
        for key in rows:
            if not re.search(r'\b' + key + r'\s+\d+\.\d', line):
                continue
            cells = re.findall(r'(\d+\.\d+)\s*±\s*(\d+\.\d+)', line)
            if len(cells) == 12:
                rows[key].append([(Decimal(m), Decimal(sd)) for m, sd in cells])
    if any(len(v) != 4 for v in rows.values()):
        raise ValueError('Expected four complete rows per method. Check PDF layout.')
    return rows

old, new = map(extract, sys.argv[1:])
same = dict.fromkeys(old, 0)
flips = 0
for i, model in enumerate(models):
    for j in range(12):
        for key in same:
            same[key] += old[key][i][j] == new[key][i][j]
        gaps = [r['GraphMaster'][i][j][0] - r['LLM4NG'][i][j][0] for r in (old, new)]
        if gaps[0]*gaps[1] < 0:
            flips += 1
            print(model, datasets[j//2], ['Acc', 'F1'][j%2], 'GM minus LLM4NG:', *gaps)
print('Unchanged (mean, SD) pairs out of 48:', same)
print('Reversals:', flips)
