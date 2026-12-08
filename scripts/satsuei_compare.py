#!/usr/bin/env python3
"""制作左右对比 JPG。默认现场处理，也可对照已导出的同名图片。"""

import argparse
from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFont, ImageOps


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("images", nargs="+", type=Path, help="处理前的图片")
    parser.add_argument("-o", "--output", required=True, type=Path, help="输出 JPG")
    parser.add_argument("--after-dir", type=Path, help="读取此目录中同名的处理后图片")
    parser.add_argument("--width", type=int, default=600, help="单栏宽度，默认 600 像素")
    parser.add_argument(
        "--preset", choices=["hall", "off"], default="hall", help="现场处理预设，默认 hall"
    )
    args = parser.parse_args()
    if args.width < 1 or args.output.suffix.lower() not in (".jpg", ".jpeg"):
        parser.error("单栏宽度必须为正，输出应为 JPG")
    if not args.after_dir:
        from satsuei import Satsuei, settings

        effects = settings({"preset": args.preset}).effects
    gap, margin, header = 8, 12, 28
    w = args.width
    rows = []
    for path in args.images:
        with Image.open(path) as im:
            before = ImageOps.exif_transpose(im).convert("RGB")
        if args.after_dir:
            with Image.open(args.after_dir / path.name) as im:
                after = ImageOps.exif_transpose(im).convert("RGB")
        else:
            after = Satsuei(before.size, effects).frame(before)
        if before.size != after.size:
            parser.error(f"尺寸不一致：{path.name}")
        thumb = (w, max(1, round(w * before.height / before.width)))
        rows.append(
            (
                path.stem,
                before.resize(thumb, Image.Resampling.LANCZOS),
                after.resize(thumb, Image.Resampling.LANCZOS),
            )
        )
    total_h = margin + sum(im.height + header + margin for _, im, _ in rows)
    sheet = Image.new("RGB", (2 * w + gap + 2 * margin, total_h), "#25282b")
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("/System/Library/Fonts/STHeiti Medium.ttc", 18)
        left, right = "处理前", "处理后"
    except OSError:
        font = ImageFont.load_default(size=17)
        left, right = "Before", "After"
    y = margin
    for name, before, after in rows:
        for x, label, im in ((margin, left, before), (margin + w + gap, right, after)):
            draw.text((x, y), f"{label}   {name}", fill="#f5f4f1", font=font)
            sheet.paste(im, (x, y + header))
        y += header + before.height + margin
    args.output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(args.output, quality=94, subsampling=0)
    print(f"{args.output}  {len(rows)} 对  {sheet.width}×{sheet.height}")


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    main()
