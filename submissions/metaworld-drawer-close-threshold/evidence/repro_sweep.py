"""复现：drawer-close 成功阈值。
环境：metaworld 3.1.2 + mujoco 3.3.0（Python 3.13）
用法：python repro_sweep.py  -> 写出 sweep_drawer.csv 并打印摘要
"""
import csv, numpy as np, metaworld, mujoco

mt1 = metaworld.MT1('drawer-close-v3', seed=0)
env = mt1.train_classes['drawer-close-v3']()
env.set_task(mt1.train_tasks[0])
env.reset()
action = np.zeros(env.action_space.shape)

print('metaworld', __import__('importlib.metadata', fromlist=['x']).version('metaworld'),
      '| mujoco', mujoco.__version__)
print('类内 _TARGET_RADIUS =', env._TARGET_RADIUS)
print('self.TARGET_RADIUS   =', env.TARGET_RADIUS, '(基类 SawyerXYZEnv)')
print('官方阈值 = self.TARGET_RADIUS + 0.015 =', env.TARGET_RADIUS + 0.015)
print('arXiv v2 Table 12 阈值 = 0.055 ; CoRL 2019 Table 3 阈值 = 0.08')

rows = []
for q in np.linspace(-0.16, 0.0, 1601):
    env._set_obj_xyz(np.array(q))
    obs = env._get_obs()
    reward, info = env.evaluate_state(obs, action)
    obj_from_obs = obs[4:7]
    assert np.allclose(obj_from_obs, env._get_pos_objects()), 'obs[4:7] 与 _get_pos_objects 不一致'
    d = float(np.linalg.norm(obj_from_obs - env._target_pos))
    rows.append(dict(q=round(float(q), 6), d=round(d, 6),
                     official_success=int(info['success']),
                     arxiv_v2_success=int(d < 0.055),
                     corl2019_success=int(d < 0.08),
                     reward=round(float(reward), 4)))

with open('sweep_drawer.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)

off = [r for r in rows if r['official_success']]
axv = [r for r in rows if r['arxiv_v2_success']]
band = [r for r in rows if r['official_success'] and not r['arxiv_v2_success']]
print(f'\n抽屉滑动关节扫描 {len(rows)} 点, q ∈ [-0.16, 0]')
print(f'官方判成功 {len(off)} 点, q ∈ [{min(r["q"] for r in off):.4f}, {max(r["q"] for r in off):.4f}]')
print(f'arXiv v2 判成功 {len(axv)} 点, q ∈ [{min(r["q"] for r in axv):.4f}, {max(r["q"] for r in axv):.4f}]')
print(f'仅官方判成功 {len(band)} 点 ({len(band)/len(off)*100:.1f}% of 官方成功点), '
      f'q ∈ [{min(r["q"] for r in band):.4f}, {max(r["q"] for r in band):.4f}], '
      f'带宽 {max(r["q"] for r in band)-min(r["q"] for r in band):.4f} m')
print(f'全扫描 d 最小值 {min(r["d"] for r in rows):.4f} (q=0, 完全关闭)')
print('官方判成功时 reward 取值:', sorted({r['reward'] for r in off}))
