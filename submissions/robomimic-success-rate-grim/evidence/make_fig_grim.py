import csv, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
for f in ['Microsoft YaHei', 'SimHei', 'DejaVu Sans']:
    if any(f == x.name for x in font_manager.fontManager.ttflist):
        plt.rcParams['font.sans-serif'] = [f]
        break
plt.rcParams['axes.unicode_minus'] = False

rows = list(csv.DictReader(open('reported_values.csv', encoding='utf-8')))
flags = list(csv.DictReader(open('flagged_cells.csv', encoding='utf-8')))


def dev(v):
    K = round(v * 1.5)
    return abs(v - K / 1.5)


xs = [float(r['mean']) for r in rows]
ys = [dev(float(r['mean'])) for r in rows]
fx = [float(r['mean']) for r in flags]
fy = [float(r['dev']) for r in flags]
ft = [r['trunc_compatible'] == 'True' for r in flags]

fig, ax = plt.subplots(figsize=(7.4, 4.0), dpi=160)
ax.scatter(xs, ys, s=14, color='#3b6ea5', alpha=0.55, label='论文报告的 352 个成功率均值')
ax.scatter([x for x, t in zip(fx, ft) if t], [y for y, t in zip(fy, ft) if t],
           s=52, marker='o', color='#e67e22', zorder=5, label='与四舍五入不相容、但与截断相容的 5 个')
ax.scatter([x for x, t in zip(fx, ft) if not t], [y for y, t in zip(fy, ft) if not t],
           s=56, marker='D', color='#c0392b', zorder=6, label='截断与四舍五入都不相容的 3 个')
ax.axhline(0.05, color='#27ae60', ls='--', lw=1.5, label='四舍五入到一位小数的最大允许偏差 0.05')
for x, y, r in zip(fx, fy, flags):
    if y > 0.05:
        ax.annotate(f"{r['mean']}\n表{r['table']}", (x, y), textcoords='offset points',
                    xytext=(0, 8), ha='center', fontsize=7, color='#c0392b')

ax.set_xlabel('论文报告的成功率均值（%）')
ax.set_ylabel('与最近可达均值的偏差（百分点）')
ax.set_title('robomimic：8 个均值与四舍五入不相容，其中 5 个与截断相容')
ax.set_ylim(-0.02, 0.45)
ax.legend(fontsize=8, loc='upper right')
ax.grid(alpha=0.25)
fig.tight_layout()
fig.savefig('fig_grim.png')
print('wrote fig_grim.png')
