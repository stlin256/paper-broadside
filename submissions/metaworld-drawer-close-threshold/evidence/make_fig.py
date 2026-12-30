import csv, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
for f in ['Microsoft YaHei','SimHei','DejaVu Sans']:
    if any(f == x.name for x in font_manager.fontManager.ttflist):
        plt.rcParams['font.sans-serif'] = [f]; break
plt.rcParams['axes.unicode_minus'] = False
rows = list(csv.DictReader(open('sweep_drawer.csv', encoding='utf-8')))
q = [float(r['q']) for r in rows]; d = [float(r['d']) for r in rows]
fig, ax = plt.subplots(figsize=(7.2, 4.0), dpi=160)
ax.plot(q, d, lw=2, color='#3b6ea5', label='实测距离 d（把手到目标）')
ax.axhline(0.065, color='#c0392b', ls='--', lw=1.6, label='公开代码阈值 0.065（基类 0.05 + 0.015）')
ax.axhline(0.055, color='#27ae60', ls='--', lw=1.6, label='arXiv v2 Table 12 阈值 0.055')
ax.axhline(0.08, color='#8e44ad', ls=':', lw=1.4, label='CoRL 2019 Table 3 阈值 0.08')
ax.axvspan(-0.0315, -0.0130, color='#f39c12', alpha=0.22,
           label='仅官方判成功区间（宽 1.85 cm）')
ax.set_xlabel('抽屉滑动关节位置 q（米，0 = 完全关闭）')
ax.set_ylabel('把手到目标的距离 d（米）')
ax.set_title('drawer-close：官方判据比论文 arXiv v2 阈值宽松 1.85 cm 行程')
ax.set_xlim(-0.16, 0.0); ax.set_ylim(0.04, 0.20)
ax.legend(fontsize=7.5, loc='upper left'); ax.grid(alpha=0.25)
fig.tight_layout(); fig.savefig('fig_sweep.png')
print('wrote fig_sweep.png')
