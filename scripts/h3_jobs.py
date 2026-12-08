#!/usr/bin/env python3
"""《零级斩杀》H3 图生视频任务包（在 GPU 服务器的 ComfyUI 上跑）。
输出 video/h3/pack/{jobs.json, ff/*.png, rpg_queue.py}，传到 GPU 服务器后由 rpg_queue.py 排队跑（服务器端的排队脚本不在公开仓库里）。
模型照 ComfyUI 官方 image_to_video_minimax_h3 蓝图的 Turbo 路线：fl2va UNET + fl2v turbo 8step v1.0，8 步 res_multistep。
H3 训练长度 124–362 帧，统一出 124 帧（5.17 秒），剪辑时再截。

用法: scripts/h3_jobs.py [镜号...]（默认 C2 C5）
"""
import json, pathlib, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PACK = ROOT / "video/h3/pack"
PICKED = json.load(open(ROOT / "docs/keyframes-picked.json"))["frames"]

STYLE = ("Japanese 2D TV anime cut. Keep the exact drawing style of the first frame: flat cel colors, two-tone cel shading, "
         "clean thin linework, cold white light from above in a vast grey-white stone hall with tall square stone pillars and a "
         "cracked stone floor. Limited 2D cel animation: small held poses between key drawings, drawn smears on fast motion. "
         "Strictly no 3D render look, no CG smoothness, no morphing, no overly smooth interpolated motion. "
         "No subtitles, no on-screen text, no game UI, no health bars. One single continuous shot: no cuts, no scene changes, "
         "no change of camera setup. The whole shot stays in the same stone hall as the first frame. "
         "Characters never look into the camera lens.")
RINNE = ("The young woman is Rinne, a swordswoman: silver-gray short hair with one long sidelock, steel blue eyes, charcoal black "
         "high-collar combat jacket, a crimson short cape over her left shoulder, white bracers, black shorts, black thigh-high boots; "
         "she holds a plain black straight sword. Keep her face, hair, outfit and sword exactly as in the first frame.")
BOSS = ("The colossus is a giant faceless obsidian stone golem: charcoal black angular rock body, no face, huge black claws, "
        "a glowing pure white rhombus core in its chest. Keep it exactly as in the first frame.")

SHOTS = {
    "C2": dict(
        frame=("Medium shot: Rinne kneels on the cracked stone floor in the middle of the hall, facing the viewer, both hands gripping "
               "the hilt of her black sword whose tip is planted in the floor in front of her knees; she is out of breath, sweat on "
               "her skin, mouth slightly open, eyes fixed hard on something straight ahead just past the camera. Rows of pale stone "
               "pillars recede behind her."),
        who=RINNE,
        action=("She pants heavily: her shoulders rise and fall twice and a drop of sweat slides down her cheek. Then her eyes snap "
                "wider and sharpen as she glares straight ahead past the camera at the colossus off-screen; her brows knit, her jaw "
                "sets and her knuckles tighten on the hilt as she starts to push herself up on the sword. Her hair and the edge of "
                "her cape stir in a draft carrying fine dust."),
        cam="A very slow push-in toward her face; the framing otherwise stays steady.",
        sound=("Heavy panting breaths of a young woman, a low thudding heartbeat, grit trickling down, a deep distant rumble echoing "
               "in the vast stone hall. No words.")),
    "C5": dict(
        frame=("Medium-wide side view: on the left is the huge black stone chest of the colossus with its glowing white rhombus core; "
               "Rinne lunges in from the right, her black sword striking the black stone shell just beside the white core, orange "
               "sparks bursting at the point of impact, her crimson cape flaring behind her."),
        who=RINNE + " " + BOSS,
        action=("The blade grinds against the black stone shell in a burst of orange sparks but cannot cut in: the shell holds and the "
                "colossus does not budge. A heavy recoil throws Rinne backward to the right: her sword arm is flung wide, she skids "
                "back across the cracked floor on her boots with her knees bent and her cape whipping, and she ends crouched low, "
                "gasping, still gripping the sword. The white core stays intact and steadily lit."),
        cam="The camera tracks right with her backward slide, with one short sharp shake at the moment of impact.",
        sound=("A sharp metallic clang and the grinding scrape of steel on stone, crackling sparks, boots skidding on stone, "
               "one short pained exhale. No words.")),
    # C5 v2 的弹飞段：首帧是 NovelAI 原画 K3（剑被弹开、人在空中）。片中只用前约 1.2 秒，所以动作写成一开始就发生。
    "C5k": dict(
        frame=("Medium shot: the huge faceless black stone colossus fills the left foreground, its angular charcoal body with a "
               "glowing pure white rhombus core; Rinne is in mid-air in the right half of the frame, just knocked backward off her "
               "feet, her black sword arm flung back, orange sparks scattering from where her blade bounced off the stone. Pale stone "
               "pillars and the cracked stone floor behind."),
        who=RINNE + " " + BOSS,
        action=("From the very first frame, with no pause, the recoil hurls her backward through the air to the right. Within half a "
                "second her boots slam onto the cracked floor and she skids backward with knees bent, the crimson cape whipping, grit "
                "and the last sparks spraying from under her boots. By about one second she has slid to a stop, crouched low on one "
                "knee with her black sword still in her right hand, gasping and glaring back at the colossus. She then holds this "
                "crouch, breathing hard, until the end of the shot. The colossus never moves and its white core stays lit."),
        cam="The camera tracks right fast with her slide, gives one short shake as her boots hit the floor, then settles and holds steady.",
        sound=("A heavy whoosh of air, boots slamming onto stone and a long grinding skid, scattering grit, one sharp pained gasp "
               "then heavy panting, a deep rumble echoing in the vast stone hall. No words.")),
    # ---- 12-08 量产：安静或慢的 7 镜，首帧都用 docs/keyframes-picked.json 里用户选的那张 ----
    "C3": dict(
        frame=("Low-angle point-of-view shot from the floor: in the distance between rows of tall pale stone pillars stands the giant "
               "faceless obsidian colossus, its white rhombus core glowing in its chest and its huge black claws hanging low; in the "
               "foreground a large fallen tower shield lies on the cracked floor beside a fallen wooden magic staff, thin dust drifting across."),
        who=BOSS,
        action=("Through the drifting dust the colossus takes one slow, heavy step toward the viewer and leans forward, its claws "
                "flexing; the step shakes fine grit off the fallen shield and makes the dust ripple. Its white core pulses once. "
                "Nothing else moves in the hall."),
        cam="Locked low point-of-view camera with a very slow push-in toward the colossus and a faint tremor on its footstep.",
        sound=("A deep, slow, earth-shaking footstep, grit rattling on the fallen shield, a low hum from the core, a heavy rumble "
               "filling the vast stone hall. No words.")),
    "C4": dict(
        frame=("Close-up: Rinne faces the viewer, her left hand raised in front of her chest with the index finger extended, a black "
               "sword blade blurred diagonally in the foreground, a few faint white light particles drifting toward the blade."),
        who=RINNE,
        action=("For a moment her raised fingers tremble slightly as she hesitates; her eyes narrow and she sets her jaw. Then with one "
                "decisive motion she swipes her hand straight down through the air. At that instant streams of white light particles "
                "rush toward the black blade in the foreground and run along its edge, and the blade begins to glow faintly white."),
        cam="Locked-off close-up camera with no camera movement; the foreground blade stays soft and out of focus.",
        sound=("A quickening heartbeat and a soft rising hum, then a sharp crystalline crack like breaking glass exactly as her hand "
               "swipes down, followed by a shimmering whoosh of light flowing into the blade. No words.")),
    "C6": dict(
        frame=("Point-of-view shot looking down: a hand grips the hilt of a black straight sword held across the frame over the "
               "cracked stone floor; jagged cracks run along the blade and leak faint white light."),
        who="Only her hand and the sword are visible. Keep the sword, the hand and the cracks exactly as in the first frame.",
        action=("The blade trembles faintly in her grip; the white light in the cracks flickers and pulses brighter, and a few tiny "
                "white particles seep out of the cracks and drift upward. The cracks do not spread."),
        cam="Locked point-of-view camera with a slight natural hand tremor.",
        sound="A thin, high, unstable ringing hum from the blade, the faint crackle of light in the cracks, quiet heavy breathing. No words."),
    "C7": dict(
        frame=("Extreme close-up from slightly below: Rinne leans back against a cracked stone pillar, sweat on her face, a tiny "
               "glowing light particle at the corner of her mouth, brows furrowed, glaring forward with hard determination; dark "
               "blue shadows behind her."),
        who=RINNE,
        action=("She draws a ragged breath and her eyes lift sharply. The young woman with a low, hoarse, determined voice (S1) starts "
                "in a strained mutter through clenched teeth and, after a short pause, rises into a fierce shout: "
                "<d>[Japanese] 足りない……なら、全部持ってけ！</d> Her lips move clearly with every syllable and her head stays "
                "against the pillar."),
        cam="An extremely slow push-in toward her face; otherwise steady.",
        sound="Ragged breathing, a faint high hum of light around her, the distant low rumble of the vast stone hall."),
    "C8": dict(
        frame=("Medium close-up: Rinne stands with her arms spread wide, her right hand holding the black sword angled down to the "
               "left with a white glow along the blade, her left hand clenched into a fist, her crimson cape and hair whipping in a "
               "strong updraft; pale stone pillars behind."),
        who=RINNE,
        action=("She snaps her clenched left hand down hard through the air as if yanking a lever all the way to the bottom. "
                "Instantly blinding white light surges along the spine of the black sword and a long, perfectly straight pure white "
                "light blade shoots out of it, extending far beyond the blade. A burst of wind blows outward, white light particles "
                "and dust stream past her, and her eyes blaze with determination."),
        cam="A fast push-in toward her as the light blade shoots out, with one short shake at the burst.",
        sound=("A rapid series of crystalline shattering sounds accelerating like breaking glass, a rising roar of wind, then a "
               "bright, piercing ring as the light blade extends. No words.")),
    "C10": dict(
        frame=("Wide shot: the giant faceless obsidian colossus stands in the center of the pale pillared stone hall, a thin, "
               "brilliant white diagonal slash line cutting across its body from upper right to lower left, glittering white "
               "particles spraying along the line."),
        who=("The colossus is a giant faceless obsidian stone golem: charcoal black angular rock body, no face, huge black claws, "
             "a glowing pure white rhombus core in its chest."),
        action=("The colossus freezes. Along the white slash line its body and its white core split cleanly in two: the upper half "
                "slides slowly down along the cut, then the whole stone body cracks apart outward from the cut and dissolves into "
                "countless glowing white light particles that burst upward and drift through the hall, until nothing of the "
                "colossus is left but a rising cloud of light."),
        cam="Locked-off wide shot with a very slow pull back.",
        sound=("A deep, heavy crack, the grinding slide of stone, then a vast shimmering cascade like shattering crystal fading into "
               "a soft, airy hiss of drifting light. No words.")),
    "C11": dict(
        frame=("Close-up: Rinne kneels on one knee with both hands resting on the hilt of her black sword planted in the floor, "
               "white light particles drifting down around her like snow in the pale pillared hall, her hair messy, her face tired."),
        who=RINNE,
        action=("She pants softly, her shoulders rising and falling, while the light particles keep falling around her. Then she "
                "slowly lifts her head and an exhausted but satisfied smile spreads across her face as she gazes up past the camera "
                "at the falling light."),
        cam="Locked-off close-up camera with no movement.",
        sound="Soft panting, the faint tinkling of falling light particles, a quiet, airy calm in the vast stone hall. No words."),
    # ---- 12-08 打击镜头的视频段：C1 接在撞击顿帧后（首帧=原 C1 关键画面），C9 接在上撩收势后（首帧=原画 C9K3） ----
    "C1v": dict(
        frame=("Wide shot: in the middle of the pale pillared stone hall the giant faceless obsidian colossus crouches with one huge "
               "black claw slammed into the cracked floor; chunks of stone and a burst of sandy dust explode outward from the point of impact."),
        who=BOSS,
        action=("From the very first frame the shockwave rolls outward: a ring of dust and grit races across the floor, stone chunks fly "
                "up and rain back down, new cracks split outward from the crater, and a wall of dust billows toward the camera and "
                "slowly settles. The colossus stays crouched with its claw buried in the floor, then slowly straightens up a little."),
        cam="Locked wide shot that shudders hard at the very start, then settles.",
        sound=("A thunderous crash of stone, rubble raining down and skittering across the floor, a deep rolling rumble echoing "
               "through the vast hall. No words.")),
    "C9v": dict(
        frame=("Low-angle medium shot: Rinne in a follow-through pose with her sword raised high above her head after an upward slash; "
               "a huge glowing white crescent arc trail sweeps up through the frame; above her the giant black stone claw has been cut "
               "through by the arc and is breaking apart into chunks; white light particles float in the pale pillared hall."),
        who=RINNE + " The giant black stone claw belongs to the faceless obsidian colossus.",
        action=("From the very first frame the cut claw breaks apart: black stone chunks tumble away upward and outward, the white "
                "crescent trail slowly fades into countless drifting light particles, and Rinne holds her follow-through pose, "
                "panting, her crimson cape and hair settling. She does not swing again."),
        cam="A slow upward tilt following the breaking chunks, with a slight push-in and no shake.",
        sound=("A long, clear, high ringing tone of the light blade slowly fading, stone chunks cracking apart and tumbling, the soft "
               "tinkle of light particles, and nothing else. No words.")),
}
FRAMES = {"C5k": "assets/nai/c5v2-K3-s1208531.png", "C9v": "assets/nai/imp-C9K3-s1208932.png", "C1v": "assets/nai/kf31-C1-s1207411.png"}  # 不在 keyframes-picked.json 里的首帧
SEEDS = {"C2": [1208201, 1208202, 1208203], "C5": [1208501, 1208502, 1208503], "C5k": [1208561, 1208562, 1208563],
         "C3": [1208301, 1208302, 1208303], "C4": [1208401, 1208402, 1208403], "C6": [1208601, 1208602, 1208603],
         "C7": [1208701, 1208702, 1208703], "C8": [1208801, 1208802, 1208803], "C10": [1209001, 1209002, 1209003],
         "C11": [1209101, 1209102, 1209103], "C1v": [1208121, 1208122, 1208123], "C9v": [1208921, 1208922, 1208923]}
LENGTH = 124  # 17n+5，5.17 秒


def prompt(s):
    body = f"[Shot 1] {STYLE} First frame: {s['frame']} {s['who']} Action: {s['action']} Camera: {s['cam']}"
    return (f"For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.\n\n"
            f"integrated_multimodal_description: {body}\n\noverall_soundscape: {s['sound']}\n\nnon_diegetic_music: N/A")


def main():
    want = sys.argv[1:] or ["C2", "C5"]
    if PACK.exists():
        shutil.rmtree(PACK)
    (PACK / "ff").mkdir(parents=True)
    jobs = []
    for take in range(3):  # 轮流出：C2-t1、C5-t1、C2-t2……先拿到每镜一条可看的
        for k in want:
            src = ROOT / FRAMES.get(k, PICKED.get(k, ""))
            shutil.copy(src, PACK / "ff" / f"{k}.png")
            jobs.append({"id": f"{k}-t{take + 1}", "frame": f"ff/{k}.png", "src": src.name, "length": LENGTH,
                         "seed": SEEDS[k][take], "prompt": prompt(SHOTS[k])})
    (PACK / "jobs.json").write_text(json.dumps(jobs, ensure_ascii=False, indent=1))
    shutil.copy(ROOT / "video/h3/server/rpg_queue.py", PACK / "rpg_queue.py")
    print(f"{len(jobs)} 条：{' '.join(j['id'] for j in jobs)} → {PACK}")


if __name__ == "__main__":
    main()
