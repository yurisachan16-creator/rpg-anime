#!/usr/bin/env python3
"""HUD 预览：把 hud/capture.mjs 截出的 HUD 叠到成片的指定帧上（和 rough_cut.py 同一个叠加函数），拼成核对图。

用法：hud_preview.py 视频 HUD目录 帧,帧,… 输出.jpg [列数] [缩放]
  缩放默认 0.5（每格 640×360）；看细节用 1。
"""
import pathlib
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from rough_cut import FF, ROOT, apply_overlay  # noqa: E402


def main():
    src, ovdir, frames, out = sys.argv[1], ROOT / sys.argv[2], [int(x) for x in sys.argv[3].split(",")], sys.argv[4]
    cols = int(sys.argv[5]) if len(sys.argv) > 5 else 4
    k = float(sys.argv[6]) if len(sys.argv) > 6 else 0.5
    sel = "+".join(f"eq(n\\,{f})" for f in frames)
    raw = subprocess.run([FF, "-nostdin", "-loglevel", "error", "-i", src, "-vf", f"select='{sel}'", "-fps_mode", "passthrough",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    arr = np.frombuffer(raw, np.uint8).reshape(-1, 720, 1280, 3)
    tw, th = int(1280 * k), int(720 * k)
    font = ImageFont.truetype("/System/Library/Fonts/Hiragino Sans GB.ttc", max(12, int(30 * k)))
    rows = (len(arr) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (tw + 4), rows * (th + 4)), (18, 18, 18))
    for i, (f, a) in enumerate(zip(sorted(frames), arr)):
        img, _ = apply_overlay(np.ascontiguousarray(a), f, ovdir)
        im = Image.fromarray(img).resize((tw, th), Image.LANCZOS)
        d = ImageDraw.Draw(im, "RGBA")
        d.rectangle([tw - int(110 * k) - 6, th - int(40 * k) - 4, tw, th], fill=(0, 0, 0, 170))
        d.text((tw - int(110 * k), th - int(40 * k)), f"f{f}", font=font, fill=(255, 225, 120))
        sheet.paste(im, ((i % cols) * (tw + 4), (i // cols) * (th + 4)))
    sheet.save(out, quality=88)
    print(out)


if __name__ == "__main__":
    main()
