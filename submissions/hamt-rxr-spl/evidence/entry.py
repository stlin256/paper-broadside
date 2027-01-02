"""Drive the authors' original r2r.main.valid in a fresh directory.
Only local, authorized val_seen and val_unseen data. No remote access or training.
This script writes predictions and upstream logs for private use only.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import sys
import threading

HERE = Path(__file__).resolve().parent


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('finetune_src','dataset','sim','config_parent','output'):
        p.add_argument(name, type=lambda x: Path(x).resolve())
    p.add_argument('--limit',type=int,default=0)
    p.add_argument('--resume-seen', type=lambda x: Path(x).resolve(),
                   help='complete seen JSON from a previous native run, never a partial file')
    p.add_argument('--seen-sha256', help='previously recorded checksum, only with --resume-seen')
    a = p.parse_args()
    if (a.resume_seen is None) != (a.seen_sha256 is None):
        p.error('--resume-seen and --seen-sha256 must be provided together')
    os.umask(0o077)
    helper = importlib.util.spec_from_file_location('companion', HERE/'predict.py')
    m = importlib.util.module_from_spec(helper)
    helper.loader.exec_module(m)
    src = a.finetune_src
    for row in (HERE/'hamt.sha256').read_text().splitlines():
        digest,name = row.split()
        m.require(m.sha(src/name)==digest, name)
    m.require(m.sha(a.dataset/m.RESUME)==m.WEIGHT,'checkpoint')
    m.require(m.sha(a.config_parent/'xlm-roberta-base/config.json')==m.CONFIG,'config')
    a.output.mkdir(parents=True, exist_ok=False)
    os.chdir(a.config_parent)
    os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1',
                      TORCH_FORCE_WEIGHTS_ONLY_LOAD='1', HF_HUB_DISABLE_TELEMETRY='1')
    import numpy as np
    if 'bool' not in np.__dict__:
        np.bool = np.bool_
    import torch
    import tensorboardX
    m.require(torch.cuda.is_available(), 'CUDA or ROCm needed')
    sys.path[:0] = [str(src),str(a.sim)]
    from r2r import main as native
    m.require(Path(native.__file__).resolve()==src/'r2r/main.py','wrong source root')
    print('Native valid, tensorboardX',tensorboardX.__version__,
          'torch',torch.__version__,'grad enabled',torch.is_grad_enabled(),flush=True)
    args = m.options(src,a.dataset,a.output)
    native.set_random_seed(args.seed)
    db = native.ImageFeaturesDB(args.img_ft_file,args.image_feat_size)
    envs, ids = {}, {}
    for name in ('val_seen','val_unseen'):
        records = native.construct_instrs(args.anno_dir,args.dataset,[name],max_instr_len=args.max_instr_len)
        m.require(0<=a.limit<=len(records),'invalid limit')
        if a.limit:
            records = sorted(records,key=lambda v:v['instruction_id'])[:a.limit]
        ids[name] = {x['instr_id'] for x in records}
        m.require(len(records)==len(ids[name])>=args.batch_size,'IDs')
        envs[name] = native.R2RBatch(db, records, args.connectivity_dir, batch_size=args.batch_size,
                                    angle_feat_size=args.angle_feat_size,seed=args.seed,
                                    sel_data_idxs=None,name=name)
    if a.resume_seen is not None:
        # r2r.main.valid skips complete files. Only supply a checked whole split.
        m.require(a.resume_seen.is_file() and a.resume_seen.name=='submit_val_seen.json',
                  'expected a finished native seen file')
        m.require(m.sha(a.resume_seen)==a.seen_sha256, 'seen digest mismatch')
        payload = a.resume_seen.read_bytes()
        saved = json.loads(payload)
        m.require(len(saved)==len(ids['val_seen']) and
                  {r['instr_id'] for r in saved}==ids['val_seen'],'seen IDs')
        target = Path(args.pred_dir)/a.resume_seen.name
        with target.open('xb') as f:
            f.write(payload)
        m.require(m.sha(target)==a.seen_sha256, 'seen copy failed')
        print('Native resume, whole val_seen from previous native run',len(saved),a.seen_sha256)
    stop = threading.Event()
    def progress():
        while not stop.wait(60):
            print('Approximate batch cursors',*[env.ix for env in envs.values()],flush=True)
    thread = threading.Thread(target=progress,daemon=True)
    thread.start()
    try:
        native.valid(args,None,envs,rank=0)
    finally:
        stop.set()
        thread.join()
    for name in ids:
        f = Path(args.pred_dir)/('submit_'+name+'.json')
        predictions = json.loads(f.read_bytes())
        m.require({r['instr_id'] for r in predictions}==ids[name] and
                  len(predictions)==len(ids[name]),'incomplete')
        print('Native prediction',name,len(predictions),m.sha(f),flush=True)


if __name__=='__main__':
    main()
