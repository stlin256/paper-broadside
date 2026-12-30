import csv, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
for f in ['Microsoft YaHei', 'SimHei', 'DejaVu Sans']:
    if any(f == x.name for x in font_manager.fontManager.ttflist):
        plt.rcParams['font.sans-serif'] = [f]
        break
plt.rcParams['axes.unicode_minus'] = False

rows = list(csv.DictReader(open('pi0_sign_check.csv', encoding='utf-8')))
fig, ax = plt.subplots(figsize=(7.2, 4.0), dpi=160)

styles = {
    "论文 v1–v3 文字": dict(color="#c0392b", marker='o', ms=4, ls='-'),
    "论文 v4 文字": dict(color="#27ae60", marker='s', ms=5, ls='--'),
    "openpi 约定": dict(color="#3b6ea5", marker='^', ms=4, ls='-'),
    "openpi 约定·更新取反": dict(color="#8e44ad", marker='x', ms=5, ls=':'),
}
for impl, st in styles.items():
    pts = [(int(r['step']), float(r['value'])) for r in rows if r['impl'] == impl]
    ax.plot([p[0] for p in pts], [p[1] for p in pts], label=impl, **st)

ax.axhline(1.0, color='#7f8c8d', ls='--', lw=1.4, label='目标动作 A = 1.0')
ax.set_xlabel('积分步数（全部轨迹自噪声出发连续更新）')
ax.set_ylabel('动作值')
ax.set_title('π0 流匹配采样：v1–v3 文字与取反更新都会远离目标动作')
ax.legend(fontsize=8, loc='upper left')
ax.grid(alpha=0.25)
fig.tight_layout()
fig.savefig('fig_pi0.png')
print('wrote fig_pi0.png')
