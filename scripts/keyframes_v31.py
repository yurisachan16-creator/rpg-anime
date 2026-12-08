#!/usr/bin/env python3
"""《零级斩杀》分镜 v3.1 关键画面（NovelAI）。用法：keyframes_v31.py [镜号...]，默认全部；每镜 2 个种子。
带参考图的镜每张约 5 点；C6 不带参考，不扣点。"""
import json, pathlib, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
P = ROOT / "prompts/nai/kf"
P.mkdir(parents=True, exist_ok=True)
REF_RINNE = "assets/nai/ref-rinne-A-front.png"
REF_BOSS = "assets/nai/settei-boss-1-s1207201.png"

BASE = ("anime screenshot, tv anime, cinematic composition, dramatic lighting, anime coloring, flat color, cel shading, "
        "two-tone shading, clean thin lineart, simple shading, depth of field, very aesthetic, best quality")
HALL = "vast grey-white stone hall, tall square stone pillars, cracked stone floor, cold white light from above, floating dust"
UC = ("nsfw, lowres, worst quality, bad quality, jpeg artifacts, watermark, signature, logo, text, realistic, photorealistic, "
      "3d, cgi, painterly, thick painting, soft shading, detailed shading, multiple views, character sheet, reference sheet, "
      "white background, simple background, extra arms, extra hands, bad hands, fused fingers, missing fingers, chibi, loli, "
      "child, cleavage, ui, health bar, hud, speech bubble, letterboxed")
RINNE = ("1girl, silver-gray hair, short hair, single long sidelock, steel blue eyes, charcoal black high-collar combat jacket, "
         "crimson short cape over left shoulder, white bracers, black shorts, black thigh-high boots")
BOSS = ("giant faceless obsidian stone colossus, charcoal black angular body, no face, huge black claws, "
        "glowing pure white rhombus core in chest")

SHOTS = {
    "C1": dict(ref=REF_BOSS, char=BOSS, prompt=f"no humans, wide shot, low angle, the colossus slamming its huge black claw into the stone floor, shockwave, debris and dust exploding outward, cracks spreading across the floor, impact, motion blur, {HALL}"),
    "C2": dict(ref=REF_RINNE, char=RINNE + ", kneeling on one knee, panting, sweat, looking up sharply, intense eyes", prompt=f"medium close-up, she grips a black straight sword planted in the cracked floor, debris, {HALL}"),
    "C3": dict(ref=REF_BOSS, char=BOSS, prompt=f"no humans, pov, from below, worm's-eye view, through thick dust haze the colossus looms over the viewer, foreground a large fallen tower shield lying on the cracked floor and a fallen wooden magic staff beside it, foreground blur, {HALL}"),
    "C4": dict(ref=REF_RINNE, char=RINNE + ", hand focus", prompt="close-up, her left hand raised in front of her chest, fingers slightly trembling, about to swipe down in the air, a black sword blade blurred in the foreground, faint white light particles flowing toward the blade, charcoal black sleeve, white bracer, dim stone hall background, depth of field"),
    "C5": dict(ref=REF_RINNE, char=RINNE + ", slashing, knocked back, cape flapping", prompt=f"medium shot, dynamic angle, she slashes a black sword glowing with white light into the black stone chest of a giant colossus, sparks bursting at the point of impact, recoil, motion lines, {HALL}"),
    "C6": dict(ref=None, char="", prompt="pov hands, from above, looking down at a hand holding a black straight sword, simple black cross guard, white bracer on the wrist, deep cracks along the blade leaking faint white light, glowing cracks, cracked stone floor background, dust, depth of field"),
    "C7": dict(ref=REF_RINNE, char=RINNE + ", face focus, furrowed brows, mouth slightly open, sweat", prompt="extreme close-up, she leans back against a cracked stone pillar, tiny glowing light particles at the corner of her mouth, looking up sharply from below, determined, cold white rim light, dim background"),
    "C8": dict(ref=REF_RINNE, char=RINNE + ", hair blowing, cape blowing", prompt=f"medium close-up, dynamic, she pulls her left hand down hard in the air, intense white light surging along the black sword's spine, a pure white straight light blade shooting out from the broken blade, light rays, {HALL}"),
    "C9": dict(ref=REF_RINNE, char=RINNE + ", crouching low, lunging forward, dynamic pose", prompt=f"low angle, medium shot, a giant black stone claw looms overhead at the top of the frame casting a shadow, she swings a white light blade upward in a bright arc, white light trail, motion blur, {HALL}"),
    "C10": dict(ref=REF_BOSS, char=BOSS, prompt=f"no humans, wide shot, a diagonal white slash line cuts through the colossus, its body and white core splitting in half, dissolving into countless glowing light particles, light burst, {HALL}"),
    "C11": dict(ref=REF_RINNE, char=RINNE + ", kneeling on one knee, exhausted, satisfied smile, sweat, messy hair, looking up", prompt=f"close-up, she leans on a broken dark sword, countless glowing light particles falling around her, soft white light, {HALL}, depth of field"),
}


def main():
    want = sys.argv[1:] or list(SHOTS)
    (P / "uc.txt").write_text(UC)
    json.dump(SHOTS, open(P / "shots.json", "w"), ensure_ascii=False, indent=1)
    for i, k in enumerate(SHOTS):
        if k not in want:
            continue
        s = SHOTS[k]
        pf = P / f"{k}.txt"
        pf.write_text(BASE + ", " + s["prompt"])
        for j in (1, 2):
            seed = 1207400 + (i + 1) * 10 + j
            cmd = ["uv", "run", "-q", "--with", "pillow", "python", "-I", "scripts/nai_gen.py", "gen", "--name", f"kf31-{k}",
                   "--prompt-file", str(pf), "--char", s["char"], "--uc-file", str(P / "uc.txt"), "--w", "1344", "--h", "768",
                   "--seed", str(seed), "--model", "nai-diffusion-5-full", "--reserve", "8000"]
            if s["ref"]:
                cmd += ["--ref", s["ref"], "--ref-type", "character"]
            r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
            print(k, seed, (r.stdout or r.stderr).strip().splitlines()[-1] if (r.stdout or r.stderr) else "?", flush=True)
            if r.returncode:
                sys.exit(1)


if __name__ == "__main__":
    main()
