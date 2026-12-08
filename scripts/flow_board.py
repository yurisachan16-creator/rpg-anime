#!/usr/bin/env python3
"""不同比例的图按同一行高排成流式总板：flow_board.py 输出.jpg 行高 最大宽 图...（标签=文件名）"""
import sys
from PIL import Image, ImageDraw, ImageFont
out, H, MAXW = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
ims = [(p, Image.open(p).convert("RGB")) for p in sys.argv[4:]]
rows, cur, w = [], [], 0
for p, im in ims:
    iw = round(im.width * H / im.height)
    if cur and w + iw > MAXW:
        rows.append(cur); cur, w = [], 0
    cur.append((p, im.resize((iw, H)))); w += iw
rows.append(cur)
W = max(sum(i.width for _, i in r) for r in rows)
S = Image.new("RGB", (W, len(rows) * (H + 26)), "white")
d = ImageDraw.Draw(S)
try: f = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 18)
except Exception: f = None
for ri, r in enumerate(rows):
    x = 0
    for p, im in r:
        S.paste(im, (x, ri * (H + 26) + 26)); d.text((x + 6, ri * (H + 26) + 3), p.split("/")[-1].replace(".png", ""), fill="black", font=f); x += im.width
S.save(out, quality=88); print(out, S.size)
