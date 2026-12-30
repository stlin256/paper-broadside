"""复现：用仓库自带脚本化策略回放 drawer-close，统计两种阈值下的成功。
环境：metaworld 3.1.2 + mujoco 3.3.0。50 个任务各 1 回合，每回合最多 500 步。
"""
import csv, numpy as np, metaworld
from metaworld.policies.sawyer_drawer_close_v3_policy import SawyerDrawerCloseV3Policy

mt1 = metaworld.MT1('drawer-close-v3', seed=0)
policy = SawyerDrawerCloseV3Policy()
rows = []
for i, task in enumerate(mt1.train_tasks):
    env = mt1.train_classes['drawer-close-v3']()
    env.set_task(task)
    out = env.reset(); obs = out[0] if isinstance(out, tuple) else out
    rec = dict(task=i, steps=0, official_ever=0, arxiv_v2_ever=0,
               d_min=None, d_at_first_official=None)
    dmin = 9e9
    for t in range(500):
        obs, r, term, trunc, info = env.step(np.asarray(policy.get_action(obs), dtype=np.float64))
        d = float(np.linalg.norm(env._get_pos_objects() - env._target_pos))
        dmin = min(dmin, d)
        if info['success'] == 1.0 and not rec['official_ever']:
            rec['official_ever'] = 1
            rec['d_at_first_official'] = round(d, 6)
        if d < 0.055:
            rec['arxiv_v2_ever'] = 1
        rec['steps'] = t + 1
        if term or trunc:
            break
    rec['d_min'] = round(dmin, 6)
    rows.append(rec)
    env.close()

with open('rollout_drawer.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)

n = len(rows)
off = sum(r['official_ever'] for r in rows)
axv = sum(r['arxiv_v2_ever'] for r in rows)
firsts = [r['d_at_first_official'] for r in rows if r['d_at_first_official'] is not None]
print(f'回合 {n}（50 个任务各 1 回合，脚本化策略 SawyerDrawerCloseV3Policy）')
print(f'官方判据曾判成功: {off}/{n}')
print(f'arXiv v2 阈值(d<0.055)曾满足: {axv}/{n}')
print(f'官方首次判成功时的 d: min {min(firsts):.4f} / median {float(np.median(firsts)):.4f} / max {max(firsts):.4f}')
print(f'首次判成功时 d>=0.055 的回合: {sum(1 for x in firsts if x >= 0.055)}/{len(firsts)}')
print(f'各回合最小 d: min {min(r["d_min"] for r in rows):.4f} / max {max(r["d_min"] for r in rows):.4f}')
