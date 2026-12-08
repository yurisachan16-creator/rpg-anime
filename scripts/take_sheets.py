#!/usr/bin/env python3
"""每镜的几条 H3 take 拼成一张对照表（行 = take，列 = 时间点），并打印每条的运动曲线（每 0.25 秒的帧差均值），
用来挑 take、找动作从哪一秒开始。
用法: take_sheets.py C3 C4 ...   →  board/takes/<镜号>.jpg
      take_sheets.py --name t1 C3-t1 C4-t1 ...  →  指定的几条拼进同一张 board/takes/t1.jpg"""
import pathlib, subprocess, sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
FF = "/opt/homebrew/bin/ffmpeg"
TIMES = [0, 0.6, 1.2, 1.8, 2.4, 3.0, 3.6, 4.2, 4.8, 5.12]
TW, TH = 224, 128
font = ImageFont.truetype("/System/Library/Fonts/Hiragino Sans GB.ttc", 16)


def frames(path, w, h):
    raw = subprocess.run([FF, "-nostdin", "-loglevel", "error", "-i", str(path), "-vf", f"scale={w}:{h}", "-f", "rawvideo",
                          "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)


def main():
    out_dir = ROOT / "board/takes"
    out_dir.mkdir(parents=True, exist_ok=True)
    args = sys.argv[1:]
    if args[:1] == ["--name"]:
        groups = [(args[1], [ROOT / "video/h3/out" / f"{a}.mp4" for a in args[2:]])]
    else:
        groups = [(a, sorted((ROOT / "video/h3/out").glob(f"{a}-t*.mp4"))) for a in args]
    for shot, takes in groups:
        takes = [t for t in takes if t.exists()]
        if not takes:
            print(shot, "还没有成片")
            continue
        sheet = Image.new("RGB", (len(TIMES) * (TW + 2) + 2, len(takes) * (TH + 2) + 2), (18, 18, 22))
        for r, p in enumerate(takes):
            fr = frames(p, TW, TH)
            small = frames(p, 192, 108).astype(np.float32).mean(axis=3)
            diff = np.abs(np.diff(small, axis=0)).mean(axis=(1, 2))  # 第 i 帧到 i+1 帧
            prof = [diff[i:i + 6].mean() for i in range(0, len(diff), 6)]
            print(f"{p.stem:8s} 运动(每0.25s): " + " ".join(f"{v:4.1f}" for v in prof))
            for c, t in enumerate(TIMES):
                im = Image.fromarray(fr[min(int(round(t * 24)), len(fr) - 1)])
                d = ImageDraw.Draw(im)
                d.text((4, 2), f"{p.stem} {t:.1f}s", fill=(255, 255, 255), font=font, stroke_width=2, stroke_fill=(0, 0, 0))
                sheet.paste(im, (2 + c * (TW + 2), 2 + r * (TH + 2)))
        dst = out_dir / f"{shot}.jpg"
        sheet.save(dst, quality=82)
        print("→", dst.relative_to(ROOT))


if __name__ == "__main__":
    main()
