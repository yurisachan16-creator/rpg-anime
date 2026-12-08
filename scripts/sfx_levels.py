#!/usr/bin/env python3
"""量 EDL 里每个音效在成片里“听起来”多响（我听不到，只能靠数）。

先跑 rough_cut.py EDL --mix-only --stems 得到 stems.npy（四路，已按成片同一增益）。
对每个音效：单独把它按 at/gain 摆回去（换算到成片增益），A 计权（近似人耳对低频不敏感），
找它自己最响的 100 ms 窗口，和同一窗口里“其余所有声音”（原声 + 台词 + 配乐 + 别的音效）比：
  Δ = 音效 − 其余（dB）。Δ ≈ 0 是和底下一样响，−6 是明显听得到但不抢，−12 以下是垫在下面的细节。
用法：sfx_levels.py EDL [stems.npy]
"""
import json
import pathlib
import sys
import wave

import numpy as np
from scipy import signal

ROOT = pathlib.Path(__file__).resolve().parent.parent
SR, WIN, HOP = 48000, 4800, 480  # 100 ms 窗、10 ms 步


def read_wav(p):
    with wave.open(str(p)) as w:
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, 2).astype(np.float32) / 32767


def a_weight():
    f1, f2, f3, f4 = 20.598997, 107.65265, 737.86223, 12194.217
    p = [-2 * np.pi * f1] * 2 + [-2 * np.pi * f2, -2 * np.pi * f3] + [-2 * np.pi * f4] * 2
    z, pp, k = signal.bilinear_zpk([0, 0, 0, 0], p, 1.0, SR)
    sos = signal.zpk2sos(z, pp, k)
    _, h = signal.sosfreqz(sos, worN=[1000], fs=SR)
    sos[0, :3] /= abs(h[0])
    return sos


def main():
    edl = json.loads((ROOT / sys.argv[1]).read_text())
    stems = np.load(sys.argv[2] if len(sys.argv) > 2 else ROOT / pathlib.Path(edl["out"]).parent / "stems.npy")
    fx, dlg, mus, sfx = (x.mean(-1).astype(np.float64) for x in stems)
    n = len(sfx)
    events, raw = [], np.zeros(n)
    for e in edl["sfx"]:
        a = read_wav(ROOT / e["src"]).mean(-1) * 10 ** (e.get("gain_db", 0) / 20)
        st = int(round(e["at"] * SR))
        m = min(len(a), n - st)
        sig = np.zeros(n)
        sig[st:st + m] = a[:m]
        raw += sig
        events.append((e, st, st + m, sig))
    scale = float(np.dot(sfx, raw) / np.dot(raw, raw))  # 成片增益（0.84·k），从 stems 反推
    sos = a_weight()
    allA = signal.sosfilt(sos, fx + dlg + mus + sfx)
    print(f"成片增益 {20 * np.log10(scale):+.1f} dB；A 计权，100 ms 窗\n  秒      帧    音效            自己   其余     Δ   备注")
    for e, a, b, sig in events:
        sA = signal.sosfilt(sos, sig * scale)
        best, bi = -1.0, a
        for i in range(a, max(a + 1, b - WIN), HOP):
            r = np.mean(sA[i:i + WIN] ** 2)
            if r > best:
                best, bi = r, i
        other = np.mean((allA[bi:bi + WIN] - sA[bi:bi + WIN]) ** 2)
        Ls, Lo = 10 * np.log10(best + 1e-15), 10 * np.log10(other + 1e-15)
        name = pathlib.Path(e["src"]).stem
        print(f"  {e['at']:6.2f} {e.get('frame', ''):>6} {name:14s} {Ls:6.1f} {Lo:6.1f} {Ls - Lo:+6.1f}   {e.get('what', '')}")


if __name__ == "__main__":
    main()
