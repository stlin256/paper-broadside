"""Recreate the optional local inference run. Output files are private, never publish."""
import argparse
import hashlib
import http.client
import json
import os
from pathlib import Path
import time
import zipfile

MODEL = 'qwen3.5:35b'
DIGEST = '3460ffeede5453ead027dbd2f821b12ad0aa3de54630971993babdb2165221f7'
VERSION = '0.40.26'
ARCHIVE = 'cb45b11a4133c6bc1d6a44b0f8e701335ff1e543195db1103472e575857f7f64'
PROMPT = '56d22ad4f382169c2b8a11ff4c982a4a1bea096c8152b0f0b85b64686b157c30'
TASKS = ['passage_count', 'passage_retrieval_en', 'passage_retrieval_zh']
OPTIONS = dict(temperature=0, seed=42, num_ctx=65536, num_predict=32)


def call(path, body=None):
    c = http.client.HTTPConnection('127.0.0.1', 11434, timeout=1200)
    try:
        c.request('GET' if body is None else 'POST', '/api/' + path,
                  None if body is None else json.dumps(body, ensure_ascii=False).encode(),
                  {'Content-Type': 'application/json'})
        r = c.getresponse()
        if r.status != 200:
            raise RuntimeError('local API HTTP ' + str(r.status))
        return json.load(r)
    finally:
        c.close()


def check():
    if call('version')['version'] != VERSION:
        raise ValueError('Use the recorded Ollama version.')
    if not any(m['name'] == MODEL and m['digest'] == DIGEST for m in call('tags')['models']):
        raise ValueError('Use the recorded local model digest.')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('repo', type=Path)
    ap.add_argument('archive', type=Path)
    ap.add_argument('private', type=Path)
    ap.add_argument('--limit', type=int, choices=range(1,201), default=200, metavar='N')
    args = ap.parse_args()
    os.umask(0o077)
    args.private.mkdir(mode=0o700, exist_ok=True)
    if args.private.is_symlink() or args.private.stat().st_mode & 0o077:
        raise ValueError('Use a private directory.')
    prompt_file = (args.repo / 'config' / 'dataset2prompt.json').read_bytes()
    if hashlib.sha256(prompt_file).hexdigest() != PROMPT or hashlib.sha256(args.archive.read_bytes()).hexdigest() != ARCHIVE:
        raise ValueError('Unexpected inputs.')
    fmt = json.loads(prompt_file)
    with zipfile.ZipFile(args.archive) as z:
        rows = [[json.loads(v) for v in z.read('data/'+t+'.jsonl').splitlines()] for t in TASKS]
    check()
    for i in range(args.limit):
        for j, t in enumerate(TASKS):
            q = rows[j][i]
            formatted = fmt[t].format(context=q['context'], input=q['input'])
            body = dict(model=MODEL, messages=[dict(role='user', content=formatted)],
                        stream=False, think=False, options=OPTIONS, keep_alive='10m')
            dest = args.private / f'{j+1}-{i+1:03d}.json'
            request_id = hashlib.sha256(json.dumps(body, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
            if dest.exists():
                if json.loads(dest.read_text())['input'] != request_id:
                    raise ValueError('Incompatible saved results.')
                continue
            check()
            for attempt in range(1,4):
                try:
                    r = call('chat', body)
                    break
                except (OSError, http.client.HTTPException, RuntimeError) as e:
                    print('transport failure',j+1,i+1,attempt,type(e).__name__,flush=True)
                    if attempt == 3:
                        raise
                    time.sleep(3)
            if not r['done'] or r['model']!=MODEL or r['message'].get('thinking') or r['message'].get('tool_calls'):
                raise ValueError('Unexpected response mode.')
            a = r['message']['content']
            n = r.get('prompt_eval_count',0)
            if not 0 < n < OPTIONS['num_ctx'] - OPTIONS['num_predict']:
                raise ValueError('Check the context limit.')
            meta = dict(prompt=n, generated=r.get('eval_count',0), attempts=attempt,
                        reason=r.get('done_reason',''), elapsed=r['total_duration'],
                        prefill=r.get('prompt_eval_duration',0))
            raw = dict(task=j+1, row=i+1, pred=a, input=request_id, **meta)
            tmp = dest.with_suffix('.tmp')
            tmp.write_text(json.dumps(raw, ensure_ascii=False)+'\n',encoding='utf-8')
            tmp.replace(dest)
            ps = next(m for m in call('ps')['models'] if m['digest']==DIGEST)
            print(time.strftime('%FT%TZ', time.gmtime()),j+1,i+1,n,meta['generated'],
                  meta['reason'],round(meta['elapsed']/1e9,3),ps.get('size',0),ps.get('size_vram',0),
                  ps.get('context_length',0),flush=True)
    check()


if __name__ == '__main__':
    main()
