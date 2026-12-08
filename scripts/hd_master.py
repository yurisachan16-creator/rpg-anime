#!/usr/bin/env python3
"""1080p 发布母版：画面 AI 超分 + 原片低频 + 重加颗粒，HUD 按 1080p 重截后叠上，音频用 v2 的混音。

为什么不直接放大：Lanczos 放大 1.5 倍线条发虚；Real-ESRGAN（anime_6B）线条清楚，
但会把撮影加的颗粒和柔光抹平，皮肤也略提亮。所以按频段拼：高频（线条）取 Real-ESRGAN，
低频（色调、柔光）取原片的 Lanczos 放大，再按原片测出的颗粒强度重加一层细颗粒。
HUD 和字幕在颗粒之后叠，保持干净（HUD 用 `node hud/capture.mjs video/hud/v1-1080 0 690 --scale 1.5` 截）。

用法（工程根目录；uv run --offline --with torch --with spandrel --with numpy --with pillow python -I scripts/hd_master.py …）：
  test 88,204,560   三格对照（Lanczos / Real-ESRGAN / 成品）并打印颗粒强度 → board/release/hd-test.jpg
  pic               画面层：逐帧超分 → video/cut/v2/pic-1080p.mp4（约半小时；HUD 改了不用重跑这一步）
  final             画面层 + video/hud/v1-1080 + v2 混音 → release/零级斩杀-1080p.mp4
"""
import json
import pathlib
import subprocess
import sys
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from rough_cut import FF, FPS, ROOT, apply_overlay, decode, size_of  # noqa: E402

EDL = ROOT / "docs/edl-v2.json"
MODEL = ROOT / "assets/models/realesrgan/RealESRGAN_x4plus_anime_6B.pth"
W0, H0, W, H = 1280, 720, 1920, 1080
LOW_BLUR = 4.0  # 1080p 上的高斯半径：比它粗的（色调、柔光）取原片，比它细的（线条）取 Real-ESRGAN
GRAIN = 1.2     # 重加颗粒的强度（0–255 的标准差）。test 实测：原片平坦处颗粒 0.37–0.41，GRAIN=1.6 加完是 0.54，按比例取 1.2 ≈ 0.40
HUD_BLUR = 9.0  # 玻璃面板背后的模糊（720p 时是 6）
PIC = ROOT / "video/cut/v2/pic-1080p.mp4"
HUD = ROOT / "video/hud/v1-1080"
MIX = ROOT / "video/cut/v2/mix-v2.wav"
OUT = ROOT / "release/零级斩杀-1080p.mp4"


def frames720():
    """和 rough_cut.py 一模一样地从撮影缓存取画面（裁 16:9、缩到 1280×720），逐帧给出。"""
    edl = json.loads(EDL.read_text())
    sat = ROOT / pathlib.Path(edl["out"]).parent / "sat"
    for s in edl["shots"]:
        src = sat / f"{s['id']}.mp4"
        sw, sh = size_of(src)
        crop = f"crop={round(sh * 16 / 9) // 2 * 2}:{sh}" if sw * 9 > sh * 16 else f"crop={sw}:{round(sw * 9 / 16) // 2 * 2}"
        fr = decode(src, W0, H0, f"{crop},scale={W0}:{H0}:flags=lanczos")
        for i in range(s["frames"]):
            yield fr[min(i, len(fr) - 1)]


def stream(p, w, h):
    pr = subprocess.Popen([FF, "-nostdin", "-loglevel", "error", "-i", str(p), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    n = w * h * 3
    while True:
        b = pr.stdout.read(n)
        if len(b) < n:
            break
        yield np.frombuffer(b, np.uint8).reshape(h, w, 3)
    pr.wait()


class Upscaler:
    def __init__(self):
        import torch
        from spandrel import ModelLoader
        self.t = torch
        self.dev = torch.device("mps" if torch.backends.mps.is_available() else "cpu")
        self.net = ModelLoader().load_from_file(str(MODEL)).to(self.dev).eval().model.half()

    def __call__(self, img):  # 4 倍超分后在 CPU 上用 Lanczos 缩到 1920×1080（MPS 不支持非整数倍的面积缩放）
        x = self.t.from_numpy(img.astype(np.float32) / 255).permute(2, 0, 1)[None].to(self.dev).half()
        with self.t.no_grad():
            y = self.net(x).float().clamp(0, 1)
        big = Image.fromarray((y[0].permute(1, 2, 0).cpu().numpy() * 255 + 0.5).astype(np.uint8))
        return big.resize((W, H), Image.LANCZOS)


def blur(im, r):
    return np.asarray(im.filter(ImageFilter.GaussianBlur(r)), np.float32)


def grain_field(rng, sigma):
    """约 1 像素大小的亮度颗粒（不是逐像素的数码噪点）：白噪声过两遍 [1,2,1]/4。"""
    g = rng.standard_normal((H + 2, W + 2)).astype(np.float32)
    g = (g[:-2] + 2 * g[1:-1] + g[2:]) / 4
    g = (g[:, :-2] + 2 * g[:, 1:-1] + g[:, 2:]) / 4
    return g * (sigma / 0.375)  # 两个方向各把标准差压到 0.612 倍，合计 0.375


def hd(up, img, rng, sigma=GRAIN):
    lz = Image.fromarray(img).resize((W, H), Image.LANCZOS)
    es = up(img)
    out = np.asarray(es, np.float32) + blur(lz, LOW_BLUR) - blur(es, LOW_BLUR)
    if sigma > 0:
        out += grain_field(rng, sigma)[..., None]
    return np.clip(out + 0.5, 0, 255).astype(np.uint8), lz, es


def grain_std(img):
    """平坦处的颗粒强度：灰度减去 1 像素模糊后的残差，取最平坦的五分之一小块的中位标准差。"""
    g = Image.fromarray(img).convert("L")
    a = np.asarray(g, np.float32)
    r = a - np.asarray(g.filter(ImageFilter.GaussianBlur(1.0)), np.float32)
    sm = np.asarray(g.filter(ImageFilter.GaussianBlur(3.0)), np.float32)
    b = 16
    h, w = (a.shape[0] // b) * b, (a.shape[1] // b) * b
    blk = lambda x: x[:h, :w].reshape(h // b, b, w // b, b).swapaxes(1, 2).reshape(-1, b * b)
    rb, sb = blk(r), blk(sm)
    flat = np.argsort(sb.std(1))[: len(sb) // 5]
    return float(np.median(rb[flat].std(1)))


def test(frames):
    want = set(frames)
    src = {g: f for g, f in enumerate(frames720()) if g in want}
    up, rng = Upscaler(), np.random.default_rng(7)
    font = ImageFont.truetype("/System/Library/Fonts/Hiragino Sans GB.ttc", 22)
    rows = []
    for g in frames:
        img = src[g]
        t0 = time.time()
        none, lz, es = hd(up, img, rng, 0)
        dt = time.time() - t0
        g0, gb = grain_std(img), grain_std(none)
        k = grain_std(np.clip(128 + grain_field(np.random.default_rng(1), 1.0), 0, 255).astype(np.uint8)[..., None].repeat(3, 2))
        need = np.sqrt(max(g0 ** 2 - gb ** 2, 0)) / k
        fin, _, _ = hd(up, img, rng, GRAIN)
        print(f"  f{g}: 原片 720p 颗粒 {g0:.2f}，超分拼合后（不加颗粒）{gb:.2f}，要补的强度 {need:.2f}；按 GRAIN={GRAIN} 加完 {grain_std(fin):.2f}；{dt:.1f} 秒/帧")
        cx, cy = W // 2 - 240, H // 2 - 180
        for gg, (x0, y0) in {88: (700, 180), 204: (620, 260), 560: (720, 300)}.items():
            if gg == g:
                cx, cy = x0, y0
        c = (cx, cy, cx + 480, cy + 360)
        row = Image.new("RGB", (480 * 3 + 16, 390), (16, 16, 18))
        d = ImageDraw.Draw(row)
        for j, (im, lab) in enumerate(((lz, "Lanczos"), (es, "Real-ESRGAN"), (Image.fromarray(fin), "成品（细节 + 原片低频 + 颗粒）"))):
            row.paste(im.crop(c), (j * 488, 30))
            d.text((j * 488 + 6, 3), f"f{g} {lab}", font=font, fill=(255, 225, 120))
        rows.append(row)
    sheet = Image.new("RGB", (rows[0].width, sum(r.height + 6 for r in rows)), (8, 8, 10))
    y = 0
    for r in rows:
        sheet.paste(r, (0, y))
        y += r.height + 6
    out = ROOT / "board/release/hd-test.jpg"
    sheet.save(out, quality=92)
    print("→", out.relative_to(ROOT))


def pic():
    up, rng = Upscaler(), np.random.default_rng(20261208)
    PIC.parent.mkdir(parents=True, exist_ok=True)
    p = subprocess.Popen([FF, "-nostdin", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-crf", "8", "-preset", "medium", "-pix_fmt", "yuv444p", str(PIC)], stdin=subprocess.PIPE)
    t0 = time.time()
    for g, img in enumerate(frames720()):
        fin, _, _ = hd(up, img, rng)
        p.stdin.write(np.ascontiguousarray(fin).tobytes())
        if g % 48 == 0:
            el = time.time() - t0
            print(f"  第 {g} 帧，{el / 60:.1f} 分钟", flush=True)
    p.stdin.close()
    p.wait()
    print(f"→ {PIC.relative_to(ROOT)}（{(time.time() - t0) / 60:.1f} 分钟）")


def final():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    p = subprocess.Popen([FF, "-nostdin", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-i", str(MIX), "-c:v", "libx264", "-crf", "16", "-preset", "slow", "-profile:v", "high", "-pix_fmt", "yuv420p",
                          "-c:a", "aac", "-b:a", "320k", "-shortest", "-movflags", "+faststart", str(OUT)], stdin=subprocess.PIPE)
    n = hit = 0
    for g, img in enumerate(stream(PIC, W, H)):
        img, h = apply_overlay(np.array(img), g, HUD, HUD_BLUR)
        hit += h
        n += 1
        p.stdin.write(np.ascontiguousarray(img).tobytes())
    p.stdin.close()
    p.wait()
    print(f"→ {OUT.relative_to(ROOT)}：{n} 帧，HUD {hit} 帧")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "test":
        test([int(x) for x in (sys.argv[2] if len(sys.argv) > 2 else "88,204,560").split(",")])
    elif mode == "pic":
        pic()
    elif mode == "final":
        final()
    else:
        print(__doc__)
