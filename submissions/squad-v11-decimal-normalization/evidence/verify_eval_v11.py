# -*- coding: utf-8 -*-
"""E4 code-audit verification script for SQuAD v1.1 official evaluate-v1.1.py.

One-shot rerun of steps 2-5 of the E4 audit:
  2. normalization behaviour (string.punctuation + probes through official normalize_answer)
  3. four A/B/C/D evaluate() contrast runs on real dev-v1.1.json questions
  4. metric_max_over_ground_truths max-logic run
  5. independent stdlib-only reimplementation compared on >=7 probes

All numbers printed here are real run outputs.
"""
import argparse
import hashlib
import importlib.util
import io
import json
import os
import re
import string
import sys
from collections import Counter

BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(BASE, os.pardir, os.pardir))
# 可通过命令行参数或环境变量覆盖（默认相对布局，输出不含本机绝对路径）
OFFICIAL = os.environ.get('SQUAD_EVAL_SCRIPT',
                          os.path.join('data', 'evaluate-v1.1-official.py'))
DEV = os.environ.get('SQUAD_DEV_JSON',
                     os.path.join('data', 'dev-v1.1.json'))


def parse_args():
    ap = argparse.ArgumentParser(
        description='Rerun E4 verification for SQuAD v1.1 official evaluate-v1.1.py')
    ap.add_argument('--script', default=OFFICIAL,
                    help='path to official evaluate-v1.1.py '
                         '(env SQUAD_EVAL_SCRIPT, default: %(default)s)')
    ap.add_argument('--dataset', default=DEV,
                    help='path to dev-v1.1.json '
                         '(env SQUAD_DEV_JSON, default: %(default)s)')
    return ap.parse_args()

DECIMAL_QID = '56bf6b303aeaaa14008c960c'   # gold answers: ['99.4', '99.4', '99.4.']
THOUSAND_QID = '56d6f2960d65d21400198288'  # gold answers: ['3,837', '3,837', '3,837']


def banner(title):
    print()
    print('=' * 70)
    print(title)
    print('=' * 70)


def load_official():
    spec = importlib.util.spec_from_file_location('evaluate_v11_official', OFFICIAL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sha256_and_size(path):
    data = open(path, 'rb').read()
    return len(data), hashlib.sha256(data).hexdigest()


def make_mini_dataset(dev_data, qid):
    """Extract the single QA with qid from dev-v1.1.json into a 1-question dataset."""
    for article in dev_data:
        for paragraph in article['paragraphs']:
            for qa in paragraph['qas']:
                if qa['id'] == qid:
                    return [{
                        'title': article.get('title', ''),
                        'paragraphs': [{
                            'context': paragraph['context'],
                            'qas': [{'id': qa['id'], 'question': qa['question'],
                                     'answers': qa['answers']}],
                        }],
                    }]
    raise ValueError('qid not found: ' + qid)


def run_eval(off, dataset, prediction_text, qid, label):
    with open(os.devnull, 'w') as devnull:
        old_stderr = sys.stderr
        sys.stderr = devnull  # silence 'Unanswered' messages; not expected here
        try:
            result = off.evaluate(dataset, {qid: prediction_text})
        finally:
            sys.stderr = old_stderr
    print('[%s] qid=%s prediction=%r -> exact_match=%r f1=%r'
          % (label, qid, prediction_text, result['exact_match'], result['f1']))
    return result


def main():
    args = parse_args()
    global OFFICIAL, DEV
    OFFICIAL, DEV = args.script, args.dataset

    banner('0. FILE HASH / SIZE')
    size, digest = sha256_and_size(OFFICIAL)
    print('official script: %s' % OFFICIAL)
    print('bytes=%d  sha256=%s' % (size, digest))
    dsize, ddigest = sha256_and_size(DEV)
    print('dev dataset:   %s' % DEV)
    print('bytes=%d  sha256=%s' % (dsize, ddigest))

    off = load_official()

    banner('1. string.punctuation')
    print('repr(string.punctuation) = %r' % string.punctuation)
    print('len(string.punctuation)  = %d' % len(string.punctuation))

    banner('2. normalize_answer probes (official)')
    probes = ['99.4', '3,837', '99.4.', 'St. Louis', '67.9']
    for p in probes:
        print('normalize_answer(%r) = %r' % (p, off.normalize_answer(p)))

    dev_json = json.load(open(DEV, encoding='utf-8'))

    banner('3. FOUR-CONTRAST evaluate() RUNS (1-question mini datasets)')
    ds_dec = make_mini_dataset(dev_json['data'], DECIMAL_QID)
    ds_thou = make_mini_dataset(dev_json['data'], THOUSAND_QID)
    print('decimal-case  qid=%s gold_answers=%r'
          % (DECIMAL_QID, [a['text'] for a in ds_dec[0]['paragraphs'][0]['qas'][0]['answers']]))
    print('thousand-case qid=%s gold_answers=%r'
          % (THOUSAND_QID, [a['text'] for a in ds_thou[0]['paragraphs'][0]['qas'][0]['answers']]))
    # A: gold thousand-separator form '3,837' vs prediction without comma '3837'
    run_eval(off, ds_thou, '3837', THOUSAND_QID, 'A equivalent-form thousand')
    # B: gold '99.4' vs prediction '994' (decimal point removed -> digits changed)
    run_eval(off, ds_dec, '994', DECIMAL_QID, 'B value-changed decimal')
    # C: gold '99.4' vs prediction '99.5'
    run_eval(off, ds_dec, '99.5', DECIMAL_QID, 'C near-value control')
    # D: gold '99.4' vs prediction '99.4' (identical)
    run_eval(off, ds_dec, '99.4', DECIMAL_QID, 'D original answer')

    banner('4. MAX LOGIC: metric_max_over_ground_truths')
    golds = ['100', '99.4', '95']
    pred = '994'
    val = off.metric_max_over_ground_truths(off.exact_match_score, pred, golds)
    print('ground_truths=%r prediction=%r' % (golds, pred))
    print('metric_max_over_ground_truths(exact_match_score, %r, %r) = %r' % (pred, golds, val))
    for g in golds:
        print('  exact_match_score(%r, %r) = %r   (normalized: %r vs %r)'
              % (pred, g, off.exact_match_score(pred, g),
                 off.normalize_answer(pred), off.normalize_answer(g)))
    val_f1 = off.metric_max_over_ground_truths(off.f1_score, pred, golds)
    print('metric_max_over_ground_truths(f1_score, %r, %r) = %r' % (pred, golds, val_f1))
    for g in golds:
        print('  f1_score(%r, %r) = %r' % (pred, g, off.f1_score(pred, g)))

    banner('5. INDEPENDENT STDLIB-ONLY REIMPLEMENTATION vs OFFICIAL')

    # --- independent implementation, written from the SQuAD paper's common
    # definition (lowercase, strip punctuation, drop articles, collapse
    # whitespace) WITHOUT looking at official internals ---
    PUNC_TABLE = {ord(c): None for c in string.punctuation}

    def indep_normalize(s):
        s = s.lower()
        s = s.translate(PUNC_TABLE)
        s = re.sub(r'\b(a|an|the)\b', ' ', s)
        return ' '.join(s.split())

    def indep_em(pred, gold):
        return indep_normalize(pred) == indep_normalize(gold)

    def indep_f1(pred, gold):
        pt = indep_normalize(pred).split()
        gt = indep_normalize(gold).split()
        common = Counter(pt) & Counter(gt)
        n = sum(common.values())
        if n == 0:
            return 0
        prec = 1.0 * n / len(pt)
        rec = 1.0 * n / len(gt)
        return 2 * prec * rec / (prec + rec)

    probes2 = [
        'The Quick, Brown Fox!',      # case + punctuation + article
        'a an the',                   # articles only
        '  spaced   out  ',           # extra whitespace
        '3,837',                      # thousand separator
        '99.4',                       # decimal point
        'St. Louis, MO.',             # mixed punctuation
        '',                           # empty string
        'HeLLo   THE  WORld,,,',      # mixed case/space/punct
    ]
    all_match = True
    for p in probes2:
        o = off.normalize_answer(p)
        i = indep_normalize(p)
        ok = (o == i)
        all_match = all_match and ok
        print('probe=%r  official=%r  independent=%r  match=%s' % (p, o, i, ok))
    em_pairs = [('99.4', '99.4.'), ('3,837', '3837'), ('994', '99.4'),
                ('The answer', 'answer'), ('', '')]
    for pred, gold in em_pairs:
        oe = off.exact_match_score(pred, gold)
        ie = indep_em(pred, gold)
        of = off.f1_score(pred, gold)
        iff = indep_f1(pred, gold)
        ok = (oe == ie) and (abs(of - iff) < 1e-12)
        all_match = all_match and ok
        print('pair=(%r, %r) official_em=%r indep_em=%r official_f1=%r indep_f1=%r match=%s'
              % (pred, gold, oe, ie, of, iff, ok))
    print('ALL PROBES MATCH OFFICIAL: %s' % all_match)

    banner('DONE')


if __name__ == '__main__':
    main()
