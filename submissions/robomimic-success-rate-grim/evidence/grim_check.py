"""robomimic 成功率数值的整数计数检查（GRIM）——条件检查。

口径来源：论文第 3.3 节与附录 B.2 统一写明「每 E 个 epoch 评估一次、每次运行 50 次 rollout 并报告成功率、
对每个 agent 报告训练过程中的最大成功率、再对 3 个 seed 取平均」。表 1、2、23、24 的题注另写明
「averaged over 3 seeds」；表 26、27、28、29 的题注未写三种子，表 29 还比较 Valid / Last / Max 三种选择准则。
因此本脚本把「50 次 rollout × 3 个 seed」当作依据 §3.3 与 B.2 的条件假设来检查，而不是每张表各自声明的口径。

=> 单 seed 成功率 = k/50，只能是 2% 的倍数；3 seed 均值 = K/150，只能是 0.6667% 的倍数。
判定方式：把可达均值分别按四舍五入与截断到一位小数，与报告值直接比较（不用「除以 0.6667 判整数」，
那样连 82.7 这类四舍五入值也会被误判）。

用法：python grim_check.py   （读取同目录 reported_values.csv，写出 flagged_cells.csv）
"""
import csv, itertools, math

N, SEEDS = 50, 3


def r1(x):
    return round(x + 1e-9, 1)


def t1(x):
    return math.floor(x * 10 + 1e-9) / 10


# 枚举 3 个 seed 各自成功次数的全部组合，记录可达的 (均值, 样本标准差, 总体标准差, 标准误)
ach = {}
for ks in itertools.product(range(N + 1), repeat=SEEDS):
    xs = [100.0 * k / N for k in ks]
    m = sum(xs) / SEEDS
    v1 = sum((x - m) ** 2 for x in xs) / (SEEDS - 1)
    v0 = sum((x - m) ** 2 for x in xs) / SEEDS
    ach.setdefault((r1(m), t1(m)), set()).add(
        (r1(math.sqrt(v1)), r1(math.sqrt(v0)), r1(math.sqrt(v1) / math.sqrt(SEEDS)))
    )
means_round = {k[0] for k in ach}
means_trunc = {k[1] for k in ach}
min_err = [min(e[i] for k in ach for e in ach[k] if e[i] > 0) for i in range(3)]
CONV = ["样本标准差", "总体标准差", "标准误"]

rows = list(csv.DictReader(open("reported_values.csv", encoding="utf-8")))

# 每行（表, 行名）内各方法的均值，用于判断是否为行内最高值与替换后的排名
by_row = {}
for r in rows:
    by_row.setdefault((r["table"], r["row"]), []).append((r["col"], float(r["mean"])))


def rank_of(items, col, value):
    """按均值降序的名次（1 = 最高）；并列取最高名次。"""
    vals = [v for c, v in items if c != col] + [value]
    return 1 + sum(1 for v in vals if v > value)


flags = []
for r in rows:
    v, s = float(r["mean"]), float(r["std"])
    ok_round, ok_trunc = v in means_round, v in means_trunc
    err_ok_trunc = {c: any(e[i] == s for k in ach if k[1] == v for e in ach[k]) for i, c in enumerate(CONV)}
    K = round(v * 1.5)
    nearest = K / 1.5
    if not ok_round:
        items = by_row[(r["table"], r["row"])]
        row_max = max(x[1] for x in items)
        flags.append(dict(
            table=r["table"], page=r["page"], row=r["row"], col=r["col"],
            mean=v, std=s,
            nearest_attainable=round(nearest, 4),
            dev=round(abs(v - nearest), 4),
            trunc_compatible=ok_trunc,
            err_ok_under_trunc=",".join(c for c in CONV if err_ok_trunc[c]) or "无",
            err_below_min=(s < min_err[0] and s < min_err[1] and s < min_err[2]),
            row_max=row_max,
            is_row_max=(v == row_max),
            rank_before=rank_of(items, r["col"], v),
            rank_after_replace=rank_of(items, r["col"], nearest),
        ))

with open("flagged_cells.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(flags[0].keys()))
    w.writeheader()
    w.writerows(flags)

print(f"检查 {len(rows)} 个数值（8 张已逐页核对的表）")
print(f"与四舍五入口径不相容: {len(flags)}")
print(f"其中与截断到一位小数相容: {sum(1 for x in flags if x['trunc_compatible'])}")
print(f"截断与四舍五入都不相容: {sum(1 for x in flags if not x['trunc_compatible'])}")
print(f"误差棒低于最小非零值（样本 {min_err[0]} / 总体 {min_err[1]} / 标准误 {min_err[2]}）: "
      f"{sum(1 for x in flags if x['err_below_min'])}")
print("\n明细:")
for x in flags:
    print(f"  表{x['table']:>2} 第{x['page']}页 {x['row']} / {x['col']}: {x['mean']}±{x['std']}"
          f"  最近可达 {x['nearest_attainable']}  偏差 {x['dev']}"
          f"  与截断相容={x['trunc_compatible']}  截断下误差棒可达={x['err_ok_under_trunc']}"
          f"  行内最高={x['row_max']}（是否最高={x['is_row_max']}）"
          f"  名次 {x['rank_before']}→{x['rank_after_replace']}")
