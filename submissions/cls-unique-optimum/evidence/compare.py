"""Check whether two local replay outputs agree. Standard library only."""
import csv
import math
from pathlib import Path
import sys


def same(a, b):
    if a != b:
        raise ValueError('version mismatch')


def fingerprints(root):
    return {k:v for v,k in (line.split() for line in (root/'data.sha256').read_text().splitlines())
            if not k.startswith('generated/')}


def check(left, right):
    same(fingerprints(left),fingerprints(right))
    for file in ('toy.csv','scenes.csv','references.csv','alternatives.csv'):
        with (left/file).open() as a, (right/file).open() as b:
            x, y = csv.DictReader(a), csv.DictReader(b)
            same(x.fieldnames, y.fieldnames)
            errors = {k:[] for k in x.fieldnames}
            n = 0
            for p,q in zip(x,y,strict=True):
                n += 1
                for key in errors:
                    if p[key]==q[key]:
                        continue
                    if key not in ('meters','shortest','original','early','diagnostic','ndtw'):
                        raise ValueError('categorical or integer difference')
                    u, v = float(p[key]),float(q[key])
                    if not math.isclose(u,v,rel_tol=0,abs_tol=1e-12):
                        raise ValueError('unexpected numeric difference')
                    if file=='alternatives.csv' and key in ('original','early','diagnostic'):
                        for t in (1,.999999,.999,.99):
                            same(u>=t,v>=t)
                    errors[key].append(abs(u-v))
            print(file,n,'rows, same identifiers and decisions')
            for k,err in errors.items():
                if err:
                    print(k,len(err),'max abs difference',max(err))
    print('PASS. Same ordered paths, same discrete results, numeric agreement within 1e-12.')


if __name__=='__main__':
    check(Path(sys.argv[1]),Path(sys.argv[2]))
