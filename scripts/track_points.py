#!/usr/bin/env python3
"""在成片里逐帧跟踪几个点（归一化互相关，模板每帧更新），给 HUD 名牌定位。

用法：track_points.py 视频 起始帧 结束帧 x1,y1 [x2,y2 …] --out 结果.json [--sheet 核对图.jpg]
起始帧上给出初始坐标（1280×720 成片坐标）。可以倒着跟：结束帧小于起始帧。
"""
import argparse, json, subprocess

import numpy as np

FF = "/opt/homebrew/bin/ffmpeg"
W, H = 1280, 720


def decode(src, a, b):
    lo, hi = min(a, b), max(a, b)
    raw = subprocess.run([FF, "-nostdin", "-loglevel", "error", "-i", src, "-vf", f"select='between(n\\,{lo}\\,{hi})'", "-fps_mode", "passthrough",
                          "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
    fr = np.frombuffer(raw, np.uint8).reshape(-1, H, W).astype(np.float32)
    assert len(fr) == hi - lo + 1, (len(fr), lo, hi)
    return {lo + i: fr[i] for i in range(len(fr))}


def patch(img, p, hx, hy):
    x, y = int(round(p[0])), int(round(p[1]))
    return img[y - hy:y + hy, x - hx:x + hx]


def match(img, tpl, p, s):
    hy, hx = tpl.shape[0] // 2, tpl.shape[1] // 2
    x, y = int(round(p[0])), int(round(p[1]))
    reg = img[y - hy - s:y + hy + s, x - hx - s:x + hx + s]
    win = np.lib.stride_tricks.sliding_window_view(reg, tpl.shape)  # (2s+1, 2s+1, th, tw)
    t = tpl - tpl.mean()
    wm = win - win.mean(axis=(2, 3), keepdims=True)
    num = (wm * t).sum(axis=(2, 3))
    den = np.sqrt((wm ** 2).sum(axis=(2, 3)) * (t ** 2).sum()) + 1e-6
    c = num / den
    j, i = np.unravel_index(np.argmax(c), c.shape)
    def sub(a, b, cc):  # 抛物线细化
        d = a - 2 * cc + b
        return 0.0 if abs(d) < 1e-9 else 0.5 * (a - b) / d
    dx = sub(c[j, i - 1], c[j, i + 1], c[j, i]) if 0 < i < c.shape[1] - 1 else 0
    dy = sub(c[j - 1, i], c[j + 1, i], c[j, i]) if 0 < j < c.shape[0] - 1 else 0
    return (x + (i - s) + dx, y + (j - s) + dy), float(c[j, i])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video"); ap.add_argument("a", type=int); ap.add_argument("b", type=int); ap.add_argument("pts", nargs="+")
    ap.add_argument("--out", required=True); ap.add_argument("--sheet")
    ap.add_argument("--half", default="36,26", help="模板半宽,半高"); ap.add_argument("--search", type=int, default=24)
    a = ap.parse_args()
    hx, hy = map(int, a.half.split(","))
    pts = [tuple(map(float, p.split(","))) for p in a.pts]
    F = decode(a.video, a.a, a.b)
    step = 1 if a.b >= a.a else -1
    order = list(range(a.a, a.b + step, step))
    res = {a.a: pts}
    tpls = [patch(F[a.a], p, hx, hy) for p in pts]
    worst = 1.0
    for f in order[1:]:
        cur = []
        for k, p in enumerate(res[f - step]):
            q, c = match(F[f], tpls[k], p, a.search)
            worst = min(worst, c)
            cur.append(q)
            tpls[k] = 0.5 * tpls[k] + 0.5 * patch(F[f], q, hx, hy)  # 新旧模板各半，少漂移
        res[f] = cur
    out = {str(f): [[round(x, 1), round(y, 1)] for x, y in res[f]] for f in sorted(res)}
    json.dump(out, open(a.out, "w"))
    print(f"{a.out}: {len(out)} 帧，最低相关 {worst:.3f}")
    for f in order[::max(1, len(order) // 8)] + [order[-1]]:
        print(f"  f{f}: " + "  ".join(f"({x:6.1f},{y:6.1f})" for x, y in res[f]))
    if a.sheet:
        from PIL import Image, ImageDraw
        pick = order[::max(1, len(order) // 7)][:7] + [order[-1]]
        tiles = []
        for f in pick:
            im = Image.fromarray(F[f].astype(np.uint8)).convert("RGB")
            d = ImageDraw.Draw(im)
            for x, y in res[f]:
                d.line([(x - 14, y), (x + 14, y)], fill=(255, 40, 60), width=3); d.line([(x, y - 14), (x, y + 14)], fill=(255, 40, 60), width=3)
            d.text((10, 690), f"f{f}", fill=(255, 230, 120))
            tiles.append(im.resize((640, 360)))
        sheet = Image.new("RGB", (4 * 644, 2 * 364), (20, 20, 20))
        for k, t in enumerate(tiles):
            sheet.paste(t, ((k % 4) * 644, (k // 4) * 364))
        sheet.save(a.sheet, quality=85)


if __name__ == "__main__":
    main()
