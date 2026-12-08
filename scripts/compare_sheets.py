#!/usr/bin/env python3
"""Flow vs H3 对比表：每镜一张，6 行（H3 t1–t3、Flow t1–t3）× 6 列（0、1、2、3、4、4.9 秒）。
输出 board/compare/<镜号>-sheet.jpg。

用法: uv run --offline --with pillow python scripts/compare_sheets.py [镜号...]（默认 C2 C5）
"""
import io, pathlib, subprocess, sys

from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
FFMPEG = "/opt/homebrew/bin/ffmpeg"
TIMES = [0, 1, 2, 3, 4, 4.9]
W, H, LABEL, HEAD, GAP = 320, 180, 120, 44, 4
TITLE = {"C2": "C2  单膝撑剑喘气，猛然抬眼", "C5": "C5  劈中光核旁的外壳，被震退"}
FONT = "/System/Library/Fonts/Hiragino Sans GB.ttc"


def frame(path, t):
    out = subprocess.run([FFMPEG, "-nostdin", "-loglevel", "error", "-ss", str(t), "-i", str(path), "-frames:v", "1",
                          "-vf", f"scale={W}:{H}", "-f", "image2pipe", "-vcodec", "png", "-"],
                         capture_output=True, check=True).stdout
    return Image.open(io.BytesIO(out)).convert("RGB")


def sheet(shot):
    rows = [("H3", t, ROOT / f"video/h3/out/{shot}-t{t}.mp4") for t in (1, 2, 3)] + \
           [("Flow", t, ROOT / f"video/flow/{shot}-t{t}.mp4") for t in (1, 2, 3)]
    big, small = ImageFont.truetype(FONT, 22), ImageFont.truetype(FONT, 18)
    img = Image.new("RGB", (LABEL + len(TIMES) * (W + GAP), HEAD + len(rows) * (H + GAP)), (24, 26, 30))
    d = ImageDraw.Draw(img)
    d.text((10, 10), TITLE.get(shot, shot), font=big, fill=(236, 238, 242))
    for j, t in enumerate(TIMES):
        d.text((LABEL + j * (W + GAP) + W - 60, 14), f"{t:g} 秒", font=small, fill=(160, 166, 176))
    for i, (model, take, path) in enumerate(rows):
        y = HEAD + i * (H + GAP)
        color = (143, 176, 207) if model == "H3" else (224, 86, 107)
        d.text((12, y + H // 2 - 24), model, font=big, fill=color)
        d.text((12, y + H // 2 + 4), f"t{take}", font=small, fill=(200, 204, 210))
        for j, t in enumerate(TIMES):
            img.paste(frame(path, t), (LABEL + j * (W + GAP), y))
    out = ROOT / f"board/compare/{shot}-sheet.jpg"
    img.save(out, quality=86)
    print(out.relative_to(ROOT), img.size)


if __name__ == "__main__":
    for s in sys.argv[1:] or ["C2", "C5"]:
        sheet(s)
