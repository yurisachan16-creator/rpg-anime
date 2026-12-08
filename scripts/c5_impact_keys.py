#!/usr/bin/env python3
"""打击镜头的定格原画（NovelAI）。C5 v2：K1 起跳举剑、K2 撞击闪光、K3 剑被弹开（也是弹飞视频的首帧）；
C1：C1K1 巨像举爪（预备）；C9：C9K1 巨爪下压低蓄力、C9K3 上撩收势（也是视频首帧）。
每张 2 个种子，带参考图每张约 5 点。用法：scripts/c5_impact_keys.py [K1 K2 K3 C1K1 C9K1 C9K3]"""
import pathlib, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from keyframes_v31 import BASE, HALL, UC, RINNE, BOSS, REF_RINNE, REF_BOSS  # noqa: E402

P = ROOT / "prompts/nai/c5v2"
P.mkdir(parents=True, exist_ok=True)
UC2 = UC + ", glowing eyes, red eyes, face on the colossus, mouth on the colossus, brick wall, bricks"
COLOSSUS = ("the giant faceless obsidian colossus, smooth eyeless blank stone head, broad angular charcoal black stone body, "
            "a glowing pure white rhombus core in its chest")

KEYS = {
    # K1 第一版（种子 1208511/12）巨像画成了人大小、背景砖墙，弃用；第二版让巨像胸口占满左侧并冲出画框
    "K1": dict(cx=0.66, cy=0.38, seeds=(1208513, 1208514),
               char=RINNE + ", midair, jumping, raising sword overhead with both hands, arched back, intense eyes, gritted teeth, cape flapping, from below",
               prompt=f"medium shot, low angle, from below, she leaps high in the air toward the left, raising a black straight sword high over her head with both hands, "
                      f"body arched back like a drawn bow, about to strike, crimson cape flaring, speed lines, the enormous black angular stone chest of the giant colossus "
                      f"fills the left third of the frame and extends out of frame at the top, its glowing pure white rhombus core near the left edge, {HALL}"),
    "K2": dict(cx=0.70, cy=0.45, seeds=(1208521, 1208522),
               char=RINNE + ", gritted teeth, wide eyes, both hands on sword hilt, hair blowing, cape blowing, from side",
               prompt=f"close-up, dutch angle, impact, the black straight sword slams into the black angular stone shell right beside a glowing pure white rhombus core, "
                      f"huge starburst of orange sparks and a blinding white flash at the point of impact, shockwave ring, impact lines, speed lines, "
                      f"she is in the right foreground, {HALL}"),
    "K3": dict(cx=0.68, cy=0.45, seeds=(1208531, 1208532),
               char=RINNE + ", knocked back, airborne, sword arm flung back, shocked, wide eyes, gritted teeth, cape whipping",
               prompt=f"medium shot, the black straight sword bounces off the unscathed black stone shell of {COLOSSUS} on the left, the white core still intact, "
                      f"she is knocked backward off her feet toward the right, her sword arm flung wide behind her, body twisted, scattering orange sparks, motion lines, {HALL}"),
    # ---- C1 巨爪砸地：预备（举爪）；撞击用原 C1 关键画面 ----
    "C1K1": dict(name="imp-C1K1", ref=REF_BOSS, cx=0.5, cy=0.5, seeds=(1208111, 1208112),
                 char=BOSS + ", raising one huge claw high overhead, crouching, menacing",
                 prompt=f"no humans, wide shot, low angle, {COLOSSUS} crouches in the middle of the hall and raises its huge black claw "
                        f"high above its head, about to slam it down onto the cracked stone floor, dust swirling around its feet, {HALL}"),
    # ---- C9 上撩一斩：预备（巨爪下压低蓄力）；出剑用原 C9 关键画面；收势 K3 ----
    "C9K1": dict(name="imp-C9K1", cx=0.5, cy=0.62, seeds=(1208911, 1208912),
                 char=RINNE + ", crouching very low, twisting body, sword held low behind her, about to swing upward, intense eyes, gritted teeth, cape whipping, from below",
                 prompt=f"low angle, medium shot, a giant black stone claw presses down from the top of the frame casting a deep shadow over her, "
                        f"she crouches very low beneath it, the long pure white light blade of her sword held low behind her, ready to swing upward, {HALL}"),
    "C9K3": dict(name="imp-C9K3", cx=0.5, cy=0.5, seeds=(1208931, 1208932),
                 char=RINNE + ", follow-through pose, sword raised high overhead after an upward slash, arched back, intense eyes, cape whipping, from below",
                 prompt=f"low angle, medium shot, she has just swung her pure white light blade upward, the sword raised high above her head, "
                        f"a huge glowing white crescent arc trail sweeping up through the frame, the giant black stone claw above her cut through "
                        f"by the arc and breaking apart, white light particles, {HALL}"),
}


def main():
    want = sys.argv[1:] or list(KEYS)
    (P / "uc.txt").write_text(UC2)
    for k in want:
        s = KEYS[k]
        pf = P / f"{k}.txt"
        pf.write_text(BASE + ", " + s["prompt"])
        for seed in s["seeds"]:
            cmd = ["uv", "run", "-q", "--with", "pillow", "python", "-I", "scripts/nai_gen.py", "gen", "--name", s.get("name", f"c5v2-{k}"),
                   "--prompt-file", str(pf), "--char", s["char"], "--cx", str(s["cx"]), "--cy", str(s["cy"]),
                   "--uc-file", str(P / "uc.txt"), "--w", "1344", "--h", "768", "--seed", str(seed),
                   "--model", "nai-diffusion-5-full", "--reserve", "8000", "--ref", s.get("ref", REF_RINNE), "--ref-type", "character"]
            r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
            out = (r.stdout or r.stderr).strip().splitlines()
            print(k, seed, out[-1] if out else "?", flush=True)
            if r.returncode:
                sys.exit(1)


if __name__ == "__main__":
    main()
