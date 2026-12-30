"""Check TravelPlanner's Within Current City rule. Python 3.10+, standard library.
Run python3 check.py > results.csv. No test queries or itineraries are written.
The network reads only public files at fixed revisions. Check all SHA-256 digests
before extracting three named upstream functions, without importing the project.
"""
import ast
import csv
import copy
import hashlib
import io
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.request import urlopen

DATA = 'https://huggingface.co/datasets/osunlp/TravelPlanner/resolve/'
CODE = 'https://raw.githubusercontent.com/OSU-NLP-Group/TravelPlanner/'
EARLY = '3038ffd4aae5266cf5595c905f8bb4011cb39f86'
BEFORE = 'da7c1d41d51bf1d6e8592099bc109c9368b2dfe4'
AFTER = '72d34bca6ae21c05adf4e040bf59f5b6778157c7'
RECENT = '98f73a461676cec96ee24eaf28476e6a0e5bf91e'
TRAIN_SHA = '2c02c4a31bf08599ea84013565a05d9a1a0a1b0c7613ded0ca932fb964780da1'
RULE_SHA = '13cfda27b03d3c638a3a597a8a5f9cbb21ab49fe482745f13db435c9b0c88a6d'
HELPER_SHA = '7f3f0ff0558fae1a2d1ad714d9d6503048ca1d4bc1c9e1dcada18f73b02dbf3c'
RULE = '/evaluation/commonsense_constraint.py'
FILES = {
    'train_2024': (DATA+'8736504ecfc31b7f8b7e40122873c337e83fff7c/train.csv', TRAIN_SHA),
    'train_recent': (DATA+'c0edcef5486863c597a7a070c0fa1860430c6343/train.csv', TRAIN_SHA),
    'early': (CODE+EARLY+RULE, 'b779ff4870d11196d2cef00b63cb3a8ef5a7cfbdf9bb24931e7e062b8de9f64c'),
    'before': (CODE+BEFORE+RULE, '25ddb48dfae63b2af4ddfc8c3243fbe67e643b5ff4ee5d8b64bdfb26fb5c7c20'),
    'after': (CODE+AFTER+RULE, RULE_SHA),
    'recent': (CODE+RECENT+RULE, RULE_SHA),
    'func_early': (CODE+EARLY+'/utils/func.py', HELPER_SHA),
    'func_recent': (CODE+RECENT+'/utils/func.py', HELPER_SHA),
}


def download(key):
    url, sha = FILES[key]
    for attempt in range(4):
        try:
            with urlopen(url, timeout=90) as response:
                raw = response.read()
            break
        except OSError as error:
            if attempt == 3:
                raise RuntimeError('Failed to read '+url) from error
            time.sleep(2**attempt)
    if hashlib.sha256(raw).hexdigest() != sha:
        raise ValueError('Unexpected digest: '+key)
    return key, raw.decode('utf-8-sig')


def city_rule(source, helpers):
    names = {'extract_before_parenthesis', 'extract_from_to',
             'is_valid_information_in_current_city'}
    selected = [node for text in (helpers, source) for node in ast.parse(text).body
                if isinstance(node, ast.FunctionDef) and node.name in names]
    if len(selected) != 3 or {node.name for node in selected} != names:
        raise ValueError('Unexpected function definitions')
    env = {'re': re}
    exec(compile(ast.Module(body=selected, type_ignores=[]), '<verified upstream>', 'exec'), env)
    return env['is_valid_information_in_current_city']


def main():
    with ThreadPoolExecutor(4) as pool:
        files = dict(pool.map(download, FILES))
    diff = [n for n, (left, right) in enumerate(zip(files['before'].splitlines(),
            files['after'].splitlines(), strict=True), 1) if left != right]
    if diff != [249]:
        raise ValueError('Unexpected lines changed: '+repr(diff))
    versions = ('early', 'before', 'after', 'recent')
    rules = [city_rule(files[v], files['func_early' if v == 'early' else 'func_recent'])
             for v in versions]
    records = list(csv.DictReader(io.StringIO(files['train_recent'])))
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow(['row_1based', 'days', *versions, 'after_message', 'failed_days',
                  'affected_day_city', 'attraction_city_and_count'])
    passed = [0]*4
    for row, query in enumerate(records, 1):
        query['days'] = int(query['days'])
        plan = ast.literal_eval(query['annotated_plan'])[1]
        verdicts = [fn(query, plan) for fn in rules]
        flags = [int(v[0]) for v in verdicts]
        passed = [a+b for a, b in zip(passed, flags)]
        days, cities, counts = [], [], []
        # For localization only, reapply the same rule to each day separately.
        # The four verdicts above use each original plan in full.
        for day, item in enumerate(plan[:query['days']], 1):
            if not rules[2]({**query, 'days': 1}, [item])[0]:
                days.append(str(day))
                cities.append(item['current_city'].split('(')[0])
                tally = {}
                for place in item['attraction'].split(';'):
                    if place and place != '-':
                        city = place.rsplit(',', 1)[-1].split('(')[0].strip()
                        tally[city] = tally.get(city, 0)+1
                counts.append(', '.join(f'{k}={v}' for k, v in tally.items()))
        out.writerow([row, query['days'], *flags, verdicts[2][1] or '',
                      '|'.join(days), '|'.join(cities), '|'.join(counts)])
        if row == 42:
            # Counterfactuals use two new places named in this row's own reference.
            # Only the city rule is tested. Preserve the original plans and scores.
            choices = {4: 'San Antonio River Walk', 5: 'SeaWorld San Antonio'}
            reference = next(r['Content'] for r in ast.literal_eval(query['reference_information'])
                             if r['Description'] == 'Attractions in San Antonio')
            if not all(name in reference and name not in str(plan) for name in choices.values()):
                raise ValueError('Counterfactual control is not applicable')
            for replace in [(), (4,), (5,), (4, 5)]:
                edited = copy.deepcopy(plan)
                for day in replace:
                    edited[day-1]['attraction'] = choices[day]+', San Antonio(Texas);'
                print('Row 42, changed days', replace, 'after', rules[2](query, edited),
                      file=sys.stderr)
    print('Within Current City', dict(zip(versions, passed)), 'out of', len(records),
          file=sys.stderr)


if __name__ == '__main__':
    main()
