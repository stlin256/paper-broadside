"""Python 3 and Poppler. Pass the AAAI-26 GraphOracle paper as argument."""
from decimal import Decimal as D
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import sys

def lower(h1, h10):
    return D('0.9') * h1 + D('0.1') * h10

def half(x):
    return D(1).scaleb(x.as_tuple().exponent) / 2

def check(path):
    print('PDF SHA256', sha256(Path(path).read_bytes()).hexdigest())
    text = subprocess.check_output(['pdftotext', '-layout', path, '-']).decode()
    table = text.split('Table 3: Ablation Analysis')[0].split('\f')[-1]
    datasets = ['Nell-100', 'WK-100', 'FB-100', 'YAGO3-10']
    if not re.search(r'\s+'.join(datasets), table):
        raise ValueError('Check header and PDF version')
    rows = {}
    for line in table.splitlines():
        cells = re.findall(r'\d+\.\d+', line)
        if len(cells) == 12:
            name = ''.join(line.split(cells[0], 1)[0].split())
            rows[name] = list(map(D, cells))
    if set(rows) != {'GRAPHORACLE','W/oRDG','W/omulti-head','GraphINGRAM',
                     'GraphULTRA','MessageINGRAM','MessageULTRA'}:
        raise ValueError('Check table layout')
    failures = 0
    for name,row in rows.items():
        for i, dataset in enumerate(datasets):
            m,h,k = row[3*i:3*i+3]
            gap = lower(h-half(h), k-half(k)) - (m+half(m))
            if gap > 0:
                failures += 1
                print(name, dataset, 'MRR/H1/H10', m,h,k, 'bound',lower(h,k),
                      'gap after rounding allowance', gap)
    print('Below bound:', failures, 'of', len(rows)*len(datasets))
    print('WK-100 H1 change (pp)', (rows['W/omulti-head'][4]-rows['GRAPHORACLE'][4])*100)

if __name__ == '__main__':
    for rank in map(D, ['1','1.5','2','9.5','10','10.5','11','1000']):
        assert 1/rank >= lower(int(rank<=1),int(rank<=10))
    check(sys.argv[1])
