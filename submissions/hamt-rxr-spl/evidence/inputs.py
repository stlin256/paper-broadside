"""Validate authorized local HAMT/RxR files before running the model.
No network access. HDF5 and NumPy required. Only use trusted local files.
"""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

import h5py
import numpy as np

HERE = Path(__file__).resolve().parent


def need(ok, label):
    if not ok:
        raise ValueError(label)


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def verify(root, manifest, drop):
    for line in (HERE/manifest).read_text(encoding='ascii').splitlines():
        sha,name = line.split()
        rel = Path(name)
        need(not rel.is_absolute() and '..' not in rel.parts, 'manifest')
        need(digest(root.joinpath(*rel.parts[drop:]))==sha, 'SHA-256: '+name)


def index(rows):
    table = {}
    for row in rows:
        item = json.loads(row)
        k = item['instruction_id']
        need(k not in table,'duplicate ID')
        table[k] = item
    return table


def main(data, rxr):
    verify(data,'inputs.txt',1)
    verify(rxr,'rxr.sha256',0)
    print('SHA-256 of features, two encoded files and four RxR archives matched')
    root = data/'R2R'
    expected = set()
    maps = sorted((root/'connectivity').glob('*_connectivity.json'))
    need(len(maps)==90,'wrong number of maps')
    for file in maps:
        scan = file.name.split('_')[0]
        expected.update(scan+'_'+x['image_id'] for x in json.loads(file.read_bytes()) if x['included'])
    with h5py.File(root/'features'/'pth_vit_base_patch32_224_clip.hdf5','r') as features:
        need(set(features.keys())==expected,'feature coverage')
        for k in sorted(expected):
            need(isinstance(features.get(k,getlink=True),h5py.HardLink),'external link')
            item = features[k]
            need(isinstance(item,h5py.Dataset) and not item.is_virtual and not item.external,'storage')
            need(item.shape==(36,512) and str(item.dtype)=='float64','feature shape or type')
            need(np.isfinite(item[...]).all(),'feature not finite')
        print('Features',len(expected),'x 36 x 512 float64; all nodes and values checked')
    used, ids = set(),set()
    for name,n in [('seen',8813),('unseen',13652)]:
        stem = 'rxr_val_'+name
        with (data/'RxR'/'annotations'/(stem+'_guide_enc_xlmr.jsonl')).open('rb') as f:
            encoded = index(f)
        with gzip.open(rxr/(stem+'_guide.jsonl.gz'),'rb') as f:
            guide = index(f)
        with gzip.open(rxr/(stem+'_follower.jsonl.gz'),'rb') as f:
            follower = index(f)
        need(len(guide)==n and guide.keys()==encoded.keys()==follower.keys(),'wrong split')
        need(not ids.intersection(guide),'overlap between splits')
        ids.update(guide)
        for i,r in guide.items():
            need(all(encoded[i][key]==r[key] for key in
                     ('path_id','scan','path','heading','instruction','language','split')),'different guide')
            need(follower[i]['path'][0]==r['path'][0],'wrong start')
            need(all(r['scan']+'_'+k in expected for k in r['path']+follower[i]['path']),'unknown node')
            need(all(type(x)==int and x>=0 for x in encoded[i]['instr_encoding']),'encoding')
            used.add(r['scan'])
        cut = sum(len(v['instr_encoding'])>250 for v in encoded.values())
        print(name,'aligned instructions, scenes, encodings longer than 250:',n,
              len({r['scan'] for r in guide.values()}),cut)
    print('Total distinct IDs, scenes:',len(ids),len(used))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data',type=Path)
    parser.add_argument('rxr',type=Path)
    args = parser.parse_args()
    main(args.data,args.rxr)
