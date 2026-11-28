# -*- coding: utf-8 -*-
"""俯视图预览渲染（仅用于校验，不参与 Unity / 网页运行）。
自动适配 generator.py 的缩放：尺寸与标注位置全部来自盒子数据。"""
import os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ns = {"__file__": os.path.join(HERE, "generator.py"), "__name__": "generator"}
with open(os.path.join(HERE, "generator.py"), encoding="utf-8") as f:
    exec(compile(f.read(), "generator.py", "exec"), ns)
boxes = ns["boxes"]
MATS = ns["MATS"]
MATRGB = {k: tuple(int(255 * c) for c in v) for (k, v) in MATS}

ground = next(b for b in boxes if b["name"] == "Ground")
HALF = ground["sx"] / 2.0
PAD = HALF * 0.01
XMIN, XMAX = -HALF - PAD, HALF + PAD
ZMIN, ZMAX = XMIN, XMAX
PX = 980.0 / (XMAX - XMIN)          # 目标像素宽度 ~980
M = 30
W = int((XMAX - XMIN) * PX) + 2 * M
H = int((ZMAX - ZMIN) * PX) + 2 * M

img = Image.new("RGB", (W, H), (14, 14, 16))
d = ImageDraw.Draw(img)


def P(x, z):
    return (M + (x - XMIN) * PX, M + (ZMAX - z) * PX)


def centroid(group):
    bx = [b for b in boxes if b["group"] == group]
    return (sum(b["cx"] for b in bx) / len(bx), sum(b["cz"] for b in bx) / len(bx))


def center(name):
    b = next(x for x in boxes if x["name"] == name)
    return (b["cx"], b["cz"])


# 网格（每 20m）
step = 20
g = int(HALF // step) * step
for gx in range(-g, g + 1, step):
    d.line([P(gx, ZMIN), P(gx, ZMAX)], fill=(38, 38, 42))
    d.line([P(XMIN, gx), P(XMAX, gx)], fill=(38, 38, 42))

d.rectangle([P(XMIN, ZMAX), P(XMAX, ZMIN)], outline=(90, 90, 96))

for b in sorted(boxes, key=lambda b: (b["y1"],)):
    if b["name"] == "Ground":
        continue
    x1, x2 = b["cx"] - b["sx"] / 2, b["cx"] + b["sx"] / 2
    z1, z2 = b["cz"] - b["sz"] / 2, b["cz"] + b["sz"] / 2
    col = MATRGB[b["mat"]]
    k = min(1.0, b["y1"] / 12.0)
    col = tuple(int(c * (0.55 + 0.45 * k)) for c in col)
    d.rectangle([P(x1, z2), P(x2, z1)], fill=col, outline=(20, 20, 20))

try:
    font = ImageFont.truetype("arial.ttf", 20)
    font_s = ImageFont.truetype("arial.ttf", 17)
except Exception:
    font = ImageFont.load_default()
    font_s = font

sp = center("Spawn_Pad")
exa = center("ExtractA_Pad")
exb = center("ExtractB_Pad")
tgt = center("HighValue_Target")
ovl = centroid("Overlook")
row = centroid("RouteOverwatch")

labels = [(sp[0], sp[1], "SPAWN", (255, 255, 255)),
          (exa[0], exa[1], "A 撤离", (120, 170, 255)),
          (exb[0], exb[1], "B 撤离", (120, 170, 255)),
          (tgt[0], tgt[1], "目标", (255, 180, 60)),
          (ovl[0], ovl[1], "俯瞰台", (240, 220, 120)),
          (row[0], row[1], "路线俯瞰", (240, 220, 120))]
for (x, z, t, c) in labels:
    px, py = P(x, z)
    d.text((px + 10, py - 26), t, fill=c, font=font_s, stroke_width=3, stroke_fill=(0, 0, 0))

d.text((10, 8), "Extraction Shooter Greybox - Top View  (diameter %.0fm, y=0 ground)" % (HALF * 2),
       fill=(200, 200, 205), font=font_s)
d.text((10, H - 26), "green=outer / yellow=mid / red=inner / blue=extract / orange=objective / white=spawn",
       fill=(170, 170, 175), font=font_s)

out = os.path.join(HERE, "preview.png")
img.save(out)
print("saved", out, img.size)
