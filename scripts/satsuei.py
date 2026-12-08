#!/usr/bin/env python3
"""统一动画撮影。用 --help 查看单镜和批量用法。"""

import argparse
from dataclasses import dataclass
from fractions import Fraction
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import numpy as np
from PIL import Image, ImageFilter, ImageOps

FFMPEG = "/opt/homebrew/bin/ffmpeg"
FFPROBE = "/opt/homebrew/bin/ffprobe"
STILLS = {".png", ".jpg", ".jpeg"}
MOVIES = {".mov", ".mp4"}
HALL = dict(
    grade=0.45,
    haze=0.20,
    texture=0.30,
    grain=0.25,
    aberration=0.30,
    vignette=0.24,
    diffusion=0.36,
    shake=0.35,
)
LABELS = dict(
    grade="高光曲线及轻冷调",
    haze="缓慢漂移的冷白雾",
    texture="静态绘画颗粒",
    grain="逐帧亮度颗粒",
    aberration="径向色差",
    vignette="边缘暗角",
    diffusion="高光柔光",
    shake="手持平移、微旋转和冲击（仅视频）",
)
SEED = 31


def rgb8(array):
    return Image.fromarray(np.clip(array + 0.5, 0, 255).astype(np.uint8))


def fractal(size, cells, rng):
    """不同尺度的平滑随机场，振幅逐层减半。"""
    w, h = size
    field = np.zeros((h, w), np.float32)
    for octave in range(3):
        step = max(1, cells / 2**octave)
        grid = rng.uniform(-1, 1, (max(2, math.ceil(h / step)), max(2, math.ceil(w / step))))
        layer = Image.fromarray(grid.astype(np.float32)).resize(size, Image.Resampling.BICUBIC)
        field += np.asarray(layer) * (0.5**octave)
    return field / 1.75


class RadialShift:
    """预计算反向采样位置，钳制在图内，避免边缘补黑。"""

    def __init__(self, x, y, offset):
        h, w = y.size, x.size
        radius2 = (x * x + y * y) / 2
        px = np.clip(np.arange(w, dtype=np.float32) + offset * x * radius2, 0, w - 1)
        py = np.clip(np.arange(h, dtype=np.float32)[:, None] + offset * y * radius2, 0, h - 1)
        ix, iy = px.astype(np.int32), py.astype(np.int32)
        self.dx, self.dy = px - ix.astype(np.float32), py - iy.astype(np.float32)
        self.left = iy * w + ix
        self.right = iy * w + np.minimum(ix + 1, w - 1)
        next_row = (np.minimum(iy + 1, h - 1) - iy) * w
        self.bottom_left, self.bottom_right = self.left + next_row, self.right + next_row

    def sample(self, plane):
        src = plane.ravel()
        top = src[self.left] * (1 - self.dx) + src[self.right] * self.dx
        bottom = src[self.bottom_left] * (1 - self.dx) + src[self.bottom_right] * self.dx
        return top + (bottom - top) * self.dy


class Satsuei:
    def __init__(self, size, strengths, seed=SEED, impacts=()):
        self.size, self.s, self.impacts = size, strengths, impacts
        w, h = size
        scale = min(w, h) / 768
        haze_rng, texture_rng, self.grain_rng, motion_rng = (
            np.random.default_rng(s) for s in np.random.SeedSequence(seed).spawn(4)
        )
        self.phases = motion_rng.uniform(0, 2 * math.pi, (3, 4))
        self.grain_amp = strengths["grain"] * 4
        x = np.linspace(-1, 1, w, dtype=np.float32)[None, :]
        y = np.linspace(-1, 1, h, dtype=np.float32)[:, None]
        if strengths["grade"]:
            u = np.arange(256, dtype=np.float32) / 255
            lift = u**2 * (1 - u) * 88
            self.lut = np.stack(
                [
                    np.arange(256) + strengths["grade"] * (lift + tint * u * (1 - u))
                    for tint in (-7, 1, 9)
                ],
                axis=1,
            ).astype(np.float32)
        if strengths["haze"]:
            # Drift a small field with an overscan margin, then enlarge the continuous crop.
            self.fog_size = (max(2, w // 8), max(2, h // 8))
            fw, fh = self.fog_size
            self.fog = Image.fromarray(fractal((fw + 32, fh + 32), max(6, fh * 0.36), haze_rng))
            self.altitude = 0.50 - y * 0.35
        if strengths["texture"]:
            self.texture = fractal(size, max(3, scale * 8), texture_rng) * strengths["texture"] * 9
        if strengths["aberration"]:
            offset = strengths["aberration"] * scale * 1.75
            self.red, self.blue = RadialShift(x, y, offset), RadialShift(x, y, -offset)
        if strengths["vignette"]:
            self.falloff = 1 - strengths["vignette"] * 0.18 * ((x * x + y * y) / 2) ** 1.6
        self.blur_radius = max(1, min(w, h) * 0.022 / 4)

    def camera(self, t):
        # Each axis has independent, incommensurate drift and wiggle frequencies.
        rates = np.array([[0.33, 0.58, 2.1, 3.7], [0.26, 0.47, 2.8, 4.1], [0.29, 0.51, 1.9, 3.3]])
        motion = np.sin(t * 2 * math.pi * rates + self.phases) @ [0.15, 0.09, 0.06, 0.035]
        for i, start in enumerate(self.impacts):
            age = t - start
            if 0 <= age < 1.25:
                kick = math.exp(-7 * age) * np.cos(age * np.array([28, 35, 24]))
                motion += kick * [(-1) ** i * 1.5, -0.95, (-1) ** i * 0.78]
        w, h = self.size
        strength = self.s["shake"]
        # Bounded displacement and a constant shot-wide crop, even for overlapping hits.
        travel = min(w, h) * 0.040 * strength
        max_angle = math.radians(1.05) * strength
        dx, dy, tilt = np.tanh(motion)
        angle = tilt * max_angle
        zoom = max(1 + (2 * travel + h * max_angle) / w, 1 + (2 * travel + w * max_angle) / h)
        a, b = math.cos(angle) / zoom, math.sin(angle) / zoom
        return (
            a,
            b,
            w / 2 + travel * dx / zoom - a * w / 2 - b * h / 2,
            -b,
            a,
            h / 2 + travel * dy / zoom + b * w / 2 - a * h / 2,
        )

    def frame(self, image, t=0.0, video=False):
        s = self.s
        if any(s[k] for k in HALL if k != "shake"):
            pixels = np.asarray(image)
            if s["grade"]:
                arr = self.lut[pixels, np.arange(3)]
            else:
                arr = pixels.astype(np.float32)
            if s["haze"]:
                fw, fh = self.fog_size
                ox, oy = 16 + 14 * math.sin(t * 0.12), 16 + 13 * math.sin(t * 0.083)
                fog = np.asarray(
                    self.fog.resize(
                        self.size, Image.Resampling.BILINEAR, box=(ox, oy, ox + fw, oy + fh)
                    )
                )
                luma = arr[..., 0] * 0.2126 + arr[..., 1] * 0.7152 + arr[..., 2] * 0.0722
                alpha = s["haze"] * 0.085 * self.altitude * (0.35 + luma / 255) * (0.8 + fog * 0.6)
                arr += (np.array([232, 241, 252], np.float32) - arr) * alpha[..., None]
            if s["texture"]:
                arr += self.texture[..., None]
            if s["grain"]:
                noise = self.grain_rng.standard_normal(arr.shape[:2], dtype=np.float32)
                arr += (noise * self.grain_amp)[..., None]
            if s["aberration"]:
                arr[..., 0] = self.red.sample(arr[..., 0])
                arr[..., 2] = self.blue.sample(arr[..., 2])
            if s["vignette"]:
                arr *= self.falloff[..., None]
            image = rgb8(arr)
            if s["diffusion"]:
                # Threshold before downsampling so thin bright lines also feed the halo.
                mask = image.convert("L").point([max(0, min(255, (i - 174) * 4)) for i in range(256)])
                highlights = Image.composite(image, Image.new("RGB", self.size), mask)
                small = tuple(max(1, n // 4) for n in self.size)
                halo = (
                    highlights.resize(small, Image.Resampling.BOX)
                    .filter(ImageFilter.GaussianBlur(self.blur_radius))
                    .resize(self.size, Image.Resampling.BILINEAR)
                )
                arr = np.asarray(image, dtype=np.float32)
                image = rgb8(arr + (255 - arr) * np.asarray(halo) * (s["diffusion"] * 0.34 / 255))
        if video and s["shake"]:
            image = image.transform(
                self.size, Image.Transform.AFFINE, self.camera(t), Image.Resampling.BICUBIC
            )
        return image


def still(source, target, options):
    with Image.open(source) as im:
        im = ImageOps.exif_transpose(im)
        rgb = im.convert("RGB")
        result = Satsuei(rgb.size, options.effects, options.seed).frame(rgb)
        if target.suffix.lower() == ".png" and ("A" in im.getbands() or "transparency" in im.info):
            result.putalpha(im.convert("RGBA").getchannel("A"))
        result.save(target, quality=96, icc_profile=im.info.get("icc_profile"))


def movie(source, target, options):
    info = json.loads(
        subprocess.check_output(
            [
                FFPROBE,
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_streams",
                "-show_frames",
                "-show_entries",
                "stream:stream_side_data=rotation:frame=best_effort_timestamp,duration",
                "-of",
                "json",
                str(source),
            ]
        )
    )
    if not info["streams"] or not info.get("frames"):
        raise ValueError(f"没有可解码的视频帧：{source}")
    stream = info["streams"][0]
    size = (stream["width"], stream["height"])
    timebase = Fraction(stream["time_base"])
    points = [int(f["best_effort_timestamp"]) for f in info["frames"]]
    gaps = [b - a for a, b in zip(points, points[1:])]
    if any(g <= 0 for g in gaps):
        raise ValueError("视频显示时间戳必须递增")
    last_hold = int(info["frames"][-1].get("duration", 0))
    if last_hold <= 0:
        last_hold = (
            gaps[-1] if gaps else max(1, round(1 / (timebase * Fraction(stream["avg_frame_rate"]))))
        )
    fps = 1 / (timebase * last_hold)
    if options.codec == "h264" and any(n % 2 for n in size):
        raise ValueError("H.264 yuv420p 需要偶数宽高")
    if options.codec == "prores" and target.suffix.lower() != ".mov":
        raise ValueError("ProRes 请使用 .mov 输出")
    encoding = (
        ["-c:v", "libx264", "-crf", str(options.crf), "-preset", "fast", "-pix_fmt", "yuv420p"]
        if options.codec == "h264"
        else ["-c:v", "prores_ks", "-profile:v", "3", "-pix_fmt", "yuv422p10le"]
    )
    base = [FFMPEG, "-nostdin", "-v", "error"]
    decode = base + [
        "-noautorotate",
        "-i",
        str(source),
        "-map",
        "0:v:0",
        "-fps_mode",
        "passthrough",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "pipe:1",
    ]
    rotation = next((d["rotation"] for d in stream.get("side_data_list", []) if "rotation" in d), 0)
    raw_input = [
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-video_size",
        "%dx%d" % size,
        "-framerate",
        str(fps),
        "-noautorotate",
        "-display_rotation",
        str(rotation),
    ]
    # The raw pipe has no timestamps. Restore the source clock, including audio preroll.
    with tempfile.NamedTemporaryFile(mode="w", suffix=".pts") as mapping:
        filters = []
        timing = []
        if any(g != last_hold for g in gaps):
            for i, pts in enumerate(points):
                mapping.write(f"{i} {pts} {timebase.numerator}/{timebase.denominator}\n")
            mapping.flush()
            filters.append(f"fsync=file='{mapping.name}'")
            timing += [
                "-enc_time_base",
                str(timebase),
                "-bsf:v",
                f"setts=pts=PTS:dts=DTS:duration={last_hold}",
            ]
        elif points[0]:
            filters += [f"settb={timebase}", f"setpts=PTS+{points[0]}"]
            timing += ["-enc_time_base", str(timebase)]
        sar = stream.get("sample_aspect_ratio", "1:1")
        if sar not in ("N/A", "0:1", "1:1"):
            filters.append("setsar=" + sar.replace(":", "/"))
        matrix = stream.get("color_space")
        if matrix in ("bt709", "smpte170m", "bt470bg", "bt2020nc"):
            filters.append("scale=out_color_matrix=" + matrix)
            encoding += ["-colorspace", matrix]
        for key, flag in (("color_primaries", "-color_primaries"), ("color_transfer", "-color_trc")):
            if stream.get(key) not in (None, "unknown", "unspecified"):
                encoding += [flag, stream[key]]
        encode = base + [
            "-y",
            "-copyts",
            *raw_input,
            "-i",
            "pipe:0",
            "-i",
            str(source),
            "-map",
            "0:v:0",
            "-map",
            "1:a?",
        ]
        if filters:
            encode += ["-vf", ",".join(filters)]
        encode += ["-fps_mode", "passthrough", *timing, *encoding, "-c:a", "copy", str(target)]
        pipeline = Satsuei(size, options.effects, options.seed, options.impact)
        times = [(pts - points[0]) * float(timebase) for pts in points]
        return stream_frames(decode, encode, pipeline, times)


def stream_frames(decode, encode, pipeline, times):
    size = pipeline.size
    frame_bytes = size[0] * size[1] * 3
    count = 0
    with subprocess.Popen(decode, stdout=subprocess.PIPE) as reader:
        try:
            with subprocess.Popen(encode, stdin=subprocess.PIPE) as writer:
                try:
                    while raw := reader.stdout.read(frame_bytes):
                        if len(raw) != frame_bytes or count >= len(times):
                            raise ValueError("不完整的 RGB 帧")
                        im = Image.frombytes("RGB", size, raw)
                        writer.stdin.write(pipeline.frame(im, times[count], video=True).tobytes())
                        count += 1
                    if reader.wait() or count != len(times):
                        raise ValueError("视频解码失败")
                finally:
                    writer.stdin.close()
                if writer.wait():
                    raise ValueError("视频编码失败（请检查音轨与容器是否兼容）")
        finally:
            reader.stdout.close()
            if reader.poll() is None:
                reader.kill()
    return count


@dataclass
class Options:
    effects: dict
    seed: int
    impact: list
    codec: str
    crf: int


def settings(values):
    values = values.copy()
    preset = values.pop("preset", "hall")
    if preset not in ("hall", "off"):
        raise ValueError("preset 仅支持 hall/off")
    effects = {k: float(values.pop(k, v if preset == "hall" else 0)) for k, v in HALL.items()}
    if not all(0 <= v <= 1 for v in effects.values()):
        raise ValueError("效果强度应在 0 到 1 之间")
    impact = values.pop("impact", [])
    if isinstance(impact, str):
        impact = impact.split(",")
    if isinstance(impact, (int, float)):
        impact = [impact]
    impact = sorted(map(float, impact))
    if not all(math.isfinite(t) and t >= 0 for t in impact):
        raise ValueError("冲击时间应为非负有限秒数")
    seed, codec, crf = values.pop("seed", SEED), values.pop("codec", "h264"), values.pop("crf", 14)
    if not isinstance(seed, int) or seed < 0 or codec not in ("h264", "prores"):
        raise ValueError("seed 应为非负整数，codec 应为 h264/prores")
    if not isinstance(crf, int) or not 0 <= crf <= 51:
        raise ValueError("crf 应为 0 到 51 的整数")
    if values:
        raise ValueError(f"未知参数：{', '.join(values)}")
    return Options(effects, seed, impact, codec, crf)


def process(source, target, options):
    start = time.perf_counter()
    kind = source.suffix.lower()
    formats = STILLS if kind in STILLS else MOVIES if kind in MOVIES else set()
    if target.suffix.lower() not in formats or source.resolve() == target.resolve():
        raise ValueError(f"需要不同路径的同类输入输出：{source} → {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent, suffix=target.suffix, delete=False) as f:
        temp = Path(f.name)
    try:
        frames = movie(source, temp, options) if kind in MOVIES else still(source, temp, options)
        os.replace(temp, target)
    finally:
        temp.unlink(missing_ok=True)
    print(f"{target}  {frames or 1} 帧  {time.perf_counter() - start:.2f} s", flush=True)


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="批量 JSON 示例（路径相对 JSON 所在目录，每镜参数覆盖命令行）：\n"
        '  [{"input":"C1.mov","output":"out/C1.mov","shake":0.5,"impact":[0.3,1.1]}]',
    )
    parser.add_argument("input", nargs="?", type=Path)
    parser.add_argument("output", nargs="?", type=Path)
    parser.add_argument("--batch", type=Path, help="读取镜头列表，也可用含 shots 列表的对象")
    parser.add_argument("--preset", choices=["hall", "off"], help="默认 hall；off 全部关闭")
    for key, value in HALL.items():
        parser.add_argument("--" + key, type=float, help=f"{LABELS[key]}，0–1，hall 默认 {value}")
    parser.add_argument("--impact", help="冲击时间（秒），逗号分隔，默认无")
    parser.add_argument("--seed", type=int, help=f"固定随机种子，默认 {SEED}")
    parser.add_argument(
        "--codec", choices=["h264", "prores"], help="默认 h264；ProRes 422 HQ 需输出 MOV"
    )
    parser.add_argument("--crf", type=int, help="H.264 质量参数，默认 14")
    args = vars(parser.parse_args())
    source, target, batch = (args.pop(k) for k in ("input", "output", "batch"))
    defaults = {k: v for k, v in args.items() if v is not None}
    if batch:
        if source or target:
            parser.error("--batch 不接受位置参数")
        records = json.loads(batch.read_text(encoding="utf-8"))
        if isinstance(records, dict):
            records = records["shots"]
        if not isinstance(records, list) or not records:
            raise ValueError("批量模式需要非空镜头列表")
        for row in records:
            row = dict(row)
            src, dst = batch.parent / row.pop("input"), batch.parent / row.pop("output")
            process(src, dst, settings({**defaults, **row.pop("overrides", {}), **row}))
    elif source and target:
        process(source, target, settings(defaults))
    else:
        parser.error("请提供 输入 输出，或 --batch shots.json")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, KeyError, subprocess.CalledProcessError) as exc:
        sys.exit(f"撮影失败：{exc}")
