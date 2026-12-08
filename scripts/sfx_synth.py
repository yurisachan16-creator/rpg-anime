#!/usr/bin/env python3
"""程序合成 v2 的音效（不用素材库，没有版权问题）。随机种子固定，重跑结果一模一样。

输出 48 kHz 立体声 16 位 WAV 到 assets/sfx/gen/，外加 manifest.json：
  hit = 文件里“命中点”在第几秒（EDL 里 at = 画面命中时刻 − hit），rms_db 方便对音量。
音高跟配乐走：前段 G 小调一带（G、D、F、E♭、B♭），C6 那段偏 E 小调，结尾 C–G 空五度。
有音高的音效只用根音和五度，不碰三度，免得和配乐的大小调打架。

  glass_*      日期卡碎裂（C4 三张、C8 前半六张越碎越快）：破裂噪声 + 碎片叮当 + 落地零碎 + 大厅混响
  ring_shatter 光环炸碎（C8a 切 C8b）：倒吸一口气 → 大块碎裂 + 低频轰 + 全息闪粒
  heart        心跳一组（咚-咚）
  ui_reveal    名牌弹出（C2 的 LV.99，D6→G6）
  ui_boot      典当面板开机（C4）
  pop_1..3     日期卡弹出（G6、D7、G7 一张比一张高）
  ticks_c4     LV 99→50 读数滚动；ticks_c8 LV 50→1。逐帧数读数跳了几格，就在这一帧的 1/24 秒里均匀响几下，和画面数字同步
  ring_draw    光环画出来（C8a 开头，G 和弦往上滑一个八度）
  alert        红字 LV.1 警报（G5→D5）
  sword_ring   C9 配乐抽空后“只剩剑鸣”（D6；文件从 20.0 秒开始，0.5 秒处是第 492 帧挥斩）
  clear_chime  首杀达成（C6–G6–C7–G7 钟声，跟着横幅从左往右）
  ping         C11 头顶孤零零的 LV.1（C7 一声）
  hum          C6 裂剑渗光的细微嗡鸣 + 电弧噼啪

用法：uv run --offline --with numpy --with scipy python -I scripts/sfx_synth.py
"""
import json
import pathlib
import wave

import numpy as np
from scipy import signal

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "assets/sfx/gen"
SR, FPS = 48000, 24
MAN = {}


# ---------- 小工具 ----------
def T(dur):
    return np.arange(int(round(dur * SR))) / SR


def filt(x, kind, f, order=2):
    return signal.sosfilt(signal.butter(order, f, btype=kind, fs=SR, output="sos"), x, axis=0)


def env(t, tau, att=0.001):
    e = np.exp(-np.maximum(t, 0) / tau) * (t >= 0)
    return e * np.clip(t / att, 0, 1) if att > 0 else e


def pan2(x, p):  # p：−1 左 … +1 右，等功率
    a = (p + 1) * np.pi / 4
    return np.stack([x * np.cos(a), x * np.sin(a)], 1)


def add(dst, src, at):  # 把 src 叠到 dst 的第 at 秒，越界部分截掉
    i = int(round(at * SR))
    if i < 0:
        src, i = src[-i:], 0
    m = min(len(src), len(dst) - i)
    if m > 0:
        dst[i:i + m] += src[:m]


def hall(x, rt=1.1, wet=0.22, seed=0, lo=300, hi=7000, pre=0.012):
    """合成混响：两路去相关噪声 × 指数衰减当冲激响应，FFT 卷积。rt 约等于 RT60。"""
    rng = np.random.default_rng(seed)
    t = T(rt)
    ir = rng.standard_normal((len(t), 2)) * np.exp(-t * 6.9 / rt)[:, None]
    ir = filt(ir, "bandpass", [lo, hi])
    ir[: int(pre * SR)] = 0
    ir /= np.sqrt((ir ** 2).sum(0, keepdims=True))
    w = np.stack([signal.fftconvolve(x[:, c], ir[:, c]) for c in range(2)], 1)
    d = np.zeros_like(w)
    d[: len(x)] = x
    return d * (1 - 0.5 * wet) + w * wet


def tone(f, dur, tau, att=0.002, glide=0.0, partials=((1, 1.0),)):
    """正弦音（可带泛音）；glide=−0.04 表示起音低 4%，十几毫秒内滑到 f。"""
    t = T(max(dur, 7 * tau))  # 至少 7τ，尾巴落到 −60 dB 以下再结束，免得截断出咔哒
    ph = 2 * np.pi * np.cumsum(f * (1 + glide * np.exp(-t / 0.012))) / SR
    return sum(a * np.sin(r * ph) for r, a in partials if f * r < 19000) * env(t, tau, att)


def sweep(f_hi, f_lo, tau_f, dur):  # 频率从 f_hi 指数落到 f_lo 的正弦（低频轰、心跳用）
    t = T(dur)
    return np.sin(2 * np.pi * np.cumsum(f_lo + (f_hi - f_lo) * np.exp(-t / tau_f)) / SR), t


def bell(f, dur=2.0, tau=0.9, ratio=1.4, index=2.2):  # FM 钟声：非整数倍调制 → 钟的不和谐泛音
    t = T(max(dur, 7 * tau))
    mod = np.sin(2 * np.pi * f * ratio * t) * index * np.exp(-t / 0.35)
    s = np.sin(2 * np.pi * f * t + mod) * env(t, tau, 0.002)
    return s + 0.25 * np.sin(2 * np.pi * f * 2 * t) * env(t, tau * 0.5, 0.002)


def finish(x, name, hit=0.0, note=""):
    """归一到峰值 −1 dBFS，切掉尾部 −72 dB 以下的部分，末尾 15 ms 淡出，写 16 位 WAV。"""
    x = np.asarray(x, np.float64)
    x = x / np.abs(x).max() * 10 ** (-1 / 20)
    loud = np.nonzero(np.abs(x).max(1) > 10 ** (-72 / 20))[0]
    x = x[: min(len(x), loud[-1] + 1 + int(0.01 * SR))].copy()
    fo = int(0.015 * SR)
    x[-fo:] *= np.linspace(1, 0, fo)[:, None]
    with wave.open(str(OUT / f"{name}.wav"), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
    MAN[name] = {"hit": round(hit, 4), "seconds": round(len(x) / SR, 3),
                 "rms_db": round(20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12), 1), "note": note}


# ---------- 玻璃 ----------
def shard(rng, f0, tau):
    t = T(min(6 * tau, 0.6))
    r2, r3 = 2.32 + rng.normal(0, 0.06), 4.25 + rng.normal(0, 0.12)
    ph = rng.uniform(0, 2 * np.pi, 3)
    s = np.sin(2 * np.pi * f0 * t + ph[0]) * env(t, tau, 0.0004)
    if f0 * r2 < 19000:
        s += 0.45 * np.sin(2 * np.pi * f0 * r2 * t + ph[1]) * env(t, tau * 0.6, 0.0004)
    if f0 * r3 < 19000:
        s += 0.22 * np.sin(2 * np.pi * f0 * r3 * t + ph[2]) * env(t, tau * 0.35, 0.0004)
    return s


def glass(seed, n=36, spread=0.18, size=1.0, fmin=2000, fmax=8500, dur=1.4, late=6, thump=0.25, rt=1.0, wet=0.2):
    """碎玻璃：一下宽带破裂噪声 + n 片碎片叮当（前密后稀）+ late 片落地零碎 + 一点低频闷响 + 混响。"""
    rng = np.random.default_rng(seed)
    t = T(dur + 0.6)  # 多留 0.6 秒，最后几片碎片不被截断
    out = np.zeros((len(t), 2))
    out += 0.9 * filt(rng.standard_normal((len(t), 2)), "highpass", 1800) * env(t, 0.010 * size, 0.0003)[:, None]
    out += 0.45 * filt(rng.standard_normal((len(t), 2)), "bandpass", [700, 4500]) * env(t, 0.045 * size, 0.0015)[:, None]
    for i in range(n + late):
        main = i < n
        t0 = min(rng.exponential(spread * 0.4) if main else rng.uniform(spread, spread * 3.2), dur - 0.25)
        f0 = np.exp(rng.uniform(np.log(fmin), np.log(fmax)))
        tau = rng.uniform(0.018, 0.075) * (1.25 if f0 < 4000 else 0.8)
        amp = rng.uniform(0.25, 1.0) * np.exp(-t0 / (spread * 1.4)) if main else rng.uniform(0.15, 0.4)
        add(out, pan2(0.5 * amp * shard(rng, f0, tau), rng.uniform(-0.75, 0.75)), t0)
    if thump > 0:
        b, tb = sweep(102, 42, 0.025, 0.6)
        add(out, pan2(thump * b * env(tb, 0.06 * size, 0.002), 0), 0)
    return hall(out, rt=rt, wet=wet, seed=seed + 1000)


def ring_shatter():
    pre = 0.28
    rng = np.random.default_rng(902)
    out = np.zeros((int((pre + 4.4) * SR), 2))
    sw = T(pre)  # 倒吸气：高频噪声在 0.28 秒里指数涨上来，命中点戛然而止
    add(out, 0.35 * filt(rng.standard_normal((len(sw), 2)), "bandpass", [1500, 9000]) * np.exp((sw - pre) / 0.07)[:, None], 0)
    big = glass(901, n=110, spread=0.35, size=1.7, fmin=1500, fmax=9000, dur=2.2, late=20, thump=0, rt=1.6, wet=0.3)
    add(out, big / np.abs(big).max() * 0.9, pre)
    b, tb = sweep(64, 34, 0.08, 2.2)  # 低频轰（2.2 秒，落到 −60 dB）
    add(out, pan2(0.9 * np.tanh(2 * b) / np.tanh(2) * env(tb, 0.32, 0.003), 0), pre)
    for _ in range(60):  # 全息闪粒
        g = tone(np.exp(rng.uniform(np.log(5000), np.log(11000))), 0.15, rng.uniform(0.015, 0.04), att=0.001)
        add(out, pan2(rng.uniform(0.05, 0.18) * g, rng.uniform(-0.9, 0.9)), pre + rng.exponential(0.45))
    return out, pre


# ---------- 心跳 ----------
def thump(f_hi, f_lo, tau, seed):
    """一下心跳：基频比真实心跳高一点（60–110 Hz）+ 120–400 Hz 的“闷敲”。
    人耳对 50 Hz 以下很迟钝，那部分只会把波形峰值顶高、逼限幅器把整片压小（v2 第一版就因此整片小了 1.3 dB），所以高通切掉。"""
    s, t = sweep(f_hi, f_lo, 0.03, 0.4)
    s = np.tanh(3.0 * s * env(t, tau, 0.004)) / np.tanh(3.0)  # 过载出谐波，小喇叭上也听得见
    rng = np.random.default_rng(seed)
    knock = filt(rng.standard_normal(len(t)), "bandpass", [120, 400]) * env(t, 0.02, 0.002)
    click = filt(rng.standard_normal(len(t)), "lowpass", 320) * env(t, 0.012, 0.001)
    return s + 0.9 * knock + 0.4 * click


def heart():
    out = np.zeros((int(0.62 * SR), 2))
    add(out, pan2(thump(95, 58, 0.07, 11), 0), 0.0)
    add(out, pan2(0.72 * thump(110, 66, 0.055, 12), 0), 0.19)
    return filt(filt(out, "lowpass", 1200), "highpass", 45, order=4)  # 闷在胸腔里；切掉 45 Hz 以下


# ---------- HUD ----------
def ui_reveal():
    out = np.zeros((int(1.0 * SR), 2))
    add(out, pan2(tone(1174.66, 0.4, 0.05, glide=-0.04, partials=((1, 1), (2, 0.18), (3, 0.06))), -0.15), 0.0)
    add(out, pan2(0.9 * tone(1567.98, 0.5, 0.09, glide=-0.03, partials=((1, 1), (2, 0.2), (3, 0.07))), 0.15), 0.045)
    nz = filt(np.random.default_rng(31).standard_normal((int(0.06 * SR), 2)), "bandpass", [4000, 10000])
    add(out, 0.25 * nz * env(T(0.06), 0.012, 0.004)[:, None], 0.0)  # 扫描线那一下“嚓”
    return hall(out, rt=0.6, wet=0.12, seed=32, lo=800, hi=9000)


def ui_boot():
    out = np.zeros((int(0.7 * SR), 2))
    t = T(0.12)
    s = np.sin(2 * np.pi * np.cumsum(700 * (2400 / 700) ** (t / 0.12)) / SR) * np.sin(np.pi * t / 0.12) ** 2
    add(out, pan2(0.5 * s, -0.3), 0)
    add(out, pan2(0.8 * tone(1567.98, 0.4, 0.07, partials=((1, 1), (2, 0.15))), 0.2), 0.11)
    sw = filt(np.random.default_rng(41).standard_normal((int(0.14 * SR), 2)), "bandpass", [2500, 9000])
    add(out, 0.18 * sw * (np.sin(np.pi * T(0.14) / 0.14) ** 2)[:, None], 0)
    return hall(out, rt=0.6, wet=0.12, seed=42, lo=800, hi=9000)


def pop(f, seed):
    out = np.zeros((int(0.35 * SR), 2))
    add(out, pan2(tone(f, 0.3, 0.04, att=0.001, glide=-0.08, partials=((1, 1), (2.76, 0.25))), 0), 0)
    ck = filt(np.random.default_rng(seed).standard_normal((int(0.01 * SR), 2)), "highpass", 3000)
    add(out, 0.3 * ck * env(T(0.01), 0.002, 0.0003)[:, None], 0)
    return hall(out, rt=0.5, wet=0.15, seed=seed + 1, lo=1000, hi=10000)


def ticks(level, f0, f1, fmap, seed):
    """逐帧：读数从上一帧到这一帧跳了 n 格，就在这一帧的 1/24 秒里均匀响 n 下（第一下对齐数字变的那一刻）。"""
    rng = np.random.default_rng(seed)
    out = np.zeros((int(((f1 - f0 + 1) / FPS + 0.1) * SR), 2))
    k = 0
    for f in range(f0, f1 + 1):
        a, b = level(f - 1), level(f)
        n = abs(b - a)
        for j in range(n):
            v = a - (j + 1) * np.sign(a - b)  # 这一下之后显示的数
            t = T(0.012)
            s = np.sin(2 * np.pi * fmap(v) * t) * env(t, 0.0025, 0.0002)
            add(out, pan2(s * rng.uniform(0.8, 1.0), 0.25 * np.sin(k * 1.7)), (f - f0 + j / n) / FPS)
            k += 1
    return out, k


def eio(t):
    return 4 * t ** 3 if t < .5 else 1 - (-2 * t + 2) ** 3 / 2


def lv_c4(f):  # 和 hud.html 的 level() 一致
    return 99 if f < 182 else int(np.floor(99 - 49 * eio(min(max((f - 182) / 15, 0), 1)) + 0.5))  # JS Math.round：.5 往上


C8LV = [(412, 50), (422, 49), (432, 42), (437, 33), (441, 20), (445, 11), (448, 2), (450, 1)]


def lv_c8(f):
    if f <= C8LV[0][0]:
        return 50
    for (fa, va), (fb, vb) in zip(C8LV, C8LV[1:]):
        if f <= fb:
            return int(np.floor(va + (vb - va) * (f - fa) / (fb - fa) + 0.5))  # JS Math.round：.5 往上
    return 1


def ring_draw():
    t = T(2.2)
    out = np.zeros((len(t), 2))
    up = np.clip(t / 0.3, 0, 1)
    shape = np.where(t < 0.3, (t / 0.3) ** 2, np.exp(-(t - 0.3) / 0.35))
    for base, a in ((392.0, 1.0), (587.33, 0.6), (784.0, 0.5)):  # G4 D5 G5 → 滑上一个八度
        for det, p in ((-0.004, -0.5), (0.004, 0.5)):
            out += pan2(0.3 * a * shape * np.sin(2 * np.pi * np.cumsum(base * (1 + det) * 2 ** up) / SR), p)
    nz = np.random.default_rng(51).standard_normal((len(t), 2))
    w = up[:, None]
    out += 0.12 * shape[:, None] * (filt(nz, "bandpass", [800, 2500]) * (1 - w) + filt(nz, "bandpass", [3000, 9000]) * w)
    out *= np.clip((t[-1] - t) / 0.2, 0, 1)[:, None]
    return hall(out, rt=1.0, wet=0.2, seed=52, lo=500, hi=9000)


def alert():
    out = np.zeros((int(0.8 * SR), 2))
    t = T(0.11)
    for f, at in ((783.99, 0.0), (587.33, 0.13)):  # G5 → D5
        ph = 2 * np.pi * f * t
        s = (np.sin(ph) + np.sin(3 * ph) / 3 + 0.6 * np.sin(5 * ph) / 5) * np.clip(t / 0.004, 0, 1) * np.clip((0.11 - t) / 0.02, 0, 1)
        add(out, pan2(0.6 * s, 0), at)
    out = filt(out, "lowpass", 4000)
    b, tb = sweep(90, 50, 0.02, 0.5)
    add(out, pan2(0.6 * b * env(tb, 0.07, 0.002), 0), 0)
    return hall(out, rt=0.9, wet=0.18, seed=61, lo=400, hi=6000)


def sword_ring():
    dur, hit, f0 = 2.4, 0.5, 1174.66  # D6
    rng = np.random.default_rng(71)
    t = T(dur)
    e = np.where(t < hit, 0.35 * np.clip(t / 0.08, 0, 1) + 0.65 * np.clip(t / hit, 0, 1) ** 3, np.exp(-(t - hit) / 0.85))
    e *= np.clip((dur - 0.08 - t) / 0.25, 0, 1)
    out = np.zeros((len(t), 2))
    for r, a in ((1, 1.0), (2.003, 0.45), (2.76, 0.32), (5.40, 0.12)):
        for det, p in ((-0.7, -0.35), (0.7, 0.35)):  # 两条略微失谐 → 1.4 Hz 的拍频，“嗡——”地颤
            vib = 1 + 0.0015 * np.sin(2 * np.pi * 5.2 * t + rng.uniform(0, 6.28))
            out += pan2(0.25 * a * np.sin(2 * np.pi * np.cumsum((f0 * r + det) * vib) / SR + rng.uniform(0, 6.28)), p)
    out *= e[:, None]
    nz = filt(rng.standard_normal((int(0.25 * SR), 2)), "highpass", 3500)
    add(out, 0.3 * nz * env(T(0.25), 0.04, 0.003)[:, None], hit)  # 挥斩那一下“铮”
    return hall(out, rt=1.6, wet=0.28, seed=72, lo=600, hi=9000)


def clear_chime():
    out = np.zeros((int(7.6 * SR), 2))
    for i, (f, p) in enumerate(((1046.50, -0.6), (1567.98, -0.2), (2093.00, 0.2), (3135.96, 0.6))):  # C6 G6 C7 G7，左→右
        add(out, pan2((1 - 0.12 * i) * bell(f, tau=1.0 - 0.12 * i), p), i * 0.055)
    rng = np.random.default_rng(81)
    for _ in range(24):
        g = tone(np.exp(rng.uniform(np.log(4000), np.log(9000))), 0.2, rng.uniform(0.02, 0.05))
        add(out, pan2(rng.uniform(0.04, 0.12) * g, rng.uniform(-0.9, 0.9)), 0.05 + rng.exponential(0.4))
    return hall(out, rt=1.8, wet=0.3, seed=82, lo=600, hi=10000)


def ping():  # 片尾前 1.6 秒才响，衰减放快（τ 0.9 秒），剩下的交给片尾淡出
    out = np.zeros((int(6.6 * SR), 2))
    add(out, pan2(bell(2093.0, dur=2.2, tau=0.9, index=1.2), 0), 0)
    return hall(out, rt=1.8, wet=0.32, seed=91, lo=600, hi=10000)


def hum():
    dur = 1.7
    rng = np.random.default_rng(101)
    t = T(dur)
    am = 1 + 0.25 * np.sin(2 * np.pi * 7.3 * t) * np.sin(2 * np.pi * 0.9 * t)
    s = sum(a * np.sin(2 * np.pi * 82.41 * r * t + rng.uniform(0, 6.28)) for r, a in ((1, 1), (2, .5), (3, .35), (4, .2), (6, .1)))  # E2
    out = pan2(0.5 * np.tanh(1.5 * s * am) * np.clip(t / 0.15, 0, 1) * np.clip((dur - t) / 0.4, 0, 1), 0)
    for _ in range(18):  # 电弧噼啪
        n = int(rng.uniform(0.004, 0.02) * SR)
        cr = filt(rng.standard_normal((n, 2)), "bandpass", [1500, 7000]) * env(T(n / SR), 0.004, 0.0003)[:, None]
        add(out, rng.uniform(0.1, 0.45) * cr, rng.uniform(0.05, dur - 0.3))
    return hall(out, rt=0.8, wet=0.15, seed=102, lo=200, hi=6000)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    # C4 三张大卡：一张比一张碎得狠；C8 前半六张：越来越小、越来越亮（越碎越快）
    for name, seed, kw in [("glass_c4a", 201, {}), ("glass_c4b", 202, {"n": 42, "size": 1.1}), ("glass_c4c", 203, {"n": 50, "size": 1.25, "spread": 0.22}),
                           ("glass_c8a", 301, {"n": 34, "size": 0.95}), ("glass_c8b", 302, {"n": 30, "size": 0.9, "fmin": 2300}),
                           ("glass_c8c", 303, {"n": 28, "size": 0.85, "fmin": 2500}), ("glass_c8d", 304, {"n": 24, "size": 0.8, "fmin": 2700, "spread": 0.14}),
                           ("glass_c8e", 305, {"n": 22, "size": 0.75, "fmin": 2900, "spread": 0.12}), ("glass_c8f", 306, {"n": 20, "size": 0.7, "fmin": 3100, "spread": 0.1})]:
        finish(glass(seed, **kw), name, 0, "日期卡碎裂")
    x, pre = ring_shatter()
    finish(x, "ring_shatter", pre, "光环炸碎，命中点前 0.28 秒是倒吸气")
    finish(heart(), "heart", 0, "心跳一组，第二下在 0.19 秒")
    finish(ui_reveal(), "ui_reveal", 0, "名牌弹出")
    finish(ui_boot(), "ui_boot", 0, "面板开机")
    for i, (f, sd) in enumerate(((1567.98, 401), (2349.32, 402), (3135.96, 403)), 1):
        finish(pop(f, sd), f"pop_{i}", 0, "日期卡弹出")
    x, n4 = ticks(lv_c4, 182, 197, lambda v: 2600 + 12 * (v - 50), 501)
    finish(x, "ticks_c4", 0, f"第 182 帧起，LV 99→50，共 {n4} 下")
    x, n8 = ticks(lv_c8, 412, 450, lambda v: 1500 + 22 * v, 502)
    finish(x, "ticks_c8", 0, f"第 412 帧起，LV 50→1，共 {n8} 下")
    finish(ring_draw(), "ring_draw", 0, "光环画出")
    finish(alert(), "alert", 0, "红字 LV.1")
    finish(sword_ring(), "sword_ring", 0.5, "从 20.0 秒开始；0.5 秒处 = 第 492 帧挥斩")
    finish(clear_chime(), "clear_chime", 0, "首杀达成")
    finish(ping(), "ping", 0, "孤零零的 LV.1")
    finish(hum(), "hum", 0, "C6 嗡鸣")
    (OUT / "manifest.json").write_text(json.dumps(MAN, ensure_ascii=False, indent=1))
    for k, v in MAN.items():
        print(f"  {k:13s} {v['seconds']:5.2f}s  RMS {v['rms_db']:6.1f} dB  hit {v['hit']}  {v['note']}")


if __name__ == "__main__":
    main()
