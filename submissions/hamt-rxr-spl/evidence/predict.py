"""Offline inference on authorized local data. Outputs private trajectories.
Usage and input layout in GUIDE.md. No training or test split is evaluated.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import sys
import time
import threading

HERE = Path(__file__).resolve().parent
WEIGHT = 'c1789d2ae9d6331a60503245dfdf9c41991859b3fa0e2311442964ebe3d183e9'
CONFIG = 'd66ed8cd4f2a93b358c245e50736fa389ed4f35c0bae7aad0b32abb20c62b579'
RESUME = 'RxR/trained_models/vitbase.clip-finetune/best_val_unseen'


def require(ok, why):
    if not ok:
        raise ValueError(why)


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def options(src, root, out):
    # Only read the flags. Do not execute the upstream shell script, which also trains.
    script = (src / 'scripts/run_rxr.sh').read_text().split('# train')[0]
    flags = script.split('flag="')[1].split('"')[0] + ' ' + script.split('$flag')[1].replace(chr(92), '')
    for name, value in re.findall(r'^(\w+)=(.*)$', script, re.M):
        flags = flags.replace('${'+name+'}', value)
    require('$' not in flags, 'unresolved variable')
    argv = shlex.split(flags)
    for flag, value in [('--root_dir', root), ('--output_dir', out),
                        ('--resume_file', root / RESUME)]:
        argv[argv.index(flag) + 1] = str(value)
    from r2r.parser import parse_args
    original = sys.argv
    try:
        sys.argv = ['r2r/main.py'] + argv
        args = parse_args()
    finally:
        sys.argv = original
    require(args.dataset == 'rxr' and args.test and args.submit and args.world_size == 1, 'mode')
    require((args.batch_size, args.seed, args.max_action_len, args.max_instr_len) ==
            (8, 0, 20, 250), 'batch or length')
    require(args.features == 'vitbase_clip' and args.image_feat_size == 512 and
            args.ob_type == 'pano' and args.no_lang_ca and not args.resume_optimizer, 'features')
    return args


def run():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('finetune_src', 'dataset', 'sim', 'config_parent', 'output'):
        p.add_argument(name, type=lambda s: Path(s).resolve())
    p.add_argument('--split', choices=['seen', 'unseen'], required=True)
    p.add_argument('--limit', type=int, default=0)
    p.add_argument('--load-only', action='store_true')
    p.add_argument('--progress', action='store_true',
                   help='print counts every minute; does not alter batches or save partial files')
    opt = p.parse_args()
    os.umask(0o077)
    src, root = opt.finetune_src, opt.dataset
    for row in (HERE / 'hamt.sha256').read_text().splitlines():
        digest, name = row.split()
        require(sha(src / name) == digest, name)
    require(sha(root / RESUME) == WEIGHT, 'checkpoint SHA-256')
    require(sha(opt.config_parent/'xlm-roberta-base/config.json') == CONFIG, 'config SHA-256')
    opt.output.mkdir(exist_ok=True, parents=True)
    os.chdir(opt.config_parent)
    os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1',
                      TORCH_FORCE_WEIGHTS_ONLY_LOAD='1', HF_HUB_DISABLE_TELEMETRY='1')
    import numpy as np
    import torch
    import transformers
    if 'bool' not in np.__dict__:
        np.bool = np.bool_
    print('Python', sys.version.split()[0], 'NumPy', np.__version__, 'PyTorch', torch.__version__,
          'HIP', torch.version.hip, 'Transformers', transformers.__version__)
    require(torch.cuda.is_available(), 'CUDA or ROCm needed')
    print('Device', torch.cuda.get_device_name(0))
    sys.path[:0] = [str(src), str(opt.sim)]
    from utils.misc import set_random_seed
    from r2r.agent_cmt import Seq2SeqCMTAgent
    from r2r.env import R2RBatch
    from r2r.data_utils import ImageFeaturesDB, construct_instrs
    args = options(src, root, opt.output)
    set_random_seed(args.seed)
    agent = Seq2SeqCMTAgent(args, None, rank=0)
    # Check even missing parameters, which upstream load can fill from random initialization.
    loaded = torch.load(args.resume_file, map_location='cpu', weights_only=True)
    for name in ['vln_bert', 'critic']:
        state = loaded[name]['state_dict']
        # These distributed checkpoint keys have the module prefix handled by upstream.
        require(all(k.startswith('module.') for k in state), 'distributed state')
        state = {k.removeprefix('module.'): v for k,v in state.items()}
        expected = getattr(agent, name).state_dict()
        require(state.keys() == expected.keys(), 'incompatible checkpoint keys: ' + name)
        require(all(state[k].shape == expected[k].shape for k in expected), 'shapes')
    iteration = agent.load(args.resume_file)
    for name in ['vln_bert', 'critic']:
        tensors = getattr(agent, name).state_dict()
        require(all(torch.equal(v.cpu(), loaded[name]['state_dict']['module.'+k])
                    for k,v in tensors.items()), 'tensor mismatch')
        print(name, 'tensors matched', len(tensors))
    del loaded
    print('Upstream load, iteration', iteration, flush=True)
    if opt.load_only:
        return
    split = 'val_' + opt.split
    file = opt.output / ('submit_' + split + '.json')
    require(not file.exists(), 'pick a new output folder')
    rows = construct_instrs(args.anno_dir, 'rxr', [split], max_instr_len=args.max_instr_len)
    require(0 <= opt.limit <= len(rows), 'sample')
    if opt.limit:
        rows = sorted(rows, key=lambda x:x['instruction_id'])[:opt.limit]
    expected = {r['instr_id'] for r in rows}
    require(len(expected) == len(rows) >= args.batch_size, 'IDs')
    env = R2RBatch(ImageFeaturesDB(args.img_ft_file, args.image_feat_size), rows,
                   args.connectivity_dir, batch_size=args.batch_size,
                   angle_feat_size=args.angle_feat_size, seed=args.seed, name=split)
    agent.env = env
    t0 = time.monotonic()
    def progress():
        while not finished.wait(60):
            print('Completed IDs', split, len(agent.results), 'of', len(expected), flush=True)
    finished = threading.Event()
    if opt.progress:
        observer = threading.Thread(target=progress, daemon=True)
        observer.start()
    try:
        with torch.no_grad():
            agent.test(use_dropout=False, feedback='argmax', iters=None)
    finally:
        finished.set()
        if opt.progress:
            observer.join()
    preds = agent.get_results()
    require(len(preds) == len(expected) and {r['instr_id'] for r in preds} == expected, 'coverage')
    require(all(1 <= len(r['trajectory']) <= 21 for r in preds), 'steps')
    text = json.dumps(preds, sort_keys=True, indent=4, separators=(',', ': '), allow_nan=False)
    with file.open('x') as f:
        f.write(text)
    print(split, 'predictions', len(preds), 'seconds', round(time.monotonic()-t0, 3),
          'private file SHA-256', sha(file), flush=True)
    summary, _ = env.eval_metrics(preds)
    print('upstream', {k:round(float(v),10) for k,v in summary.items()}, flush=True)


if __name__ == '__main__':
    run()
