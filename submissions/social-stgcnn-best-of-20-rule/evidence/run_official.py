"""Run the released Social-STGCNN evaluation (commit ebd57aaf) on CPU, unmodified test().
Shims: .cuda() -> no-op, nx.from_numpy_matrix -> nx.from_numpy_array (renamed in networkx 3), num_workers=0, scipy.errstate alias.
Usage: python run_official.py <repo> <dataset> <out_dir> <seed>"""
import sys, os, pickle, time, argparse
repo, name, out, seed = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
import numpy as np, torch, networkx as nx
torch.set_num_threads(2)
torch.Tensor.cuda = lambda self, *a, **k: self
torch.nn.Module.cuda = lambda self, *a, **k: self
import scipy
scipy.errstate = np.errstate  # networkx 3.1 calls scipy.errstate, removed from scipy 1.13
if not hasattr(nx, 'from_numpy_matrix'): nx.from_numpy_matrix = nx.from_numpy_array
sys.path.insert(0, repo)
src = open(os.path.join(repo, 'test.py'), encoding='utf8').read().split("paths = [")[0]  # definitions only
ns = {'__name__': 'official_test'}; exec(compile(src, 'test.py', 'exec'), ns)

class SafeUnpickler(pickle.Unpickler):
    def find_class(self, m, n):
        if (m, n) == ('argparse', 'Namespace'): return argparse.Namespace
        raise pickle.UnpicklingError(f'{m}.{n}')
ck = os.path.join(repo, 'checkpoint', 'social-stgcnn-' + name)
args = SafeUnpickler(open(os.path.join(ck, 'args.pkl'), 'rb')).load()
t = time.time()
ds = ns['TrajectoryDataset'](os.path.join(repo, 'datasets', args.dataset, 'test') + '/', obs_len=args.obs_seq_len,
                             pred_len=args.pred_seq_len, skip=1, norm_lap_matr=True)
model = ns['social_stgcnn'](n_stgcnn=args.n_stgcnn, n_txpcnn=args.n_txpcnn, output_feat=args.output_size,
                            seq_len=args.obs_seq_len, kernel_size=args.kernel_size, pred_seq_len=args.pred_seq_len)
model.load_state_dict(torch.load(os.path.join(ck, 'val_best.pth'), map_location='cpu', weights_only=True))
model.eval()
ns['loader_test'] = torch.utils.data.DataLoader(ds, batch_size=1, shuffle=False, num_workers=0); ns['model'] = model
# cache predicted distribution parameters so that the scoring rules can be replayed for many seeds
with torch.no_grad():
    params = [model(b[6].permute(0, 3, 1, 2), b[7].squeeze())[0].permute(0, 2, 3, 1).squeeze(0) for b in ns['loader_test']]
torch.save({'params': params, 'obs_last': [ds[i][0][:, :, -1] for i in range(len(ds))], 'gt_rel': [ds.v_pred[i] for i in range(len(ds))]},
           os.path.join(out, f'{name}.pt'))
t1 = time.time(); torch.manual_seed(seed)
ade, fde, _ = ns['test'](20)
print(f'{name} scenes={len(ds)} peds={ds.obs_traj.shape[0]} official_ADE={ade:.6f} official_FDE={fde:.6f} seed={seed} prep={t1-t:.0f}s test={time.time()-t1:.0f}s')
