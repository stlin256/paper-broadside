"""只读当前目录的 arXiv:2607.10110v2 PDF。图 3 右图，横轴为循环次数，纵轴用百分数。"""
import hashlib
import re
import zlib
from pathlib import Path

pdf = Path("paper.pdf").read_bytes()
if hashlib.sha256(pdf).hexdigest() != "c0eab977b4608126b3a147b20cd6d7ed5485c4a702dab8d425adc5ce73b4d256":
    raise SystemExit("输入与核查版 PDF 不同，请核对版本和文件来源")

# 此版本第 11 页的图 3 是单独压缩的表单对象。使用原始路径，避免 SVG 量化。
start = pdf.index(b"/PTEX.FileName (./img/exitgate_tradeoff.pdf)")
start = pdf.index(b"stream\n", start) + 7
fig = zlib.decompress(pdf[start:]).decode("latin1")
grid = re.findall(r"0\.6901960784 G /DeviceRGB cs\s+([\d.]+) ([\d.]+) m\s+([\d.]+) ([\d.]+) l", fig)
xs, ys = [], []
for row in grid:
    x, y, u, v = map(float, row)
    if x > 500:  # 只取右图，左图最右侧网格线在 500 以内
        if x == u:
            xs.append(x)
        if y == v:
            ys.append(y)
if len(xs) != 7 or len(ys) != 6:
    raise SystemExit("网格数量不符")


def scale(x, y):
    return (1 + 3 * (x - min(xs)) / (max(xs) - min(xs)),
            34 + 5 * (y - min(ys)) / (max(ys) - min(ys)))


# 图例中蓝线为固定深度，绿线为 CHASE。只取含四个顶点的描边折线。
lines = {}
pattern = r"([\d.]+ [\d.]+ [\d.]+) RG /DeviceRGB cs\s+([\d.]+ [\d.]+ m\s+(?:[\d.]+ [\d.]+ l\s+){3})S"
for rgb, path in re.findall(pattern, fig):
    points = [(float(x), float(y)) for x, y in re.findall(r"([\d.]+) ([\d.]+) [ml]", path)]
    if points[0][0] > 500:
        _, g, b = map(float, rgb.split())
        name = "固定" if b > g else "CHASE"
        lines[name] = [scale(*p) for p in points]
        print(name, "原坐标", points)
        print(name, "次数与准确率(%)", [(round(x, 9), round(y, 6)) for x, y in lines[name]])

fixed, chase = lines["固定"], lines["CHASE"]
# 表 15 和表 4 的人工转录值，仅用于对照，不参与定标。
errors = [abs(y - t) for (_, y), t in zip(fixed, [36.25, 34.57, 34.69, 38.51])]
errors.append(abs(chase[1][1] - 38.32))
if max(errors) >= 0.01 or abs(chase[1][0] - 2.04) >= 0.01:
    raise SystemExit("表值对照失败")


def at(x, line):
    (a, b), (c, d) = line[-2:]
    if not a <= x <= c:
        raise ValueError("禁止外推")
    return b + (x - a) * (d - b) / (c - a)


f, g = at(3.9, fixed), at(3.9, chase)
print(f"3.9 次插值：固定 {f:.6f}%，CHASE {g:.6f}%，相差 {f-g:.6f} 个百分点")
peaks = [max(y for x, y in line if x <= 4) for line in (fixed, chase)]
print(f"上限 4 次的图示最高点：固定 {peaks[0]:.6f}%，CHASE {peaks[1]:.6f}%")
if not (g < f and peaks[1] < peaks[0]):
    raise SystemExit("未复现图中反例")
