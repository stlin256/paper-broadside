"""Replay four selection rules on identical samples drawn from the released weights.
Usage: python rescore.py <sgan_repo> <out_dir> <dataset> <n_seeds>   (needs <dataset>.pt written by run_official.py)"""
import sys, ast, json, torch
sgan, out, name, S = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
torch.set_num_threads(2); K = 20
# take evaluate_helper verbatim from the Social-GAN release
tree = ast.parse(open(f'{sgan}/scripts/evaluate_model.py', encoding='utf8').read())
ns = {'torch': torch}
exec(compile(ast.Module([n for n in tree.body if getattr(n, 'name', '') == 'evaluate_helper'], []), 'sgan', 'exec'), ns)
d = torch.load(f'{out}/{name}.pt', weights_only=True)
dist = []
for p, last, gt in zip(d['params'], d['obs_last'], d['gt_rel']):
    sx, sy, r = p[..., 2].exp(), p[..., 3].exp(), p[..., 4].tanh()
    cov = torch.stack([sx*sx, r*sx*sy, r*sx*sy, sy*sy], -1).view(*sx.shape, 2, 2)
    dist.append((torch.distributions.MultivariateNormal(p[..., :2], cov), last, gt.cumsum(0) + last))
sizes = [l.shape[0] for _, l, _ in dist]; ends = torch.tensor(sizes).cumsum(0)
sse = torch.stack([ends - torch.tensor(sizes), ends], 1); N = int(ends[-1])
def errors(draw):
    a, f = [], []
    for mvn, last, gt in dist:
        e = torch.stack([((draw(mvn).cumsum(0) + last) - gt).norm(dim=-1) for _ in range(K)])  # K,T,ped
        a.append(e.mean(1)); f.append(e[:, -1])
    return torch.cat(a, 1), torch.cat(f, 1)   # K, N
def shared(mvn):  # same per-pedestrian marginals, one noise vector per time step shared by the whole scene
    z = torch.randn(mvn.loc.shape[0], 1, 2).expand_as(mvn.loc)
    return mvn.loc + (mvn.scale_tril @ z.unsqueeze(-1)).squeeze(-1)
def rules(a, f):
    ia, jf = a.argmin(0), f.argmin(0); n = torch.arange(N)
    return {'ped_separate_ADE': a.min(0)[0].mean().item(), 'ped_separate_FDE': f.min(0)[0].mean().item(),
            'ped_single_ADE': a[ia, n].mean().item(), 'ped_single_FDE': f[ia, n].mean().item(),
            'different_sample_pct': 100*(ia != jf).float().mean().item(),
            'scene_ADE': (ns['evaluate_helper'](list(a), sse)/N).item(), 'scene_FDE': (ns['evaluate_helper'](list(f), sse)/N).item(),
            'one_draw_ADE': a.mean().item(), 'one_draw_FDE': f.mean().item()}
res = []
for s in range(S):
    torch.manual_seed(s); torch.empty((), dtype=torch.int64).random_()  # DataLoader consumes one draw before iterating
    r = rules(*errors(lambda m: m.sample())); r['seed'] = s
    torch.manual_seed(s); q = rules(*errors(shared)); r.update({'sharednoise_'+k: q[k] for k in ('ped_separate_ADE', 'ped_separate_FDE', 'scene_ADE', 'scene_FDE')})
    res.append(r)
json.dump({'dataset': name, 'scenes': len(sizes), 'peds': N, 'mean_peds': N/len(sizes), 'runs': res}, open(f'{out}/{name}.json', 'w'), indent=1)
m = {k: sum(x[k] for x in res)/S for k in res[0]}
print(name, N, 'seed0 %.6f/%.6f' % (res[0]['ped_separate_ADE'], res[0]['ped_separate_FDE']), {k: round(v, 3) for k, v in m.items() if k != 'seed'})
