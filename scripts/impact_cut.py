#!/usr/bin/env python3
"""打击镜头合成（24 fps，2.4 秒 = 58 帧，1344×768）。三套配方，用 --shot 选：

C5 白光剑劈胸口被弹开（金属撞击）：
  0–5   K1 起跳举剑（预备），慢推 + 轻颤
  6     闪白一帧
  7–8   反色冲击帧两帧（黑白负片 + 集中线）
  9–20  K2 撞击顿帧：放大到撞击点、重抖衰减、集中线和撞击闪光逐渐消退
  21–28 K3 剑被弹开，中等抖动
  29–57 弹飞视频（H3 C5k，首帧就是 K3）
  （--c5-flash N 把闪白挪到第 N 帧，后面各段整体平移，弹飞视频相应少用几帧）

C1 开场巨爪砸地（鼓点进）：
  0–11  K1 巨像举爪蓄力：慢推上摇，颤动越来越强
  12    闪白一帧
  13–14 反色冲击帧两帧
  15–28 K2 砸地顿帧（原 C1 关键画面）：放大到落点、重抖、集中线、尘色闪光；后 9 帧拉回全景，对上视频首帧
  29–57 视频（H3 C1v，首帧就是 K2）：碎石尘浪，机位一直微震

C9 上撩一斩（音乐抽空，只剩剑鸣）：
  0–11  K1 爪下压低蓄力：仰拍慢推，越压越暗
  12–13 闪白两帧（不反色）
  14–27 K2 出剑顿帧（原 C9 关键画面）：继续推近、剑上闪光、轻集中线
  28–35 K3 上撩收势，巨爪碎开，小幅震
  36–57 视频（H3 C9v，首帧就是 K3）

声音全是程序合成的临时音效；视频段混入视频原声（同样倍速）。不给视频时用最后一张原画占位。

用法:
  uv run --offline --with numpy --with pillow python -I scripts/impact_cut.py --shot C5 --video video/h3/out/C5k-t2.mp4 --video-start 0.9 --video-speed 1.1 --out video/c5v2/C5v2-k2.mp4
  uv run --offline --with numpy --with pillow python -I scripts/impact_cut.py --shot C1 --out video/impact/C1-still.mp4
（旧参数名 --knock / --knock-start / --knock-speed 照样能用；--shot 默认 C5）
"""
import argparse, math, pathlib, subprocess, tempfile, wave

import numpy as np
from PIL import Image, ImageDraw

ROOT = pathlib.Path(__file__).resolve().parent.parent
FF = "/opt/homebrew/bin/ffmpeg"
W, H, FPS, TOTAL = 1344, 768, 24, 58
SR = 48000
NAI = ROOT / "assets/nai"

# ---- C5 ----
K1 = NAI / "c5v2-K1-s1208513.png"
K2 = NAI / "kf31-C5b-s1207453.png"
K3 = NAI / "c5v2-K3-s1208531.png"
HIT = (485.0, 430.0)  # K2 里剑砍上外壳的点（火花中心）
F_FLASH, F_NEG, F_K2, F_K3, F_KNOCK = 6, 7, 9, 21, 29

# ---- C1 ----
C1_K1 = NAI / "imp-C1K1-s1208111.png"  # 巨像举爪
C1_K2 = NAI / "kf31-C1-s1207411.png"  # 砸地（= C1v 视频首帧）
C1_HIT = (470.0, 630.0)  # 巨像砸进地面、尘浪扇形炸开的中心
C1_FLASH, C1_NEG, C1_HOLD, C1_VIDEO = 12, 13, 15, 29

# ---- C9 ----
C9_K1 = NAI / "imp-C9K1-s1208911.png"  # 爪下压低蓄力
C9_K2 = NAI / "kf31-C9-s1207492.png"  # 出剑
C9_K3 = NAI / "imp-C9K3-s1208932.png"  # 上撩收势（= C9v 视频首帧）
C9_K1_FACE = (776.0, 360.0)
C9_FACE = (650.0, 390.0)  # K2 里她的脸
C9_BLADE = (480.0, 430.0)  # K2 里握剑的手，弧光从这里出去
C9_BREAK = (560.0, 130.0)  # K3 里巨爪碎开的地方
C9_FLASH, C9_HOLD, C9_FOLLOW, C9_VIDEO = 12, 14, 28, 36


def load(p):
    return Image.open(p).convert("RGB").resize((W, H), Image.LANCZOS)


WHITE = Image.new("RGB", (W, H), (255, 255, 255))


def ease(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def view(img, scale, center, dx=0.0, dy=0.0, rot=0.0, margin=0.0, pt=None):
    """以 center（原图坐标）为中心放大 scale 倍，平移 (dx,dy) 输出像素、旋转 rot 度。center 会被夹住，保证不露边。
    返回画面和 pt（原图坐标，默认就是 center）在输出画面里的位置（忽略旋转）。"""
    pt = center if pt is None else pt
    hw, hh = W / (2 * scale), H / (2 * scale)
    m = margin / scale
    cx = min(max(center[0], hw + m), W - hw - m)
    cy = min(max(center[1], hh + m), H - hh - m)
    a = math.radians(rot)
    A, B = math.cos(a) / scale, math.sin(a) / scale
    D, E = -math.sin(a) / scale, math.cos(a) / scale
    ox, oy = W / 2 + dx, H / 2 + dy
    out = img.transform((W, H), Image.AFFINE, (A, B, cx - A * ox - B * oy, D, E, cy - D * ox - E * oy), resample=Image.BICUBIC)
    return out, ((pt[0] - cx) * scale + ox, (pt[1] - cy) * scale + oy)


def shake(f, f0, amp0, tau, seed, rot_max=0.6):
    """一拍二（每 2 帧换一次）的衰减抖动：返回 dx, dy, rot。"""
    if f < f0:
        return 0.0, 0.0, 0.0
    k = (f - f0) // 2 * 2
    amp = amp0 * math.exp(-(f - f0) / tau)
    rng = np.random.default_rng(seed * 1000 + k)
    ang = rng.uniform(0, 2 * math.pi)
    return amp * math.cos(ang), amp * math.sin(ang), rot_max * (amp / max(amp0, 1e-6)) * rng.uniform(-1, 1)


def jitter(f, amp, seed, rot=0.0):
    """一拍二的随机颤动，幅度 amp 像素、最大旋转 rot 度（不衰减，幅度由调用方给）。"""
    rng = np.random.default_rng(seed * 1000 + f // 2 * 2)
    ang = rng.uniform(0, 2 * math.pi)
    return amp * math.cos(ang), amp * math.sin(ang), rot * rng.uniform(-1, 1)


def add(*vs):
    return tuple(sum(x) for x in zip(*vs))


def speed_lines(center, seed, n=170, r_in=(0.26, 0.50), color=(255, 255, 255)):
    """集中线：从画面四周指向 center 的细楔形，2 倍超采样画再缩小。返回 RGBA。"""
    S = 2
    im = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(seed)
    diag = math.hypot(W, H)
    cx, cy = center[0] * S, center[1] * S
    for _ in range(n):
        th = rng.uniform(0, 2 * math.pi)
        r0 = rng.uniform(*r_in) * diag * S
        r1 = diag * 1.2 * S
        w = rng.uniform(3, 18) * S
        ux, uy = math.cos(th), math.sin(th)
        px, py = -uy, ux
        tip = (cx + ux * r0, cy + uy * r0)
        b1 = (cx + ux * r1 + px * w / 2, cy + uy * r1 + py * w / 2)
        b2 = (cx + ux * r1 - px * w / 2, cy + uy * r1 - py * w / 2)
        d.polygon([tip, b1, b2], fill=color + (int(rng.uniform(190, 255)),))
    return im.resize((W, H), Image.LANCZOS)


def over(base, rgba, k=1.0):
    """把 RGBA 叠到 RGB 上，整体透明度乘 k。"""
    if k <= 0:
        return base
    a = np.asarray(rgba).astype(np.float32) / 255
    b = np.asarray(base).astype(np.float32) / 255
    al = a[..., 3:4] * k
    return Image.fromarray(np.clip((b * (1 - al) + a[..., :3] * al) * 255, 0, 255).astype(np.uint8))


def bloom(base, center, k, radius=150, tint=(1.0, 0.96, 0.88)):
    """撞击点的白色闪光（滤色叠加）。"""
    if k <= 0:
        return base
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    g = np.exp(-(((xx - center[0]) ** 2 + (yy - center[1]) ** 2) / (radius ** 2)))[..., None] * k
    light = g * np.array(tint, np.float32)
    b = np.asarray(base).astype(np.float32) / 255
    return Image.fromarray(np.clip((1 - (1 - b) * (1 - np.clip(light, 0, 1))) * 255, 0, 255).astype(np.uint8))


def negative(img, thr):
    """黑白负片冲击帧：暗处变白、亮处变黑。"""
    lum = np.asarray(img.convert("L")).astype(np.float32) / 255
    return Image.fromarray(np.where(lum < thr, 255, 0).astype(np.uint8)).convert("RGB")


def vignette_dark(img, k):
    if k <= 0:
        return img
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / math.sqrt(2)
    m = 1 - k * np.clip((r - 0.35) / 0.65, 0, 1) ** 1.5
    return Image.fromarray(np.clip(np.asarray(img).astype(np.float32) * m[..., None], 0, 255).astype(np.uint8))


def knock_frames(path, speed, n, start=0.0):
    """读视频，从 start 秒起按 speed 倍速取 n 帧（缩放到 1344×768）。"""
    raw = subprocess.run([FF, "-nostdin", "-loglevel", "error", "-i", str(path), "-vf", f"scale={W}:{H}", "-f", "rawvideo",
                          "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    frames = np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)
    s0 = int(round(start * FPS))
    idx = [min(s0 + int(round(i * speed)), len(frames) - 1) for i in range(n)]
    return [Image.fromarray(frames[i]) for i in idx]


def video_audio(path, speed, start):
    """视频原声：从 start 秒起、按 speed 倍速，返回 (样本数, 2) 的 float32。"""
    raw = subprocess.run([FF, "-nostdin", "-loglevel", "error", "-ss", str(start), "-i", str(path), "-vn", "-af", f"atempo={speed}" if speed != 1 else "anull",
                          "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2)


def mix_in(L, R, a, frame, gain):
    """把视频原声从第 frame 帧起混进来（开头 30 毫秒淡入）。"""
    n = len(L)
    st = int(frame / FPS * SR)
    m = min(len(a), n - st)
    fade = np.minimum(1, np.arange(m) / (0.03 * SR))
    L[st:st + m] += gain * a[:m, 0] * fade
    R[st:st + m] += gain * a[:m, 1] * fade


def finish(L, R):
    st = np.stack([L, R], 1)
    st *= 0.89 / max(1e-6, np.abs(st).max())
    return (st * 32767).astype(np.int16)


def box(x, k):
    """长度 k 的滑动平均（粗低通）。"""
    return np.convolve(x, np.ones(k, np.float32) / k, mode="same").astype(np.float32)


def band(x, k_short, k_long):
    """短窗减长窗 = 带通。"""
    return box(x, k_short) - box(x, k_long)


def grains(n, t0, count, spread, dur, amp, rng, k=4):
    """t0 秒之后按指数分布撒 count 个短噪声颗粒（碎石声），越往后越稀越轻。返回 (L, R)。"""
    L = np.zeros(n, np.float32)
    R = np.zeros(n, np.float32)
    for _ in range(count):
        dt = rng.exponential(spread)
        p = int((t0 + dt) * SR)
        m = max(8, int(rng.uniform(*dur) * SR))
        a = amp * rng.uniform(0.3, 1.0) * math.exp(-dt / (2 * spread))
        pan = rng.uniform(-0.8, 0.8)
        g = rng.standard_normal(m).astype(np.float32) * np.exp(-np.arange(m) / (m / 4))
        if p + m >= n:
            continue
        g = box(g, k) * math.sqrt(k) if k > 1 else g
        L[p:p + m] += a * math.sqrt((1 - pan) / 2) * g
        R[p:p + m] += a * math.sqrt((1 + pan) / 2) * g
    return L, R


# ================= C5 =================

def render_c5(knock, speed, start):
    k1, k2, k3 = load(K1), load(K2), load(K3)
    kn = knock_frames(knock, speed, TOTAL - F_KNOCK, start) if knock else None
    lines = {}
    out = []
    for f in range(TOTAL):
        if f < F_FLASH:  # K1 预备：慢推 + 轻颤
            t = f / (F_FLASH - 1)
            dx, dy, rot = shake(f, 0, 3, 99, 11, rot_max=0.15)
            fr, _ = view(k1, 1.06 + 0.05 * t, (700, 380), dx, dy - 4 * t, rot, margin=14)
        elif f == F_FLASH:  # 闪白
            fr, hp = view(k2, 1.30, HIT, margin=34)
            fr = bloom(fr, hp, 1.0, radius=900, tint=(1, 1, 1))
            fr = Image.blend(fr, WHITE, 0.75)
        elif f < F_K2:  # 反色冲击帧
            dx, dy, rot = shake(f, F_NEG, 26, 99, 22)
            fr, hp = view(k2, 1.30, HIT, dx, dy, rot, margin=34)
            fr = negative(fr, 0.42 if f == F_NEG else 0.52)
            fr = over(fr, speed_lines(hp, 700 + f, n=150, r_in=(0.18, 0.42)), 1.0)
        elif f < F_K3:  # K2 顿帧
            t = (f - F_K2) / (F_K3 - F_K2 - 1)
            dx, dy, rot = shake(f, F_K2, 24, 3.5, 33)
            fr, hp = view(k2, 1.30 - 0.08 * t, HIT, dx, dy, rot, margin=34)
            fr = vignette_dark(fr, 0.55 * (1 - t))
            key = (f - F_K2) // 2
            if key not in lines:
                lines[key] = speed_lines(hp, 900 + key)
            fr = over(fr, lines[key], max(0.0, 1 - (f - F_K2) / 9))
            fr = bloom(fr, hp, 1.1 * math.exp(-(f - F_K2) / 2.5), radius=170)
        elif f < F_KNOCK:  # K3 弹开
            dx, dy, rot = shake(f, F_K3, 11, 4, 44, rot_max=0.4)
            fr, _ = view(k3, 1.06, (672, 384), dx - 1.0 * (f - F_K3), dy, rot, margin=22)
        else:  # 弹飞
            i = f - F_KNOCK
            dx, dy, rot = shake(f, F_K3, 11, 4, 44, rot_max=0.4)
            src = kn[i] if kn else k3
            fr, _ = view(src, 1.06, (672, 384), dx - 1.0 * (f - F_K3), dy, rot, margin=22)
        out.append(fr)
    return out


def sfx_c5(knock, speed, start):
    """临时音效：风声 → 撞击（瞬态 + 低频重击 + 金属泛音 + 火花噼啪）→ 弹飞段混视频原声。"""
    n = int(SR * TOTAL / FPS)
    t = np.arange(n) / SR
    rng = np.random.default_rng(5)
    L = np.zeros(n, np.float32)
    R = np.zeros(n, np.float32)
    th = F_FLASH / FPS
    # 风声：带通噪声，挥剑到撞击前渐强
    noise = rng.standard_normal(n).astype(np.float32)
    kern = -np.hanning(61) / 61
    kern[26:35] += np.hanning(9) / 9  # 短窗减长窗 = 带通
    bp = np.convolve(noise, kern, mode="same").astype(np.float32)
    env = np.clip(t / th, 0, 1) ** 2 * (t < th)
    L += 0.5 * bp * env
    R += 0.5 * np.roll(bp, 40) * env
    s = t - th
    on = s >= 0
    sp = np.where(on, s, 0)
    # 瞬态
    click = rng.standard_normal(n).astype(np.float32) * np.exp(-sp / 0.004) * on
    # 低频重击：80→45 Hz 下滑，过饱和
    ph = 2 * math.pi * np.cumsum(45 + 70 * np.exp(-sp / 0.04)) / SR
    thump = np.tanh(2.5 * np.sin(ph) * np.exp(-sp / 0.18)) * on
    # 金属泛音（非谐），左右略失谐
    clangL, clangR = np.zeros(n), np.zeros(n)
    for fr, a, dec in zip([410, 951, 1587, 2136, 2923, 3936], [1, .7, .5, .35, .25, .15], [.9, .6, .45, .3, .2, .15]):
        clangL += a * np.sin(2 * math.pi * fr * sp + rng.uniform(0, 6)) * np.exp(-sp / dec)
        clangR += a * np.sin(2 * math.pi * fr * 1.004 * sp + rng.uniform(0, 6)) * np.exp(-sp / dec)
    # 火花噼啪：稀疏脉冲，0.65 秒内渐稀
    crack = np.zeros(n, np.float32)
    k = int(th * SR)
    for _ in range(140):
        p = k + int(rng.exponential(0.18) * SR)
        if p < n - 200:
            crack[p:p + 60] += rng.uniform(-1, 1) * np.exp(-np.arange(60) / 8)
    L += 0.55 * click + 0.9 * thump + 0.22 * clangL * on + 0.35 * crack
    R += 0.55 * click + 0.9 * thump + 0.22 * clangR * on + 0.35 * np.roll(crack, 30)
    if knock:  # 弹飞段混入视频原声（同样倍速）
        mix_in(L, R, video_audio(knock, speed, start), F_KNOCK, 0.9)
    return finish(L, R)


# ================= C1 =================

def render_c1(video, speed, start):
    k1, k2 = load(C1_K1), load(C1_K2)
    vid = knock_frames(video, speed, TOTAL - C1_VIDEO, start) if video else None
    lines = {}
    out = []
    pull0 = C1_HOLD + 5  # 顿 5 帧后开始拉回全景
    for f in range(TOTAL):
        if f < C1_FLASH:  # 举爪蓄力：慢推、往上摇，颤动越来越强
            t = f / (C1_FLASH - 1)
            dx, dy, rot = jitter(f, 0.8 + 5.0 * t * t, 111, rot=0.15 * t)
            fr, _ = view(k1, 1.04 + 0.06 * ease(t), (672, 400 - 50 * t), dx, dy, rot, margin=10)
            fr = vignette_dark(fr, 0.25 * t)
        elif f == C1_FLASH:  # 闪白
            fr, hp = view(k2, 1.32, C1_HIT, margin=34)
            fr = bloom(fr, hp, 1.0, radius=900, tint=(1, 1, 1))
            fr = Image.blend(fr, WHITE, 0.75)
        elif f < C1_HOLD:  # 反色冲击帧
            dx, dy, rot = shake(f, C1_NEG, 30, 99, 122)
            fr, hp = view(k2, 1.32, C1_HIT, dx, dy, rot, margin=34)
            fr = negative(fr, 0.22 if f == C1_NEG else 0.30)  # 巨像占画面大，阈值低一点才看得出石块切面
            fr = over(fr, speed_lines(hp, 1700 + f, n=150, r_in=(0.18, 0.42)), 1.0)
        elif f < C1_VIDEO:  # 砸地顿帧：先停在落点，再拉回全景（= 视频首帧取景）
            t = (f - C1_HOLD) / (C1_VIDEO - C1_HOLD)
            u = ease((f - pull0) / (C1_VIDEO - 1 - pull0))
            scale = 1.32 + (1.06 - 1.32) * u
            c = (C1_HIT[0] + (672 - C1_HIT[0]) * u, C1_HIT[1] + (384 - C1_HIT[1]) * u)
            dx, dy, rot = add(shake(f, C1_HOLD, 28, 4.5, 133), jitter(f, 2.0, 134, rot=0.05))
            fr, hp = view(k2, scale, c, dx, dy, rot, margin=34 - 12 * u, pt=C1_HIT)
            fr = vignette_dark(fr, 0.5 * (1 - t))
            key = (f - C1_HOLD) // 2
            if key not in lines:
                lines[key] = speed_lines(hp, 1900 + key, color=(255, 248, 236))
            fr = over(fr, lines[key], max(0.0, 1 - (f - C1_HOLD) / 8))
            fr = bloom(fr, hp, 0.75 * math.exp(-(f - C1_HOLD) / 2.0), radius=260, tint=(1.0, 0.97, 0.92))
        else:  # 视频：碎石尘浪，机位一直微震
            i = f - C1_VIDEO
            dx, dy, rot = add(shake(f, C1_HOLD, 28, 4.5, 133), jitter(f, 2.0, 134, rot=0.05))
            src = vid[i] if vid else k2
            fr, _ = view(src, 1.06, (672, 384), dx, dy, rot, margin=22)
        out.append(fr)
    return out


def sfx_c1(video, speed, start):
    """临时音效：低频隆隆蓄力 → 下砸风声 → 砸地（瞬态 + 很沉的重击 + 碎石 + 尘浪）→ 视频原声。没有金属声。"""
    n = int(SR * TOTAL / FPS)
    t = np.arange(n) / SR
    rng = np.random.default_rng(1)
    L = np.zeros(n, np.float32)
    R = np.zeros(n, np.float32)
    th = C1_FLASH / FPS
    # 蓄力：低频隆隆 + 石头摩擦，渐强
    rum = box(rng.standard_normal(n).astype(np.float32), 500) * 20
    grind = band(rng.standard_normal(n).astype(np.float32), 10, 80) * 2.5
    env = np.clip(t / th, 0, 1) ** 2 * (t < th)
    L += 0.5 * rum * env + 0.12 * grind * env
    R += 0.5 * np.roll(rum, 90) * env + 0.12 * np.roll(grind, 50) * env
    # 下砸风声：撞击前 0.2 秒的低沉呼啸
    wh = band(rng.standard_normal(n).astype(np.float32), 25, 180) * 4
    wenv = np.clip((t - (th - 0.2)) / 0.2, 0, 1) ** 2 * (t < th)
    L += 0.55 * wh * wenv
    R += 0.55 * np.roll(wh, 60) * wenv
    s = t - th
    on = s >= 0
    sp = np.where(on, s, 0)
    click = rng.standard_normal(n).astype(np.float32) * np.exp(-sp / 0.006) * on
    # 很沉的重击：85→30 Hz 下滑，过饱和，衰减比 C5 长
    ph = 2 * math.pi * np.cumsum(30 + 55 * np.exp(-sp / 0.06)) / SR
    thump = np.tanh(3.0 * np.sin(ph) * np.exp(-sp / 0.35)) * on
    # 石头碎裂：低通噪声爆裂 + 碎石颗粒 + 落石零碎声
    crunch = box(rng.standard_normal(n).astype(np.float32), 6) * 2.4 * np.exp(-sp / 0.08) * on
    gL, gR = grains(n, th, 90, 0.22, (0.004, 0.025), 0.55, rng, k=5)
    dL, dR = grains(n, th + 0.12, 130, 0.55, (0.002, 0.010), 0.28, rng, k=3)
    # 尘浪：低通噪声，撞击后鼓起再慢慢消退
    dust = box(rng.standard_normal(n).astype(np.float32), 30) * 5
    denv = (1 - np.exp(-sp / 0.05)) * np.exp(-sp / 0.7) * on
    L += 0.4 * click + 1.0 * thump + 0.45 * crunch + gL + dL + 0.30 * dust * denv
    R += 0.4 * click + 1.0 * thump + 0.45 * np.roll(crunch, 25) + gR + dR + 0.30 * np.roll(dust, 70) * denv
    if video:
        mix_in(L, R, video_audio(video, speed, start), C1_VIDEO, 0.8)
    return finish(L, R)


# ================= C9 =================

def render_c9(video, speed, start):
    k1, k2, k3 = load(C9_K1), load(C9_K2), load(C9_K3)
    vid = knock_frames(video, speed, TOTAL - C9_VIDEO, start) if video else None
    lines = {}
    out = []
    for f in range(TOTAL):
        if f < C9_FLASH:  # 爪下蓄力：仰拍慢推（越推越快），越压越暗，地面轻颤
            t = f / (C9_FLASH - 1)
            dx, dy, rot = jitter(f, 0.6 + 1.8 * t, 91, rot=0.08)
            c = (C9_K1_FACE[0], C9_K1_FACE[1] + 20 * t)
            fr, _ = view(k1, 1.04 + 0.08 * t * t, c, dx, dy, rot, margin=10)
            fr = vignette_dark(fr, 0.12 + 0.38 * t)
        elif f < C9_HOLD:  # 闪白两帧（不反色）
            fr, hp = view(k2, 1.12, C9_FACE, margin=20, pt=C9_BLADE)
            fr = bloom(fr, hp, 1.0, radius=700, tint=(0.92, 0.97, 1.0))
            fr = Image.blend(fr, WHITE, 0.8 if f == C9_FLASH else 0.45)
        elif f < C9_FOLLOW:  # 出剑顿帧：继续推近，剑上的闪光慢慢收，轻集中线
            t = (f - C9_HOLD) / (C9_FOLLOW - C9_HOLD - 1)
            dx, dy, rot = shake(f, C9_HOLD, 8, 4, 92, rot_max=0.25)
            fr, hp = view(k2, 1.12 + 0.10 * ease(t), C9_FACE, dx, dy, rot, margin=20, pt=C9_BLADE)
            key = (f - C9_HOLD) // 2
            if key not in lines:
                lines[key] = speed_lines((W / 2, H / 2), 2900 + key, n=100, r_in=(0.34, 0.58))
            fr = over(fr, lines[key], 0.8 * max(0.0, 1 - (f - C9_HOLD) / 10))
            fr = bloom(fr, hp, 0.9 * math.exp(-(f - C9_HOLD) / 4.0) + 0.15, radius=240, tint=(0.9, 0.96, 1.0))
        else:  # K3 上撩收势（巨爪碎开）→ 视频；整段慢推一点
            u = (f - C9_FOLLOW) / (TOTAL - C9_FOLLOW)
            dx, dy, rot = shake(f, C9_FOLLOW, 14, 4, 93, rot_max=0.4)
            src = k3 if f < C9_VIDEO or not vid else vid[f - C9_VIDEO]
            fr, bp = view(src, 1.06 + 0.03 * u, (672, 384), dx, dy, rot, margin=22, pt=C9_BREAK)
            if f < C9_VIDEO:
                fr = bloom(fr, bp, 0.8 * math.exp(-(f - C9_FOLLOW) / 2.5), radius=200, tint=(0.95, 0.98, 1.0))
                if f == C9_FOLLOW:
                    fr = Image.blend(fr, WHITE, 0.3)
        out.append(fr)
    return out


def sfx_c9(video, speed, start):
    """临时音效：音乐抽空后只剩很轻的气流 → 挥剑破风 → 长长的剑鸣 → 巨爪碎开（闷响 + 碎石）→ 视频原声（压低）。"""
    n = int(SR * TOTAL / FPS)
    t = np.arange(n) / SR
    rng = np.random.default_rng(9)
    L = np.zeros(n, np.float32)
    R = np.zeros(n, np.float32)
    th = C9_FLASH / FPS
    # 蓄力：很轻的气流声，出剑前吸气般收紧
    air = band(rng.standard_normal(n).astype(np.float32), 6, 40) * 1.5
    aenv = np.clip((t - 0.05) / (th - 0.05), 0, 1) ** 3 * (t < th)
    L += 0.22 * air * aenv
    R += 0.22 * np.roll(air, 37) * aenv
    # 挥剑破风：出剑点前后的短促高频
    sw = band(rng.standard_normal(n).astype(np.float32), 2, 12) * 2.0
    senv = np.exp(-np.abs(t - th) / 0.035)
    L += 0.5 * sw * senv
    R += 0.5 * np.roll(sw, 20) * senv
    s = t - th
    on = s >= 0
    sp = np.where(on, s, 0)
    # 剑鸣：高频非谐泛音、长衰减，左右失谐出颤音
    ringL, ringR = np.zeros(n), np.zeros(n)
    for fr, a, dec in zip([1480, 2213, 3330, 4561, 6012, 7790], [1, .75, .55, .4, .28, .18], [2.2, 1.7, 1.3, 1.0, .7, .5]):
        ringL += a * np.sin(2 * math.pi * fr * sp + rng.uniform(0, 6)) * np.exp(-sp / dec)
        ringR += a * np.sin(2 * math.pi * fr * 1.0035 * sp + rng.uniform(0, 6)) * np.exp(-sp / dec)
    attack = 1 - np.exp(-sp / 0.004)
    shing = band(rng.standard_normal(n).astype(np.float32), 2, 8) * 2.0 * np.exp(-sp / 0.06) * on
    L += 0.32 * ringL * attack * on + 0.30 * shing
    R += 0.32 * ringR * attack * on + 0.30 * np.roll(shing, 15)
    # 巨爪碎开：闷响 + 碎石
    tk = C9_FOLLOW / FPS
    sk = t - tk
    onk = sk >= 0
    spk = np.where(onk, sk, 0)
    phk = 2 * math.pi * np.cumsum(38 + 40 * np.exp(-spk / 0.05)) / SR
    thud = np.tanh(2.0 * np.sin(phk) * np.exp(-spk / 0.25)) * onk
    gL, gR = grains(n, tk, 80, 0.3, (0.003, 0.018), 0.4, rng, k=4)
    L += 0.45 * thud + gL
    R += 0.45 * thud + gR
    if video:
        mix_in(L, R, video_audio(video, speed, start), C9_VIDEO, 0.55)
    return finish(L, R)


SHOTS = {"C5": (render_c5, sfx_c5), "C1": (render_c1, sfx_c1), "C9": (render_c9, sfx_c9)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shot", choices=list(SHOTS), default="C5")
    ap.add_argument("--video", "--knock", dest="video", help="接在原画后面的 H3 视频（首帧是最后一张原画）")
    ap.add_argument("--video-speed", "--knock-speed", dest="speed", type=float, default=1.0, help="视频段倍速")
    ap.add_argument("--video-start", "--knock-start", dest="start", type=float, default=0.0, help="视频从第几秒开始用")
    ap.add_argument("--c1-flash", type=int, default=12,
                    help="C1 闪白落在第几帧（默认 12；配乐 v1 要求 10，即 0.42 秒，对上第 2 拍）。反色、顿帧、接视频跟着整体平移")
    ap.add_argument("--c5-flash", type=int, default=6,
                    help="C5 闪白落在第几帧（默认 6；配乐 v1 要求 10：粗剪里 C5 从 9.58 秒开始，第 10 帧 = 10.0 秒，正好小节第一拍）。"
                         "蓄力相应变长，反色、顿帧、K3 长度不变，弹飞视频少用几帧")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    global C1_FLASH, C1_NEG, C1_HOLD, C1_VIDEO, F_FLASH, F_NEG, F_K2, F_K3, F_KNOCK
    C1_FLASH, C1_NEG, C1_HOLD, C1_VIDEO = a.c1_flash, a.c1_flash + 1, a.c1_flash + 3, a.c1_flash + 17
    F_FLASH, F_NEG, F_K2, F_K3, F_KNOCK = a.c5_flash, a.c5_flash + 1, a.c5_flash + 3, a.c5_flash + 15, a.c5_flash + 23
    render, sfx = SHOTS[a.shot]
    out = ROOT / a.out
    out.parent.mkdir(parents=True, exist_ok=True)
    video = a.video and ROOT / a.video
    frames = render(video, a.speed, a.start)
    with tempfile.TemporaryDirectory() as td:
        wav = pathlib.Path(td) / "sfx.wav"
        with wave.open(str(wav), "wb") as w:
            w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
            w.writeframes(sfx(video, a.speed, a.start).tobytes())
        p = subprocess.Popen([FF, "-nostdin", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                              "-r", str(FPS), "-i", "-", "-i", str(wav), "-c:v", "libx264", "-crf", "14", "-preset", "slow",
                              "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out)],
                             stdin=subprocess.PIPE)
        for fr in frames:
            p.stdin.write(np.asarray(fr, np.uint8).tobytes())
        p.stdin.close()
        p.wait()
    print(out.relative_to(ROOT), a.shot, len(frames), "帧")


if __name__ == "__main__":
    main()
