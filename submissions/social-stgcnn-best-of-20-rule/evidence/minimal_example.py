"""Toy controls and one real two-pedestrian scene. Usage: python minimal_example.py <sgan_repo> <out_dir>"""
import sys, ast, torch
sgan, out = sys.argv[1:3]
tree = ast.parse(open(f'{sgan}/scripts/evaluate_model.py', encoding='utf8').read()); ns = {'torch': torch}
exec(compile(ast.Module([n for n in tree.body if getattr(n, 'name', '') == 'evaluate_helper'], []), 'sgan', 'exec'), ns)
def both(E):  # E: samples x pedestrians, one scene
    E = torch.tensor(E); n = E.shape[1]
    per_ped = sum(min(E[:, i].tolist()) for i in range(n)) / n        # Social-STGCNN test.py L120-125
    scene = ns['evaluate_helper'](list(E), torch.tensor([[0, n]])).item() / n   # Social-GAN, verbatim
    return round(per_ped, 4), round(scene, 4)
print('toy  normal control, same sample best for both :', both([[.2, .2], [.8, .8]]))
print('toy  counterexample, swap one pair of entries  :', both([[.2, .8], [.8, .2]]))
print('toy  one sample only                           :', both([[.2, .8]]))
print('toy  one pedestrian only                       :', both([[.2], [.8]]))
K = 20
for name in ('eth', 'zara1'):
    d = torch.load(f'{out}/{name}.pt', weights_only=True)
    torch.manual_seed(0); torch.empty((), dtype=torch.int64).random_()
    shown = 0
    for i, (p, last, gt) in enumerate(zip(d['params'], d['obs_last'], d['gt_rel'])):
        sx, sy, r = p[..., 2].exp(), p[..., 3].exp(), p[..., 4].tanh()
        m = torch.distributions.MultivariateNormal(p[..., :2], torch.stack([sx*sx, r*sx*sy, r*sx*sy, sy*sy], -1).view(*sx.shape, 2, 2))
        e = torch.stack([((m.sample().cumsum(0) + last) - (gt.cumsum(0) + last)).norm(dim=-1) for _ in range(K)])
        a = e.mean(1)
        if last.shape[0] != 2: continue
        b = a.argmin(0).tolist(); s = int(a.sum(1).argmin())
        if len({*b, s}) == 3 and shown < 6:
            shown += 1
            print(f'{name} scene#{i}', 'best A/B/scene samples', [x+1 for x in b], s+1, [[round(v, 3) for v in a[k].tolist()] for k in (*b, s)], 'rules', both(a.tolist()))
