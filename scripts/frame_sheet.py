#!/usr/bin/env python3
"""抽指定帧拼联系表（带帧号标签）。用法: frame_sheet.py 视频 输出.jpg 帧号,帧号,... [列数]"""
import subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

src, dst, idx = sys.argv[1], sys.argv[2], [int(x) for x in sys.argv[3].split(",")]
cols = int(sys.argv[4]) if len(sys.argv) > 4 else 5
w, h = 448, 256
raw = subprocess.run(["/opt/homebrew/bin/ffmpeg", "-nostdin", "-loglevel", "error", "-i", src, "-vf", f"scale={w}:{h}",
                      "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
fr = np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)
font = ImageFont.truetype("/System/Library/Fonts/Hiragino Sans GB.ttc", 20)
rows = (len(idx) + cols - 1) // cols
sheet = Image.new("RGB", (cols * (w + 4) + 4, rows * (h + 4) + 4), (20, 20, 24))
for n, i in enumerate(idx):
    im = Image.fromarray(fr[min(i, len(fr) - 1)])
    d = ImageDraw.Draw(im)
    d.text((6, 4), f"{i}  {i / 24:.2f}s", fill=(255, 255, 255), font=font, stroke_width=2, stroke_fill=(0, 0, 0))
    sheet.paste(im, (4 + (n % cols) * (w + 4), 4 + (n // cols) * (h + 4)))
sheet.save(dst, quality=85)
print(dst, len(fr), "帧")
