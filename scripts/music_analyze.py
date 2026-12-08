#!/usr/bin/env python3
"""分析配乐：实际 BPM、拍子相位、小节线、静音段、每小节能量。

用法：music_analyze.py 音频.wav [出图.png]
只用 numpy + wave，读 16 位 PCM WAV。
"""
import json
import sys
import wave

import numpy as np

HOP = 480  # 48 kHz 下 10 ms


def load(path):
    w = wave.open(path)
    sr, n, ch = w.getframerate(), w.getnframes(), w.getnchannels()
    x = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float32) / 32768.0
    return x.reshape(-1, ch).mean(1), sr


def stft_mag(x, nfft=2048, hop=HOP):
    win = np.hanning(nfft).astype(np.float32)
    frames = np.lib.stride_tricks.sliding_window_view(x, nfft)[::hop]
    out = np.empty((len(frames), nfft // 2 + 1), np.float32)
    for i in range(0, len(frames), 2000):
        out[i:i + 2000] = np.abs(np.fft.rfft(frames[i:i + 2000] * win, axis=1))
    return out


def smooth(v, n):
    k = np.ones(n) / n
    return np.convolve(v, k, mode="same")


def comb_score(env, period, phase):
    idx = phase + period * np.arange(int((len(env) - 1 - phase) / period))
    i0 = np.floor(idx).astype(int)
    fr = idx - i0
    return float(np.mean(env[i0] * (1 - fr) + env[np.minimum(i0 + 1, len(env) - 1)] * fr))


def main():
    path = sys.argv[1]
    png = sys.argv[2] if len(sys.argv) > 2 else None
    x, sr = load(path)
    assert sr == 48000, sr
    fps = sr / HOP  # 每秒 100 帧
    S = stft_mag(x)
    freqs = np.fft.rfftfreq(2048, 1 / sr)
    logS = np.log1p(100 * S)
    flux = np.maximum(0, np.diff(logS, axis=0)).sum(1)
    flux = np.concatenate([[0], flux])
    env = np.maximum(0, flux - smooth(flux, 41))
    env /= env.max() + 1e-9

    # 粗测速：自相关
    ac = np.correlate(env, env, "full")[len(env) - 1:]
    lags = np.arange(25, 90)
    best_lag = lags[np.argmax(ac[lags])]
    # 细测速：140–160 BPM 梳状搜索
    best = (0, 0, 0)
    for bpm in np.arange(140, 160.001, 0.02):
        period = 60 * fps / bpm
        for ph in np.arange(0, period, 0.5):
            s = comb_score(env, period, ph)
            if s > best[0]:
                best = (s, bpm, ph)
    _, bpm, phase = best
    period = 60 * fps / bpm
    beats = phase + period * np.arange(int((len(env) - 1 - phase) / period))
    beat_t = beats / fps

    # 拍子漂移：每 16 拍一段重新找最佳相位
    drift = []
    for k in range(0, len(beats) - 16, 16):
        seg = beats[k:k + 16]
        offs = np.arange(-6, 6.01, 0.5)
        sc = [np.mean(np.interp(seg + o, np.arange(len(env)), env)) for o in offs]
        drift.append(float(offs[int(np.argmax(sc))] / fps * 1000))

    # 重拍：低频（40–150 Hz）能量按拍位 mod 4 累加
    lo = (freqs >= 40) & (freqs <= 150)
    low_e = S[:, lo].sum(1)
    beat_low = np.array([low_e[int(round(b))] for b in beats])
    mod = [float(beat_low[i::4].mean()) for i in range(4)]
    down = int(np.argmax(mod))
    bars = beats[down::4]

    # 静音段：50 ms RMS 低于峰值 35 dB、连续 0.25 秒以上
    w = int(0.05 * sr)
    rms = np.sqrt(np.convolve(x * x, np.ones(w) / w, mode="same")[::HOP] + 1e-12)
    db = 20 * np.log10(rms / rms.max())
    quiet = db < -35
    sil = []
    i = 0
    while i < len(quiet):
        if quiet[i]:
            j = i
            while j < len(quiet) and quiet[j]:
                j += 1
            if (j - i) / fps >= 0.25:
                sil.append([round(i / fps, 2), round(j / fps, 2)])
            i = j
        else:
            i += 1

    # 每小节能量
    hi = freqs >= 4000
    mid = (freqs > 150) & (freqs < 4000)
    rows = []
    for k in range(len(bars) - 1):
        a, b = int(bars[k]), int(bars[k + 1])
        seg = S[a:b]
        tot = 10 * np.log10(np.mean(seg ** 2) + 1e-12)
        rows.append({
            "bar": k + 1,
            "t": round(bars[k] / fps, 3),
            "db": round(float(tot), 1),
            "low": round(float(10 * np.log10(np.mean(seg[:, lo] ** 2) + 1e-12)), 1),
            "mid": round(float(10 * np.log10(np.mean(seg[:, mid] ** 2) + 1e-12)), 1),
            "high": round(float(10 * np.log10(np.mean(seg[:, hi] ** 2) + 1e-12)), 1),
            "onset": round(float(env[a:b].mean()), 3),
        })
    top = max(r["db"] for r in rows)
    for r in rows:
        r["rel"] = round(r["db"] - top, 1)

    res = {
        "file": path,
        "seconds": round(len(x) / sr, 3),
        "bpm": round(float(bpm), 2),
        "bpm_autocorr": round(60 * fps / best_lag, 1),
        "first_beat_s": round(float(beat_t[0]), 3),
        "downbeat_phase": down,
        "first_bar_s": round(float(bars[0] / fps), 3),
        "drift_ms_per_16beats": [round(d) for d in drift],
        "silences": sil,
        "bars": rows,
    }
    out = path.rsplit(".", 1)[0] + ".analysis.json"
    with open(out, "w") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print(f"{path}: {res['seconds']} 秒, BPM {res['bpm']}（自相关 {res['bpm_autocorr']}）, 第一拍 {res['first_beat_s']} 秒, 第一个小节线 {res['first_bar_s']} 秒")
    print("每 16 拍相位漂移 ms:", res["drift_ms_per_16beats"])
    print("静音段:", sil)
    print("小节  起点s   相对dB  低频  中频  高频  起音")
    for r in rows:
        bar = "#" * max(0, int((r["rel"] + 30) / 1.5))
        print(f"{r['bar']:>3} {r['t']:>7.2f} {r['rel']:>7.1f} {r['low']:>5.0f} {r['mid']:>5.0f} {r['high']:>5.0f} {r['onset']:>5.2f} {bar}")

    if png:
        from PIL import Image, ImageDraw, ImageFont
        W, H = 1600, 360
        im = Image.new("RGB", (W, H), (16, 18, 22))
        d = ImageDraw.Draw(im)
        f = ImageFont.truetype("/System/Library/Fonts/Hiragino Sans GB.ttc", 14)
        n = len(db)
        cols = np.array_split(np.arange(n), W)
        for c, ids in enumerate(cols):
            v = db[ids].max() if len(ids) else -80
            h = int(max(0, (v + 50) / 50) * (H - 60))
            d.line([(c, H - 30), (c, H - 30 - h)], fill=(110, 180, 230))
        for r in rows:
            xx = int(r["t"] * fps / n * W)
            d.line([(xx, H - 30), (xx, 20)], fill=(70, 70, 80))
            if r["bar"] % 4 == 1:
                d.text((xx + 2, 2), str(r["bar"]), font=f, fill=(255, 220, 120))
        for a, b in sil:
            d.rectangle([int(a * fps / n * W), H - 28, int(b * fps / n * W), H - 18], fill=(255, 80, 80))
        for s in range(0, int(len(x) / sr), 10):
            xx = int(s * fps / n * W)
            d.text((xx + 2, H - 16), f"{s}s", font=f, fill=(180, 180, 180))
        im.save(png)


if __name__ == "__main__":
    main()
