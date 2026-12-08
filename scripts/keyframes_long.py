#!/usr/bin/env python3
"""《零级斩杀》长版分镜 v2（docs/long-script-v2.md）关键画面（NovelAI）。每镜 2 个种子，1344×768。
用法：keyframes_long.py --free        只跑不带参考图的镜（0 点）
      keyframes_long.py --paid        只跑带参考图的镜（每张约 5 点）
      keyframes_long.py L04 X1 ...    指定镜号
      keyframes_long.py --plan        只写提示词文件、打印清单，不出图
      另可加 --try n（第 n 轮种子）、--reserve N（余额低于 N 就停）
带参考图的镜扣点，跑之前必须问过用户。"""
import json, pathlib, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
P = ROOT / "prompts/nai/kf-long"
REF_RINNE = "assets/nai/ref-rinne-A-front.png"
REF_NEWBIE = "assets/nai/ref-rinne-newbie-A-front.png"
REF_ACHE = "assets/nai/ref-ache-A-front.png"
REF_MAHIRO = "assets/nai/ref-mahiro-A-front.png"
REF_BOSS = "assets/nai/settei-boss-1-s1207201.png"

BASE = ("anime screenshot, tv anime, cinematic composition, dramatic lighting, anime coloring, flat color, cel shading, "
        "two-tone shading, clean thin lineart, simple shading, depth of field, very aesthetic, best quality")
UC = ("nsfw, lowres, worst quality, bad quality, jpeg artifacts, watermark, signature, logo, text, realistic, photorealistic, "
      "3d, cgi, painterly, thick painting, soft shading, detailed shading, multiple views, character sheet, reference sheet, "
      "white background, simple background, extra arms, extra hands, bad hands, fused fingers, missing fingers, chibi, loli, "
      "child, cleavage, ui, health bar, hud, speech bubble, letterboxed, kite shield, heater shield, hexagonal shield, "
      "pointed shield")

# 场景（Boss 房沿用样片的冷白柱厅）
HALL = "vast grey-white stone hall, tall square stone pillars, cracked stone floor, cold white light from above, floating dust"
DOOR = ("top floor of a white stone tower, wide stone landing in front of a gigantic white stone double door, a thin vertical seam "
        "of cold white light between the two doors, stone stairs descending behind, cold blue night light")
TOWER = ("night, a colossal white stone tower piercing through the clouds, a small cold white light at the very top, clouds "
         "flowing around the tower, moonlight, distant mountains")
VILLAGE = ("sunny beginner village, green meadow, wooden fences, a wooden windmill, small timber cottages with red roofs, "
           "dirt path, blue sky, white clouds, bright daylight")

# 人物（设定：凛音样片定稿；阿彻 A、真寻 A、新手版凛音 A 是 12-08 用户选的）
RINNE = ("1girl, silver-gray hair, short hair, single long sidelock, steel blue eyes, charcoal black high-collar combat jacket, "
         "crimson short cape over left shoulder, white bracers, black shorts, black thigh-high boots")
NEWBIE = ("1girl, silver-gray hair, short hair, single long sidelock, steel blue eyes, plain beige linen tunic, brown leather belt, "
          "brown shorts, black knee socks, brown ankle boots")
ACHE = ("1boy, tall muscular young man, short spiky dark brown hair, brown eyes, grey steel plate armor, large pauldrons, "
        "navy blue tabard, steel greaves")
MAHIRO = ("1girl, black bob cut hair, round glasses, dark green hooded robe, cream inner tunic, "
          "brown leather belt with small pouches")
BOSS = ("giant faceless obsidian stone colossus, charcoal black angular body, no face, huge black claws, "
        "glowing pure white rhombus core in chest")
SHIELD = "large rectangular tower shield of grey weathered wooden planks"
STAFF = "tall gnarled brown wooden staff"
SLIME = "small round translucent light blue jelly slime with two black oval eyes"


def S(prompt, char="", ref=None, chars=()):
    """chars：额外的 (提示词, x, y)，最多两个；有 chars 时主角色位置用 cx/cy。"""
    return dict(prompt=prompt, char=char, ref=ref, chars=list(chars))


SHOTS = {
    # S0 冷开场
    "L01": S(f"medium shot, a {SLIME} has just bumped into her chest, she is falling backward onto the grass, "
             f"holding a wooden practice sword, comedic, {VILLAGE}", NEWBIE + ", surprised, falling backward, mouth open", REF_NEWBIE,
             chars=[(SLIME + ", bouncing off her chest", 0.3, 0.5)]),
    # S1 立赌局
    "L02": S(f"no humans, scenery, extreme wide shot, low angle, {TOWER}"),
    "L03": S(f"full shot, from behind, three adventurers standing side by side facing a gigantic white stone double door, {DOOR}",
             chars=[(ACHE + f", from behind, carrying a {SHIELD} on his shoulder", 0.25, 0.55),
                    (RINNE + ", from behind", 0.5, 0.55),
                    (MAHIRO + f", from behind, holding a {STAFF}", 0.75, 0.55)]),
    "L03b": S("wide shot, from above, high angle, a steep long white stone staircase descending away from the viewer, many "
              "steps, at the bottom of the staircase far below a crowd of about forty hooded adventurers standing in rows and "
              "looking up at the viewer, faces hidden in shadow, small silver crown emblems glinting on their shoulders, "
              "their leader standing one step ahead of the crowd with arms crossed, cold blue night light, deep shadows, "
              "white stone tower interior"),
    "L04": S(f"close-up, she taps rapidly on a floating translucent glowing pane of light in front of her face, {DOOR}",
             MAHIRO + ", side view, focused, glasses glinting", REF_MAHIRO),
    "L05": S(f"close-up, he slams the bottom edge of a {SHIELD} down onto the stone floor beside him, {DOOR}",
             ACHE + ", confident grin", REF_ACHE),
    "L06": S("close-up, portrait, face focus, upper body, she looks up slightly, a thin vertical strip of cold white light falls "
             "across her face from the door in front of her, dark blue night background, blurred stone stairs behind her, "
             "depth of field", RINNE + ", face focus, looking up, calm determined eyes", REF_RINNE),
    "L07": S("full shot, from behind, a gigantic white stone double door opening inward, blinding white light pouring through "
             "the gap, three small dark silhouettes of adventurers standing before it, overexposed, light rays, dust"),
    # S2 开战到倒地
    "L08": S(f"wide shot, a giant black stone claw sweeping sideways crashes into his raised shield, sparks flying from the impact, "
             f"his boots sliding back on the floor, {HALL}", ACHE + f", bracing, holding up a {SHIELD}", REF_ACHE),
    "L09": S(f"medium shot, a glowing white spear of light shooting forward from the tip of her staff, a glowing magic circle "
             f"under her feet, {HALL}", MAHIRO + f", raising a {STAFF}, robe fluttering", REF_MAHIRO),
    "L10b": S(f"medium shot, side view, she leaps high with a black straight sword pulled back behind her, about to slash "
              f"horizontally at the black stone chest of a giant colossus, {HALL}", RINNE + ", mid-air, leaping, cape flapping", REF_RINNE,
              chars=[("giant black obsidian stone colossus, only its chest with a glowing white rhombus core visible, cut off by the "
                      "frame edge", 0.85, 0.5)]),
    "L11": S(f"no humans, medium close-up, low angle, the colossus throws its head back, glowing white cracks spreading across "
             f"its black stone body, heat haze distortion around it, {HALL}", BOSS + ", head thrown back", REF_BOSS),
    "L12": S(f"medium shot, she has just landed in a low crouch and looks up, the dark shadow of a huge black claw falling "
             f"over her from above, {HALL}", RINNE + ", crouching, looking up", REF_RINNE),
    "L13": S(f"medium close-up, he stands in front of a silver-haired girl and holds back a huge black stone claw pressing down "
             f"from above with his shield, sparks, {HALL}", ACHE + f", gritted teeth, holding up a {SHIELD} above his head", REF_ACHE,
             chars=[(RINNE + ", crouching behind him", 0.75, 0.65)]),
    "L14": S(f"full shot, he lies collapsed on the cracked stone floor, a {SHIELD} with square corners lying flat on the floor "
             f"in front of him, dust settling, {HALL}", ACHE + ", lying on the floor, unconscious"),
    "L15": S(f"medium shot, a shockwave blast hits her, she is thrown backward, a {STAFF} slipping from her hand, dust, {HALL}",
             MAHIRO + ", knocked backward off her feet, glasses askew", REF_MAHIRO),
    # S3 插镜
    "X1": S(f"medium shot, she has just slammed her back into a cracked stone pillar, dust bursting from the cracks around her, "
            f"holding a black straight sword, {HALL}", RINNE + ", pained expression, gritted teeth", REF_RINNE),
    "X2": S("over the shoulder shot, low angle, from behind a girl slumped against a stone pillar, the back of her head and her "
            "shoulder fill the lower left foreground, out of focus, beyond her the giant obsidian colossus towers over her and "
            f"slowly raises a huge black claw high, its shadow falling over her, {HALL}",
            BOSS + ", raising one huge claw high, towering, seen from below", REF_BOSS,
            chars=[(RINNE + ", from behind, back view, back of head, shoulder, sitting against a pillar, out of focus, close to viewer",
                    0.2, 0.8)]),
    # S4 刻碑与当票
    "L16": S(f"extreme wide shot, high angle, from above, countless glowing light particles falling like snow in a vast hall, "
             f"a tiny girl with silver hair and a crimson cape kneeling alone in the center of the floor, {HALL}"),
    "L17": S(f"no humans, medium shot, at the far end of the hall a tall smooth black stone monument begins to glow with faint "
             f"white light, blank surface, light particles floating, {HALL}"),
    "L19": S("close-up, hand focus, an open palm facing up, charcoal black sleeve, white bracer, small glowing light particles "
             "above the palm, dim grey-white stone hall background, depth of field"),
    "L20": S("close-up, portrait, face focus, from slightly below, she looks down at her open palm below the frame, soft white "
             "light from below illuminating her face, small glowing particles floating, dim grey-white stone hall blurred in the "
             "background, depth of field", RINNE + ", face focus, looking down, faint gentle smile", REF_RINNE),
    # S5 新手村
    "L21": S(f"extreme wide shot, {VILLAGE}, many beginner adventurers with wooden swords scattered across the meadow, "
             f"a girl with silver hair and a crimson cape standing small in the middle, morning light"),
    "L24": S(f"pov, low angle, close to the ground, a {SLIME} bouncing toward the viewer on the grass, cute, {VILLAGE}"),
    "L25": S(f"medium close-up, a small plain round wooden beginner shield held up in the foreground, a {SLIME} bouncing off "
             f"the shield, {VILLAGE}", ACHE + ", big grin, peeking out from behind a small round wooden shield", REF_ACHE,
             chars=[(SLIME + ", bouncing off the shield", 0.3, 0.35)]),
    "L26": S(f"medium shot, she stands on the meadow beside a floating translucent glowing pane of light, {VILLAGE}",
             MAHIRO + ", adjusting glasses, slight smile", REF_MAHIRO),
    "L27": S(f"medium shot, she swings a wooden practice sword down overhead at a {SLIME} in front of her, {VILLAGE}",
             RINNE + ", stepping forward, swinging down", REF_RINNE,
             chars=[(SLIME + ", on the grass in front of her", 0.75, 0.8)]),
    "L28": S(f"close-up, sunlight, she smiles softly at something floating beside her, {VILLAGE}, depth of field",
             RINNE + ", face focus, soft smile, looking to the side", REF_RINNE),
    "L29": S(f"extreme wide shot, from behind, three adventurers walking side by side down a dirt path out of the village "
             f"toward green hills, {VILLAGE}",
             chars=[(ACHE + ", from behind, small round wooden shield on his back", 0.38, 0.6),
                    (RINNE + ", from behind, holding a wooden sword", 0.5, 0.6),
                    (MAHIRO + f", from behind, holding a {STAFF}", 0.62, 0.6)]),
    # 回忆静帧
    "M0921": S("night, grassy hilltop overlooking a small village, three adventurers sitting side by side on the grass seen from "
               "behind, colorful fireworks bursting in the night sky, celebration",
               chars=[(ACHE + ", from behind, sitting on the grass", 0.3, 0.7),
                      (RINNE + ", from behind, sitting on the grass", 0.5, 0.7),
                      (MAHIRO + ", from behind, sitting on the grass", 0.7, 0.7)]),
    "M1120": S("dusk, forest edge field, view from behind, a tall armored man shields a frightened beginner girl from a grey wolf "
               "leaping at him, dramatic",
               chars=[("grey wolf, leaping forward, fangs bared, facing viewer", 0.5, 0.3),
                      (ACHE + f", from behind, back view, raising a {SHIELD}", 0.5, 0.55),
                      (NEWBIE + ", from behind, back view, small, holding a wooden practice sword", 0.3, 0.82)]),
}


RESERVE = 8000   # 余额低于这条线就停（nai_gen.py 每张出图前检查）；用 --reserve N 改


def cmd_for(k, s, seed, pf):
    c = ["uv", "run", "-q", "--with", "pillow", "python", "-I", "scripts/nai_gen.py", "gen", "--name", f"kfL-{k}",
         "--prompt-file", str(pf), "--uc-file", str(P / "uc.txt"), "--w", "1344", "--h", "768",
         "--seed", str(seed), "--model", "nai-diffusion-5-full", "--reserve", str(RESERVE)]
    chars = ([(s["char"], 0.5, 0.5)] if s["char"] else []) + s["chars"]
    for n, (ch, x, y) in enumerate(chars[:3], 1):
        sfx = "" if n == 1 else str(n)
        c += [f"--char{sfx}", ch, f"--cx{sfx}", str(x), f"--cy{sfx}", str(y)]
    if s["ref"]:
        c += ["--ref", s["ref"], "--ref-type", "character"]
    return c


def main():
    global RESERVE
    args = sys.argv[1:]
    if "--reserve" in args:
        RESERVE = int(args[args.index("--reserve") + 1])
    P.mkdir(parents=True, exist_ok=True)
    (P / "uc.txt").write_text(UC)
    json.dump(SHOTS, open(P / "shots.json", "w"), ensure_ascii=False, indent=1)
    keys = list(SHOTS)
    if "--free" in args:
        want = [k for k in keys if not SHOTS[k]["ref"]]
    elif "--paid" in args:
        want = [k for k in keys if SHOTS[k]["ref"]]
    elif "--plan" in args:
        want = []
    else:
        want = [a for a in args if a in SHOTS] or keys
    for i, k in enumerate(keys):
        (P / f"{k}.txt").write_text(BASE + ", " + SHOTS[k]["prompt"])
    free = [k for k in keys if not SHOTS[k]["ref"]]
    print(f"共 {len(keys)} 镜：不带参考 {len(free)} 镜（0 点），带参考 {len(keys) - len(free)} 镜（每张约 5 点）")
    n = int(args[args.index("--try") + 1]) if "--try" in args else 1   # 第 n 轮用第 2n-1、2n 个种子，不覆盖前几轮
    for i, k in enumerate(keys):
        if k not in want:
            continue
        s = SHOTS[k]
        for j in (2 * n - 1, 2 * n):
            seed = 1208700 + (i + 1) * 10 + j
            r = subprocess.run(cmd_for(k, s, seed, P / f"{k}.txt"), cwd=ROOT, capture_output=True, text=True)
            out = (r.stdout or r.stderr).strip().splitlines()
            print(k, seed, out[-1] if out else "?", flush=True)
            if r.returncode:
                sys.exit(1)


if __name__ == "__main__":
    main()
