"""Optional verification. Execute only line ranges of SHA-256 checked upstream code, CPU.
Requires audit.py, torch 2.8.0, scipy 1.17.0, networkx 3.5 and numpy 2.3.5.
From the input checkout, run python /path/to/check_path.py /path/to/results.json
"""
from pathlib import Path
import hashlib
import json
import os
import re
import shlex
import sys
import textwrap
import networkx as nx
import numpy as np
import torch as th
from audit import check, predict

def verified(file, digest):
    b = Path(file).read_bytes()
    check(hashlib.sha256(b).hexdigest() == digest)
    return b.decode().splitlines()

def part(lines, start, end, env):
    # Inclusive, 1-based. No editing beyond common leading whitespace.
    exec(textwrap.dedent('\n'.join(lines[start-1:end])), env)

loader = verified('utils_data.py','6597073b0fb30e7aca445ea0151a998f6b3262b4c4383f22fa7810e23746a85d')
training = verified('train_GeomGCN.py','97fd067e3682cb9799e65613c421f235a1da2ed5648d0ef71b5af1ead2e73dad')
commands = verified('NewTableThreeGeomGCN_runs.txt','ed89225c1a05ed1e6621ceb6135cd7f230a2753553887af465cd93f07b59888f')
results = json.loads(Path(sys.argv[1]).read_text())['datasets']
for d in ['squirrel','chameleon']:
    env = dict(os=os, re=re, nx=nx, np=np, th=th, dataset_name=d,
               embedding_mode='GeomGCN', embedding_method='poincare')
    part(loader,39,91,env)
    G, y = env['G'], env['labels'].tolist()
    check(sorted(G.nodes) == list(range(len(y))))
    keys = [frozenset((set(G[i])|set(G.pred[i])) - {i}) for i in range(len(y))]
    part(loader,98,129,env)
    check(G.number_of_edges() == results[d]['meta']['combined_pairs']+len(y))
    tagged = [frozenset((v,G[v][i]['subgraph_idx']) for v in G.pred[i] if v!=i)
              for i in range(len(y))]
    count = 0
    for line, cmd in enumerate(commands,1):
        args = shlex.split(cmd)
        if not args or d not in args or 'poincare' not in args:
            continue
        split = args[args.index('--dataset_split')+1]
        check(split == f'splits/{d}_split_0.6_0.2_{count}.npz')
        env['splits_file_path'] = split
        part(loader,136,139,env)
        env['labels'] = np.array(y)
        part(loader,193,196,env)
        train, test = [th.where(env[k])[0].tolist() for k in ('train_mask','test_mask')]
        known = {i:y[i] for i in train}
        for name, k in [('simple',keys), ('typed_in',tagged)]:
            mode, memo = predict(k,known,test)
            # Feed constructed scores instead of model outputs to original argmax and accuracy.
            env['test_logp'] = th.nn.functional.one_hot(
                th.tensor([memo.get(i,mode) for i in range(len(y))]),5).float().log()
            part(training,162,163,env)
            target = results[d]['splits'][count][name]
            check(len(memo) == target['hit'])
            check(abs(env['test_acc']-target['correct']/len(test)) < 1e-7)
            print(d, line, name, len(test), target['correct'], '%.9f' % env['test_acc'])
        count += 1
    check(count == 10)
