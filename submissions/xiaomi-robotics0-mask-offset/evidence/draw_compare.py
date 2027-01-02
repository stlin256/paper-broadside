from PIL import Image, ImageDraw, ImageFont

W, H = 1600, 1180
BG = (248, 250, 252)
INK = (15, 23, 42)
MUTED = (100, 116, 139)
BOTH = (37, 99, 235)
ONLY_HF = (249, 115, 22)
NONE = (226, 232, 240)
CARD = (255, 255, 255)
LINE = (203, 213, 225)

FONT = r"C:\Windows\Fonts\msyh.ttc"
FONT_B = r"C:\Windows\Fonts\msyhbd.ttc"
f_title = ImageFont.truetype(FONT_B, 34)
f_sub = ImageFont.truetype(FONT, 22)
f_panel = ImageFont.truetype(FONT_B, 26)
f_small = ImageFont.truetype(FONT, 19)
f_cell = ImageFont.truetype(FONT_B, 15)
f_leg = ImageFont.truetype(FONT, 20)
f_mono = ImageFont.truetype(r"C:\Windows\Fonts\consola.ttf", 20)

img = Image.new("RGB", (W, H), BG)
d = ImageDraw.Draw(img)

d.text((48, 28), "同一份动作块，两种公开实现的注意力范围不同", font=f_title, fill=INK)
d.text((48, 78), "以 10 个动作 token 为例（自绘示意图，由 check_masks.py 的掩码公式绘制）", font=f_sub, fill=MUTED)


def draw_grid(x0, y0, title, subtitle, mask, highlight_only):
    d.rounded_rectangle([x0 - 24, y0 - 84, x0 + 520, y0 + 538], radius=18, fill=CARD, outline=LINE, width=2)
    d.text((x0 - 4, y0 - 70), title, font=f_panel, fill=INK)
    d.text((x0 - 4, y0 - 38), subtitle, font=f_small, fill=MUTED)
    cell, gap = 42, 6
    # column labels
    for j in range(10):
        cx = x0 + j * (cell + gap) + cell // 2
        d.text((cx - 5, y0 - 6), str(j), font=f_cell, fill=MUTED)
    for i in range(10):
        cy = y0 + 22 + i * (cell + gap) + cell // 2
        d.text((x0 - 20, cy - 9), str(i), font=f_cell, fill=MUTED)
        for j in range(10):
            x = x0 + j * (cell + gap)
            y = y0 + 22 + i * (cell + gap)
            allowed = bool(mask[i][j])
            if allowed:
                color = BOTH
            elif highlight_only[i][j]:
                color = ONLY_HF
            else:
                color = NONE
            d.rounded_rectangle([x, y, x + cell, y + cell], radius=8, fill=color)
    return x0, y0


def full_causal(n=10):
    return [[j <= i for j in range(n)] for i in range(n)]


def local_window(n=10, w=4):
    return [[j <= i and j >= i - w for j in range(n)] for i in range(n)]


m_hf = full_causal()
m_xr = local_window()
only_hf = [[m_hf[i][j] and not m_xr[i][j] for j in range(10)] for i in range(10)]

draw_grid(120, 210, "A · 发布检查点推理（HF 代码）", "完整因果：动作 i 能看到动作 0…i", m_hf, [[False] * 10 for _ in range(10)])
draw_grid(880, 210, "B · 后训练代码 XR0.py（local_window=4）", "滑窗：动作 i 只能看到动作 i−4…i（5 个）", m_xr, only_hf)

# x / y axis notes
d.text((120, 764), "行 = 发出查询的动作编号，列 = 被看到的动作编号。", font=f_leg, fill=MUTED)
d.text((880, 764), "橙色格：仅 A 允许，B 的滑窗遮住（10 步 15 格；30 步 325/465 格）。", font=f_leg, fill=MUTED)

# legend
lx, ly = 120, 806
d.rounded_rectangle([lx, ly, lx + 26, ly + 26], radius=6, fill=BOTH)
d.text((lx + 36, ly - 1), "两种实现都允许", font=f_leg, fill=INK)
lx2 = 420
d.rounded_rectangle([lx2, ly, lx2 + 26, ly + 26], radius=6, fill=ONLY_HF)
d.text((lx2 + 36, ly - 1), "只有 HF 完整因果允许", font=f_leg, fill=INK)
lx3 = 800
d.rounded_rectangle([lx3, ly, lx3 + 26, ly + 26], radius=6, fill=NONE)
d.text((lx3 + 36, ly - 1), "两种实现都不允许", font=f_leg, fill=INK)

# Bottom: RoPE position strip (sync, prefix_length=0)
d.rounded_rectangle([72, 870, 1528, 1086], radius=18, fill=CARD, outline=LINE, width=2)
d.text((96, 890), "同一份同步输入（无前缀，VLM 最大位置 = 101）的 RoPE 位置编号", font=f_panel, fill=INK)

rows = [
    ("HF 推理 / 论文 §2.2.1", [("sink", "102", NONE), ("state", "103", NONE), ("a0", "104", BOTH), ("a1", "105", BOTH), ("a2", "106", BOTH), ("…", "…", NONE), ("a29", "133", BOTH)]),
    ("XR0.py 同步代码", [("sink", "102", NONE), ("state", "103", NONE), ("a0", "114", ONLY_HF), ("a1", "115", ONLY_HF), ("a2", "116", ONLY_HF), ("…", "…", NONE), ("a29", "143", ONLY_HF)]),
]
for r, (label, cells) in enumerate(rows):
    y = 940 + r * 62
    d.text((96, y + 16), label, font=f_leg, fill=INK)
    x = 380
    for name, val, style in cells:
        if style == NONE:
            fill = (241, 245, 249)
            txt = val
        elif style == BOTH:
            fill = (219, 234, 254)
            txt = f"{name} · {val}"
        else:
            fill = (255, 237, 213)
            txt = f"{name} · {val}"
        wbox = 128 if len(txt) > 5 else 96
        d.rounded_rectangle([x, y, x + wbox, y + 46], radius=10, fill=fill)
        tb = d.textbbox((0, 0), txt, font=f_mono)
        d.text((x + (wbox - (tb[2] - tb[0])) / 2, y + 11), txt, font=f_mono, fill=INK)
        x += wbox + 12

d.text((96, 1096), "动作 token 的 RoPE 位置在 XR0 代码里整体 +10，相对 sink/state/VLM 缓存的距离随之改变。", font=f_small, fill=MUTED)

img.save("evidence/mask_compare.png")
print("saved evidence/mask_compare.png", img.size)
