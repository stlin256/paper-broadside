"""Offline Spider audit. Run with Python 3.12 from the directory described in README."""
from collections import Counter
from contextlib import closing
from hashlib import file_digest
import json
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ZIP_SHA = '00636695dabed6b5f4b8328a16b13e069a2f16591d5efcce57660669c85b121b'
SPIDER = 'b7b5b8c890cd30e35427348bb9eb8c6d1350ca7c'
SUITE = 'e97acc546ecbee8fa27fa8dbf025ef61493a876c'
COUNT = re.compile(r'count\s*\(\s*distinct\b', re.I)
ONE = re.compile(r'select\s+count\s*\(\s*distinct\s+[\w.]+\s*\)\s+from\s+', re.I)
SIMPLE = re.compile(ONE.pattern + r'\w+\s*;?', re.I)


def source(repo, revision, name):
    """Read the named Git object, ignoring local working-tree edits."""
    return subprocess.check_output(['git', '-C', repo, 'show', f'{revision}:{name}'])


def prepare(root):
    for repo, rev, files in [('spider', SPIDER, ['evaluation', 'process_sql']),
                             ('suite', SUITE, ['evaluation', 'process_sql', 'exec_eval', 'parse'])]:
        path = root / repo
        path.mkdir()
        for name in files:
            filename = name + '.py'
            (path / filename).write_bytes(source(repo, rev, filename))
    # Diagnostic only. Keep the two original tools untouched.
    original = (root / 'suite/evaluation.py').read_text()
    assert original.count('DISABLE_DISTINCT = True') == 1
    (root / 'suite/diagnostic.py').write_text(
        original.replace('DISABLE_DISTINCT = True', 'DISABLE_DISTINCT = False'))


def read_rows(root):
    def example(kind):
        data = source('spider', SPIDER, f'evaluation_examples/{kind}_example.txt')
        return data.decode().splitlines()

    gold, pred = example('gold'), example('pred')
    with open('spider_data.zip', 'rb') as f:
        assert file_digest(f, 'sha256').hexdigest() == ZIP_SHA
    rows = []
    with ZipFile('spider_data.zip') as archive:
        dev = json.loads(archive.read('spider_data/dev.json'))
        labels = archive.read('spider_data/dev_gold.sql').decode().splitlines()
        assert len(gold) == len(pred) == len(dev) == len(labels) == 1034
        (root / 'tables.json').write_bytes(archive.read('spider_data/tables.json'))
        hits = [i for i, g in enumerate(gold) if COUNT.search(g)]
        print('total', len(gold), 'count_distinct', len(hits),
              'excluded', [i + 1 for i in hits if not ONE.match(gold[i])])
        for i in hits:
            g, db = gold[i].split('\t')
            if not ONE.match(g):
                continue
            assert gold[i] == labels[i] and (g, db) == (dev[i]['query'], dev[i]['db_id'])
            assert re.fullmatch(r'\w+', db) and len(COUNT.findall(g)) == 1
            path = root / 'db' / db / (db + '.sqlite')
            if not path.exists():
                path.parent.mkdir(parents=True)
                path.write_bytes(archive.read(f'spider_data/database/{db}/{db}.sqlite'))
            drop = re.sub(r'\bdistinct\s+', '', g, count=1, flags=re.I)
            # For simple queries only, require identical tokens except for case and spaces.
            def tokens(s):
                return re.findall(r'\w+|[^\w\s]', s.lower())
            actual = bool(SIMPLE.fullmatch(g) and tokens(pred[i]) == tokens(drop))
            with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as con:
                def scalar(query):
                    result = con.execute(query).fetchall()
                    assert len(result) == len(result[0]) == 1 and type(result[0][0]) is int
                    return result[0][0]
                a, b = scalar(g), scalar(drop)
                if actual:
                    assert scalar(pred[i]) == b
                if i == 55:
                    print('pet types', sorted(Counter(x[0] for x in con.execute(
                        'SELECT PetType FROM Pets')).items()))
            rows.append((i + 1, db, g, pred[i] if actual else drop, a, b, actual))
    return rows


def score(root, group, program, keep=False):
    args = [sys.executable, str(root / program), '--etype', 'all', '--db', 'db',
            '--table', 'tables.json', '--gold', 'gold.txt', '--pred', 'pred.txt']
    if keep:
        args.append('--keep_distinct')
    out = subprocess.check_output(args, cwd=root, text=True)

    def number(label):
        line, = [line for line in out.splitlines() if line.startswith(label + ' ')]
        return float(line.split()[-1])

    assert number('count') == len(group) and 'eval_err_num:' not in out
    # At most 35 rows, so the rounded three-decimal rate uniquely identifies the count.
    return tuple(round(number(label) * len(group)) for label in ('exact match', 'execution'))


def report(root, name, group, prediction):
    (root / 'gold.txt').write_text(''.join(f'{r[2]}\t{r[1]}\n' for r in group))
    (root / 'pred.txt').write_text(''.join(prediction(r) + '\n' for r in group))
    print(name, 'n', len(group), 'unique_db_gold', len({r[1:3] for r in group}))
    for program, keep in [('spider/evaluation.py', False), ('suite/evaluation.py', False),
                          ('suite/evaluation.py', True), ('suite/diagnostic.py', True)]:
        exact, execution = score(root, group, program, keep)
        print(' ', program, 'keep' if keep else 'default', 'match', exact, 'exec', execution)


def main(root):
    prepare(root)
    rows = read_rows(root)
    print('line db gold_count plain_count in_simple_example_subset')
    for i, db, _, _, a, b, actual in rows:
        print(i, db, a, b, int(actual))
    actual = [r for r in rows if r[-1]]
    assert len(actual) == sum(bool(SIMPLE.fullmatch(r[2])) for r in rows)
    for label, subset in [('example', actual), ('mutation', rows)]:
        diff = [r for r in subset if r[4] != r[5]]
        print(label, 'changed', len(diff), 'unique_changed', len({r[1:3] for r in diff}))
    report(root, 'example', actual, lambda r: r[3])
    report(root, 'example_changed', [r for r in actual if r[4] != r[5]], lambda r: r[3])
    report(root, 'mutation', rows, lambda r: re.sub(
        r'\bdistinct\s+', '', r[2], count=1, flags=re.I))
    report(root, 'identity', rows, lambda r: r[2])


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions must be enabled')
    with TemporaryDirectory() as tmp:
        main(Path(tmp).resolve())
