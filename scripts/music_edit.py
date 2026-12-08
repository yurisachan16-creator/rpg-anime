#!/usr/bin/env python3
"""按剪辑表把配乐的几段接成一条和画面等长的音轨。

用法：music_edit.py docs/music-v1.json

剪辑表：
  out      输出 WAV（48 kHz 16 位立体声）
  seconds  总长（= 画面帧数 / 24）
  parts    每段：src（源 WAV）、src_t（源里的秒）、at（放到时间线第几秒）、until（放到第几秒为止）、
           fade_in / fade_out（秒，等功率；以边界为中心，前后各一半，相邻两段自然交叉淡化）、gain_db
           源时间 = src_t + (时间线 − at)。要对拍，就让 at − src_t 落在拍子网格上。
"""
import json
import pathlib
import sys
import wave

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
SR = 48000


def load(path):
    w = wave.open(str(path))
    assert w.getframerate() == SR and w.getsampwidth() == 2, path
    x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    return x.reshape(-1, w.getnchannels())[:, :2]


def ramp(n, up):
    t = (np.arange(n) + 0.5) / max(n, 1)
    return np.sin(t * np.pi / 2) if up else np.cos(t * np.pi / 2)


def main():
    spec = json.loads((ROOT / sys.argv[1]).read_text())
    total = int(round(spec["seconds"] * SR))
    out = np.zeros((total, 2), np.float32)
    cache = {}
    for p in spec["parts"]:
        src = cache.setdefault(p["src"], load(ROOT / p["src"]))
        fi, fo = p.get("fade_in", 0.03), p.get("fade_out", 0.03)
        t0, t1 = p["at"] - fi / 2, p["until"] + fo / 2
        a = max(0, int(round(t0 * SR)))
        b = min(total, int(round(t1 * SR)))
        s0 = int(round((p["src_t"] + (a / SR - p["at"])) * SR))
        seg = np.zeros((b - a, 2), np.float32)
        lo, hi = max(0, s0), min(len(src), s0 + (b - a))
        seg[lo - s0:hi - s0] = src[lo:hi]
        env = np.ones(b - a, np.float32)
        nfi = int(round(fi * SR))
        if nfi and a == int(round(t0 * SR)):
            env[:nfi] *= ramp(nfi, True)
        nfo = int(round(fo * SR))
        if nfo and b == int(round(t1 * SR)):
            env[-nfo:] *= ramp(nfo, False)
        out[a:b] += seg * env[:, None] * 10 ** (p.get("gain_db", 0) / 20)
        print(f"  {p.get('name', '')}: 源 {p['src_t']:.2f}s → 时间线 {p['at']:.2f}–{p['until']:.2f}s")
    peak = float(np.abs(out).max())
    dst = ROOT / spec["out"]
    dst.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(dst), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(out, -1, 1) * 32767).astype(np.int16).tobytes())
    print(f"→ {spec['out']}  {total / SR:.3f} 秒，峰值 {20 * np.log10(peak + 1e-9):.1f} dBFS")


if __name__ == "__main__":
    main()
