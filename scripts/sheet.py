#!/usr/bin/env python3
"""把若干图拼成带标签的对比板：sheet.py 输出.jpg 列数 缩放宽度 图...（标签=文件名）"""
import sys
from PIL import Image, ImageDraw, ImageFont
out, cols, w = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
ims = [Image.open(p).convert("RGB") for p in sys.argv[4:]]
h = round(ims[0].height * w / ims[0].width)
rows = (len(ims) + cols - 1) // cols
S = Image.new("RGB", (cols * w, rows * (h + 26)), "white")
d = ImageDraw.Draw(S)
try: f = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 18)
except Exception: f = None
for i, (im, p) in enumerate(zip(ims, sys.argv[4:])):
    x, y = (i % cols) * w, (i // cols) * (h + 26)
    S.paste(im.resize((w, h)), (x, y + 26))
    d.text((x + 6, y + 3), p.split("/")[-1].replace(".png", ""), fill="black", font=f)
S.save(out, quality=88)
print(out, S.size)
