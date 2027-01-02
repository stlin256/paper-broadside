"""Partition the numeric output for the site's reader. Export no map IDs."""
import argparse
import csv
from itertools import product
from pathlib import Path
import re


def read(f):
    with f.open(newline='', encoding='ascii') as stream:
        return list(csv.reader(stream))


def write(path, header, rows):
    if len(rows) > 4900 or (len(rows)+1)*len(header) > 50000:
        raise ValueError('reader limit')
    with path.open('x', newline='', encoding='ascii') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(header)
        for row in rows:
            if len(row) != len(header) or any(not re.fullmatch(r'-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?', str(x)) for x in row):
                raise ValueError('expected numeric row')
            w.writerow(row)
    if path.stat().st_size >= 1024*1024:
        raise ValueError('text limit')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for k in ('scored', 'checked', 'small', 'out'):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    a.out.mkdir(exist_ok=False, parents=True)
    def split(name, head, part, n):
        for k, i in enumerate(range(0,len(part),n),1):
            write(a.out/f'{name}-{k}.csv',head,part[i:i+n])
    head, *base = read(a.scored/'references.csv')
    split('r2r',head,[r for r in base if r[0]=='2'],3300)
    split('r4r-train',head,[r for r in base if r[:2]==['4','1']],3300)
    split('r4r-val',head,[r for r in base if r[0]=='4' and r[1]!='1'],3300)
    labels, *alts = read(a.scored/'alternatives.csv')
    write(a.out/'alternatives.csv', labels, alts)
    for name in ('joins.csv','longer.csv'):
        columns, *rows = read(a.checked/name)
        write(a.out/name, columns, rows)
    fields, *tiny = read(a.small)
    split('small',fields,tiny,4000)
    # Preserve raw file digests without exporting third-party scene names.
    raw = (a.scored/'data.sha256').read_text().splitlines()
    meta = [t for t in raw if t.split()[1].startswith(('R2R/','generated/','routes/'))]
    meta += [line.replace('  ', '  archive/') for line in (a.checked/'archive.sha256').read_text().splitlines()]
    (a.out/'inputs.txt').write_text('\n'.join(meta)+'\n', encoding='ascii')
    summary = []
    for dataset,s in product((2,4),(1,2,3,0)):
        def select(rows):
            return [x for x in rows if int(x[0])==dataset and (not s or int(x[1])==s)]
        rows = [dict(zip(head,r)) for r in select(base)]
        good = [r for r in rows if int(r['simple']) == 1]
        seqs = [dict(zip(labels,r)) for r in select(alts)]
        subset = [r for r in seqs if int(r['moved'])==2]
        for k, candidates in [(2,subset),(0,seqs)]:
            def unique(items):
                return len({(x['split'],x['row']) for x in items})
            data = [dataset,s,k,len(rows),len(good),sum(x['first_row']==x['row'] for x in good),
                    sum(int(r['instructions']) for r in rows),sum(int(r['instructions']) for r in good),
                    unique(candidates),len(candidates),sum(int(r['adjacent']) for r in candidates),
                    sum(float(r['default_weight'])==1.0 for r in candidates)]
            for t in (1.0,.999999,.999,.99):
                items = [x for x in candidates if float(x['original'])>=t]
                data += [unique(items),len(items)]
            summary.append(data)
    write(a.out/'counts.csv',
          ('dataset split moved rows simple distinct instructions eligible_instructions affected '
           'candidates adjacent default_one refs_one exact refs_999999 ge_999999 '
           'refs_999 ge_999 refs_99 ge_99').split(), summary)
    print('Reference rows, alternatives, synthetic pairs:',len(base),len(alts),len(tiny))


if __name__=='__main__':
    main()
