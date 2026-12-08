#!/usr/bin/env python3
"""按剪辑表出粗剪（24 fps）。用法: rough_cut.py docs/edl-v1.json

剪辑表字段：
  out     成片路径；size 成片尺寸，如 [1280, 720]
  shots   按顺序每镜一项：
            id、src、start（从源片第几秒开始）、speed（倍速）、frames（本镜帧数）、
            shake / impact（交给撮影的参数）、satsuei（false = 源片已经过撮影，跳过）、
            push [起始倍数, 结束倍数]（后期推拉镜，>1 是推近）、push_center [x, y]（0–1，默认画面中心）、
            push_ease（linear 匀速 / in 越推越快 / inout 两头缓）、
            flash_in [第 1 帧白度, 第 2 帧白度, …]（开头几帧闪白，0–1，用来卡拍点或藏接缝）、
            gain_db（本镜原声增益）或 level（本镜原声的目标电平 dBFS，自动算增益，限制在 −15～+6 dB）、
            mute（true = 不要本镜原声，比如台词改由 audio 里的跨镜音轨承担）
  audio   额外音轨（台词跨镜）：src、sync（跟哪一镜的画面对齐，要求该镜 speed=1 且 src 相同）、
            pre（提前几秒进）、post（拖后几秒）、gain_db
  subs    字幕：text、from [镜号, 镜内秒]、to [镜号, 镜内秒]
  music   配乐（可选）：src（从第 0 帧对齐、和成片等长的 WAV）、gain_db、
            duck [{from, to, db, fade}]：时间线秒；from 前 fade 秒开始压低 db，to 后 fade 秒恢复（台词处给人声让位）
  sfx     音效事件（可选）：每项 src（WAV）、at（时间线秒，或 [镜号, 镜内秒]）、gain_db
  overlay 叠加层（可选）：{"dir": 目录, "blur": 6}，每帧一张和成片同尺寸的 RGBA PNG，按全片帧号命名 f0000.png；没有文件的帧不叠。
            同名 m0000.png 是磨砂玻璃遮罩，它覆盖的地方先把画面模糊 blur 像素再叠（HUD 由 hud/capture.mjs 逐帧截出）

步骤：剪段 → 撮影（逐镜参数）→ 裁 16:9、缩放、叠 HUD、烧字幕、混音 → 成片。没改过的镜头跳过前两步。
加 --mix-only 只出混音（work/mix.wav）和电平表，不出视频，调音量时用；再加 --stems 把四路（原声/台词/配乐/音效）
按成片同一增益（限幅前）存成 work/stems.npy，scripts/sfx_levels.py 用它量每个音效比底下的声音响多少。
  fade_out 片尾淡出秒数（可选）：音效拖尾别在最后一帧被硬切。
"""
import hashlib, json, pathlib, subprocess, sys, wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
FF, FP = "/opt/homebrew/bin/ffmpeg", "/opt/homebrew/bin/ffprobe"
FPS, SR = 24, 48000
SPF = SR // FPS  # 每帧 2000 个采样
FONT = "/System/Library/Fonts/Hiragino Sans GB.ttc"


def size_of(p):
    out = subprocess.run([FP, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", str(p)],
                         capture_output=True, text=True, check=True).stdout.strip()
    w, h = out.split(",")[:2]
    return int(w), int(h)


def decode(p, w, h, vf=None):
    cmd = [FF, "-nostdin", "-loglevel", "error", "-i", str(p)]
    if vf:
        cmd += ["-vf", vf]
    raw = subprocess.run(cmd + ["-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)


def read_audio(p, t0, dur, speed=1.0):
    """从 t0 秒起读 dur 秒（输出时长），按 speed 倍速；不够的补静音。返回 (dur*SR, 2) float32。"""
    n = int(round(dur * SR))
    t0 = max(0.0, t0)
    cmd = [FF, "-nostdin", "-loglevel", "error", "-ss", f"{t0:.4f}", "-t", f"{dur * speed + 0.1:.4f}", "-i", str(p), "-vn", "-ac", "2", "-ar", str(SR)]
    if abs(speed - 1) > 1e-6:
        cmd += ["-af", f"atempo={speed}"]
    raw = subprocess.run(cmd + ["-f", "f32le", "-"], capture_output=True).stdout
    a = np.frombuffer(raw, np.float32).reshape(-1, 2) if raw else np.zeros((0, 2), np.float32)
    out = np.zeros((n, 2), np.float32)
    out[:min(n, len(a))] = a[:n]
    f = min(int(0.008 * SR), n // 2)  # 8 毫秒淡入淡出，防爆音
    ramp = np.linspace(0, 1, f, dtype=np.float32)[:, None]
    out[:f] *= ramp
    out[n - f:] *= ramp[::-1]
    return out


def write_wav(path, a):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(a, -1, 1) * 32767).astype(np.int16).tobytes())


def read_wav(path):
    with wave.open(str(path)) as w:
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, 2).astype(np.float32) / 32767


def src_start_frame(s):
    return int(round(s.get("start", 0) * FPS))


def pushed(fr, k, n, w, h, push, center, ease):
    """后期推拉：第 k/n 帧按倍数裁切再放大回原尺寸（亚像素，镜头移动顺滑）。"""
    t = k / max(1, n - 1)
    if ease == "in":
        t = t * t
    elif ease == "inout":
        t = t * t * (3 - 2 * t)
    z = push[0] + (push[1] - push[0]) * t
    if abs(z - 1) < 1e-4:
        return fr
    cw, ch = w / z, h / z
    cx = min(max(center[0] * w, cw / 2), w - cw / 2)
    cy = min(max(center[1] * h, ch / 2), h - ch / 2)
    img = Image.fromarray(fr).resize((w, h), Image.BICUBIC, box=(cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2))
    return np.asarray(img)


def make_segment(s, seg):
    """按 start/speed 取 frames 帧（原生分辨率），可加后期推拉；声音同样倍速。写 seg/<id>.mp4 和 seg/<id>.wav。"""
    src = ROOT / s["src"]
    w, h = size_of(src)
    fr = decode(src, w, h)
    s0, sp, n = src_start_frame(s), s.get("speed", 1.0), s["frames"]
    idx = [s0 + int(round(i * sp)) for i in range(n)]
    if idx[-1] >= len(fr):
        print(f"  ! {s['id']} 源片只有 {len(fr)} 帧，最后 {sum(i >= len(fr) for i in idx)} 帧用末帧补")
    a = read_audio(src, s0 / FPS, n / FPS, sp)
    write_wav(seg / f"{s['id']}.wav", a)
    p = subprocess.Popen([FF, "-nostdin", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(FPS),
                          "-i", "-", "-i", str(seg / f"{s['id']}.wav"), "-c:v", "libx264", "-crf", "12", "-preset", "medium", "-pix_fmt", "yuv420p",
                          "-c:a", "aac", "-b:a", "256k", "-shortest", str(seg / f"{s['id']}.mp4")], stdin=subprocess.PIPE)
    assert p.stdin
    push, center, ease = s.get("push"), s.get("push_center", [0.5, 0.5]), s.get("push_ease", "linear")
    flash = s.get("flash_in", [])
    for k, i in enumerate(idx):
        f = fr[min(i, len(fr) - 1)]
        if push:
            f = pushed(f, k, n, w, h, push, center, ease)
        if k < len(flash):
            f = (f.astype(np.float32) * (1 - flash[k]) + 255 * flash[k]).astype(np.uint8)
        p.stdin.write(np.ascontiguousarray(f).tobytes())
    p.stdin.close()
    p.wait()


def shot_key(s):
    src = ROOT / s["src"]
    parts = [json.dumps(s, sort_keys=True, ensure_ascii=False), str(src.stat().st_mtime_ns), str((ROOT / "scripts/satsuei.py").stat().st_mtime_ns)]
    return hashlib.sha1("|".join(parts).encode()).hexdigest()


def apply_overlay(img, g, ovdir, blur=6.0):
    """叠 HUD：f0000.png 是 HUD 层（RGBA，直通 alpha）；m0000.png 是磨砂玻璃的形状（看 alpha），
    先把玻璃后面的画面高斯模糊（等于网页里的 backdrop-filter），再按 alpha 叠 HUD。没有 f 图就原样返回。"""
    pf = ovdir / f"f{g:04d}.png"
    if not pf.exists():
        return img, False
    out = img.astype(np.float32)
    mf = ovdir / f"m{g:04d}.png"
    if blur > 0 and mf.exists():
        m = np.asarray(Image.open(mf).convert("RGBA"))[..., 3:4].astype(np.float32) / 255
        bl = np.asarray(Image.fromarray(img).filter(ImageFilter.GaussianBlur(blur))).astype(np.float32)
        out = out * (1 - m) + bl * m
    layer = np.asarray(Image.open(pf).convert("RGBA")).astype(np.float32) / 255
    assert layer.shape[:2] == img.shape[:2], f"{pf.name} 尺寸不对"
    al = layer[..., 3:4]
    out = out * (1 - al) + layer[..., :3] * 255 * al
    return (out + 0.5).astype(np.uint8), True


def sub_image(text, w, h):
    """字幕层（RGBA，整幅）：白字黑边，底部居中。"""
    size = round(h * 0.052)
    font = ImageFont.truetype(FONT, size, index=1)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    tw = d.textlength(text, font=font)
    d.text(((w - tw) / 2, h - size * 2.1), text, font=font, fill=(255, 255, 255, 255), stroke_width=max(2, size // 12), stroke_fill=(10, 10, 14, 255))
    return np.asarray(im).astype(np.float32) / 255


def main():
    edl_path = ROOT / sys.argv[1]
    edl = json.loads(edl_path.read_text())
    W, H = edl["size"]
    out = ROOT / edl["out"]
    work = out.parent
    seg, sat = work / "seg", work / "sat"
    seg.mkdir(parents=True, exist_ok=True)
    sat.mkdir(parents=True, exist_ok=True)
    shots = edl["shots"]
    by_id = {s["id"]: s for s in shots}
    at = 0
    for s in shots:
        s["_at"] = at
        at += s["frames"]
    total = at
    print(f"共 {len(shots)} 镜 {total} 帧 = {total / FPS:.2f} 秒")

    # 1–2. 剪段 + 撮影（没改过的跳过）
    batch, keys = [], {}
    for s in shots:
        # 只影响混音的参数不进缓存键，改音量不用重新剪段、撮影
        spec = {k: v for k, v in s.items() if not k.startswith("_") and k not in ("level", "gain_db", "mute")}
        key = shot_key(spec)
        kf = sat / f"{s['id']}.key"
        final = sat / f"{s['id']}.mp4"
        if kf.exists() and kf.read_text() == key and final.exists() and (seg / f"{s['id']}.wav").exists():
            continue
        print(f"  剪段 {s['id']}")
        make_segment(s, seg)
        keys[s["id"]] = key
        if s.get("satsuei", True):
            item = {"input": f"seg/{s['id']}.mp4", "output": f"sat/{s['id']}.mp4", "shake": s.get("shake", 0.35)}
            if s.get("impact"):
                item["impact"] = s["impact"]
            batch.append(item)
        else:
            final.write_bytes((seg / f"{s['id']}.mp4").read_bytes())
    if batch:
        bj = work / "satsuei-batch.json"
        bj.write_text(json.dumps(batch, ensure_ascii=False, indent=1))
        print(f"  撮影 {len(batch)} 镜 …")
        subprocess.run(["uv", "run", "--offline", "-q", "--with", "numpy", "--with", "pillow", "python", "-I", str(ROOT / "scripts/satsuei.py"),
                        "--batch", str(bj)], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    for sid, key in keys.items():
        (sat / f"{sid}.key").write_text(key)

    # 3a. 混音：四路分开算（原声 / 台词 / 配乐 / 音效），最后一起限幅
    n = total * SPF
    fx, dlg, mus, sfx = (np.zeros((n, 2), np.float32) for _ in range(4))
    for s in shots:
        a = read_wav(seg / f"{s['id']}.wav")
        rms = 20 * np.log10(np.sqrt(np.mean(a ** 2)) + 1e-9)
        gain = s.get("gain_db", 0.0)
        if "level" in s:
            gain = float(np.clip(s["level"] - rms, -15, 6))
        print(f"  {s['id']:4s} {s['_at'] / FPS:6.2f}–{(s['_at'] + s['frames']) / FPS:6.2f}s  {s['frames']:3d} 帧  源 {s['src']} @{s.get('start', 0)}s ×{s.get('speed', 1)}"
              f"  原声 {rms:5.1f} dBFS {'（静音）' if s.get('mute') else f'增益 {gain:+.1f} dB'}")
        if s.get("mute"):
            continue
        st = s["_at"] * SPF
        fx[st:st + len(a)] += 10 ** (gain / 20) * a[:n - st]
    for e in edl.get("audio", []):
        s = by_id[e["sync"]]
        assert abs(s.get("speed", 1) - 1) < 1e-6 and e["src"] == s["src"], "跨镜音轨只支持 1 倍速、同一源片"
        pre, post = e.get("pre", 0.0), e.get("post", 0.0)
        a = read_audio(ROOT / e["src"], src_start_frame(s) / FPS - pre, pre + s["frames"] / FPS + post)
        st = s["_at"] * SPF - int(round(pre * SR))
        m = min(len(a), n - st)
        dlg[st:st + m] += 10 ** (e.get("gain_db", 0) / 20) * a[:m]
        print(f"  跨镜音轨 {e['src']}：对齐 {e['sync']}，提前 {pre}s、拖后 {post}s")
    mu = edl.get("music")
    if mu:
        a = read_wav(ROOT / mu["src"])[:n]
        t = np.arange(n) / SR
        duck = np.zeros(n, np.float32)
        for d in mu.get("duck", []):
            fd = max(d.get("fade", 0.15), 1e-3)
            w = np.clip(np.minimum((t - (d["from"] - fd)) / fd, (d["to"] + fd - t) / fd), 0, 1)
            duck = np.minimum(duck, d["db"] * w)
        g = 10 ** ((mu.get("gain_db", 0.0) + duck) / 20)
        mus[:len(a)] = a * g[:len(a), None]
        print(f"  配乐 {mu['src']}：增益 {mu.get('gain_db', 0):+} dB，台词处压低 {[(d['from'], d['to'], d['db']) for d in mu.get('duck', [])]}")
    for e in edl.get("sfx", []):
        a = read_wav(ROOT / e["src"])
        t0 = e["at"] if isinstance(e["at"], (int, float)) else by_id[e["at"][0]]["_at"] / FPS + e["at"][1]
        st = int(round(t0 * SR))
        m = min(len(a), n - st)
        sfx[st:st + m] += 10 ** (e.get("gain_db", 0) / 20) * a[:m]
    if edl.get("sfx"):
        print(f"  音效 {len(edl['sfx'])} 个")
    mix = fx + dlg + mus + sfx
    fo = int(round(edl.get("fade_out", 0) * SR))
    if fo > 0:  # 片尾淡出
        mix[-fo:] *= np.linspace(1, 0, fo, dtype=np.float32)[:, None]
    ref = float(np.quantile(np.abs(mix), 0.999)) or 1.0
    k = 0.7 / ref
    final = 0.84 * np.tanh(mix * k)  # 粗糙的软限幅，峰值约 −1.5 dBFS，给 AAC 编码留余量

    def db(x):
        return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)
    lift = 20 * np.log10(0.84 * k)
    print(f"  各镜电平（dBFS RMS，已按限幅前的总增益 {lift:+.1f} dB 折算到成片）\n  镜头   原声   台词   配乐   音效   成片")
    for s in shots:
        a, b = s["_at"] * SPF, (s["_at"] + s["frames"]) * SPF
        row = [db(x[a:b]) + lift for x in (fx, dlg, mus, sfx)]
        print(f"  {s['id']:4s} " + " ".join(f"{v:6.1f}" if v > -90 else "     —" for v in row) + f" {db(final[a:b]):6.1f}")
    wav = work / "mix.wav"
    write_wav(wav, final)
    if "--stems" in sys.argv:
        np.save(work / "stems.npy", (0.84 * k * np.stack([fx, dlg, mus, sfx])).astype(np.float32))
        print("→", (work / "stems.npy").relative_to(ROOT))
    if "--mix-only" in sys.argv:
        print("→", wav.relative_to(ROOT))
        return

    # 3b. 画面：裁 16:9、缩放、烧字幕
    subs = []
    for sb in edl.get("subs", []):
        f0 = by_id[sb["from"][0]]["_at"] + int(round(sb["from"][1] * FPS))
        f1 = by_id[sb["to"][0]]["_at"] + int(round(sb["to"][1] * FPS))
        subs.append((f0, f1, sub_image(sb["text"], W, H)))
    ovdir = ROOT / edl["overlay"]["dir"] if edl.get("overlay") else None
    n_ov = 0
    p = subprocess.Popen([FF, "-nostdin", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                          "-i", "-", "-i", str(wav), "-c:v", "libx264", "-crf", "17", "-preset", "medium", "-pix_fmt", "yuv420p",
                          "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
    assert p.stdin
    for s in shots:
        src = sat / f"{s['id']}.mp4"
        sw, sh = size_of(src)
        if sw * 9 > sh * 16:
            crop = f"crop={round(sh * 16 / 9) // 2 * 2}:{sh}"
        else:
            crop = f"crop={sw}:{round(sw * 9 / 16) // 2 * 2}"
        fr = decode(src, W, H, f"{crop},scale={W}:{H}:flags=lanczos")
        for i in range(s["frames"]):
            img = fr[min(i, len(fr) - 1)]
            g = s["_at"] + i
            if ovdir:  # HUD 层在字幕下面
                img, hit = apply_overlay(img, g, ovdir, edl["overlay"].get("blur", 6.0))
                n_ov += hit
            for f0, f1, layer in subs:
                if f0 <= g < f1:
                    al = layer[..., 3:4]
                    img = (img.astype(np.float32) * (1 - al) + layer[..., :3] * 255 * al).astype(np.uint8)
            p.stdin.write(np.ascontiguousarray(img).tobytes())
    p.stdin.close()
    p.wait()
    if ovdir:
        print(f"  叠加层 {n_ov} 帧（{ovdir.relative_to(ROOT)}）")
    print("→", out.relative_to(ROOT))


if __name__ == "__main__":
    main()
