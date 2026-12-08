#!/usr/bin/env python3
"""《零级斩杀》长版（docs/long-script-v2.md）H3 图生视频任务包。21 镜 × 3 条，首帧读 docs/keyframes-long-picked.json。
输出 video/h3/pack-long/{jobs.json, ff/*.png, rpg_queue.py}；上传和开跑：PACK=video/h3/pack-long scripts/h3_go.sh push / start。
模型和跑法同样片（scripts/h3_jobs.py、video/h3/server/rpg_queue.py）：fl2va UNET + turbo 8 步，1344×768，24 fps。
统一 124 帧（5.17 秒）；L29 片中要 5.6 秒，出 141 帧（帧数是 17n+5）。剪辑只用每条开头一段，短镜头的动作写成一开始就发生。
三条轮流出（先每镜各出一条）。气泡、倒计时、升级钟声、当票的“嗒”都是后期加，提示词里不写字、不写这些音效。

用法: scripts/h3_jobs_long.py [镜号...]（默认全部 21 镜）
"""
import json, pathlib, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PACK = ROOT / "video/h3/pack-long"
PICKED = json.load(open(ROOT / "docs/keyframes-long-picked.json", encoding="utf-8"))

LOC = {
    "door": ("the top floor of a white stone tower at night: a wide stone landing in front of a gigantic white stone double door "
             "with a thin vertical seam of cold white light, stone stairs, cold blue night light"),
    "hall": ("a vast grey-white stone hall with tall square stone pillars and a cracked stone floor, cold white light from above"),
    "village": ("a sunny beginner village: a green meadow, wooden fences, a wooden windmill and small timber cottages with red "
                "roofs under a bright blue sky with white clouds"),
}


def style(loc):
    return ("Japanese 2D TV anime cut. Keep the exact drawing style of the first frame: flat cel colors, two-tone cel shading, "
            f"clean thin linework. The setting is {LOC[loc]}. Limited 2D cel animation: small held poses between key drawings, "
            "drawn smears on fast motion. Strictly no 3D render look, no CG smoothness, no morphing, no overly smooth "
            "interpolated motion. No subtitles, no on-screen text, no game UI, no health bars, no speech bubbles. One single "
            "continuous shot: no cuts, no scene changes, no change of camera setup. The whole shot stays in the same place as "
            "the first frame. Characters never look into the camera lens.")


KEEP = "Keep {0} face, hair, outfit and props exactly as in the first frame."
RINNE = ("The young woman with silver-gray hair is Rinne, a swordswoman: silver-gray short hair with one long sidelock, steel "
         "blue eyes, a charcoal black high-collar combat jacket, a crimson short cape over her left shoulder, white bracers, "
         "black shorts, black thigh-high boots; she holds a plain black straight sword. " + KEEP.format("her"))
RINNE_WOOD = RINNE.replace("she holds a plain black straight sword", "she holds a plain wooden practice sword (not a black sword)")
NEWBIE = ("The girl is Rinne as a level-1 beginner: silver-gray short hair with one long sidelock, steel blue eyes, a plain beige "
          "linen tunic, a brown leather belt, brown shorts, black knee socks and brown ankle boots; she holds a wooden practice "
          "sword. " + KEEP.format("her"))
ACHE = ("The tall young man is Ache, the party's shield bearer: short spiky dark brown hair, brown eyes, lightly tanned skin, "
        "grey steel plate armor with large pauldrons over a brown underlayer, a navy blue tabard, steel greaves; he carries a "
        "large rectangular tower shield made of grey weathered wooden planks. " + KEEP.format("his"))
ACHE_ROUND = ACHE.replace("he carries a large rectangular tower shield made of grey weathered wooden planks",
                          "he carries a small plain round wooden beginner shield (not his big tower shield)")
MAHIRO = ("The young woman with glasses is Mahiro, a mage: black bob-cut hair, round glasses, a dark green hooded robe over a "
          "cream inner tunic, a brown leather belt with small pouches; she holds a tall gnarled brown wooden staff. "
          + KEEP.format("her"))
BOSS = ("The colossus is a giant faceless obsidian stone golem: charcoal black angular rock body, no face, huge black claws, "
        "a glowing pure white rhombus core in its chest. Keep it exactly as in the first frame.")
SLIME = "The slime is a small round translucent light blue jelly blob with two black oval eyes and no mouth."

ORDER = ["L01", "L03", "L04", "L05", "L06", "L08", "L09", "L10b", "L11", "L12", "L13", "L15", "X1", "X2", "L20", "L24", "L25",
         "L26", "L27", "L28", "L29"]

SHOTS = {
    "L01": dict(loc="village",
        frame=("Medium shot on the sunny meadow: the beginner girl is falling backward onto the grass, one leg kicked up in the "
               "air, both arms thrown up holding a wooden practice sword, mouth wide open in surprise; a small round light blue "
               "jelly slime has just bounced off her chest; a wooden windmill, a fence and red-roofed cottages behind her."),
        who=NEWBIE + " " + SLIME,
        action=("From the very first frame, with no pause, she topples backward and lands flat on her back in the grass with a "
                "soft bounce, the wooden sword flopping onto the grass beside her. The slime bounces off her, lands on the grass, "
                "wobbles like jelly and hops once in place. She lies there dazed, blinking up at the sky with a comically stunned "
                "face. Lighthearted and comedic."),
        cam="Locked-off medium shot with a tiny bump when she lands.",
        sound=("A squishy springy boing of the slime, a girl's short startled yelp as she falls, a soft thump on the grass, birds "
               "chirping, a gentle breeze. No words.")),
    "L03": dict(loc="door",
        frame=("Full shot from behind: three adventurers stand side by side facing the gigantic white stone double door: on the "
               "left Ache holds the grey wooden plank tower shield upright at his side and glances toward Rinne, in the middle "
               "Rinne stands with her back to the camera and her crimson cape on her shoulder, on the right Mahiro holds her tall "
               "gnarled wooden staff and glances toward Rinne; a thin vertical seam of cold white light shines between the two "
               "doors."),
        who=ACHE + " " + RINNE + " " + MAHIRO,
        action=("Ache and Mahiro slowly turn their heads from Rinne back toward the door. Then all three stand still facing the "
                "door, quietly gathering themselves. A cold draft from the door seam makes Rinne's crimson cape and the hem of "
                "Mahiro's robe flutter gently and stirs loose strands of their hair. The light in the door seam pulses faintly. "
                "Ache tightens his grip on the shield. Nobody turns toward the camera."),
        cam="A slow, steady push-in toward the three of them and the door.",
        sound="A low resonant hum from the door, a cold wind whistling softly across the stone landing, faint creaks of armor. No words."),
    "L04": dict(loc="door",
        frame=("Medium shot in side view: Mahiro stands on the right facing left, holding a thin translucent glowing pane of light "
               "in her hand in front of her chest, her round glasses glinting white; the gigantic door with its vertical light "
               "seam and stone stairs behind her."),
        who=MAHIRO + " The pane of light is blank and glowing, with no writing on it.",
        action=("Her fingers tap and swipe rapidly across the glowing pane as if running calculations, small ripples of light "
                "spreading from each tap. She pauses for a beat, pushes her glasses up with one finger, then taps twice more, "
                "decisively, and gives a small satisfied nod."),
        cam="Locked-off camera with no movement.",
        sound="Quick light electronic taps and soft chiming clicks, a faint hum from the pane, distant wind. No words."),
    "L05": dict(loc="door",
        frame=("Medium-full shot: Ache, grinning broadly, leans forward over the grey wooden plank tower shield standing upright "
               "on the stone floor in front of him, gripping its top edge; the gigantic white door with its light seam behind him."),
        who=ACHE,
        action=("Within the first half second he lifts the shield a little and slams its bottom edge down onto the stone floor with "
                "a firm thud, a puff of dust jumping up. Then he straightens slightly, rests one hand on the top edge of the shield "
                "and keeps his confident, toothy grin."),
        cam="Locked-off camera with a tiny jolt when the shield hits the floor.",
        sound="One heavy wooden thud of the shield on stone, armor clinking, a short confident breath through the nose. No words."),
    "L06": dict(loc="door",
        frame=("Face close-up: Rinne looks straight ahead at the door just past the camera, a thin vertical strip of cold white "
               "light from the door in front of her falls across her face; dark blue stone stairs behind her; her crimson cape on "
               "her left shoulder."),
        who=RINNE,
        action=("She stays still for a moment, her eyes fixed on the door just past the camera. Then she lifts her gaze a little "
                "toward the top of the door and gives one small, calm, determined nod. The strip of light flickers faintly across "
                "her face and a few strands of hair stir in the draft."),
        cam="An extremely slow push-in toward her face.",
        sound="A single low heartbeat, a faint resonant hum from the door, soft wind. No words."),
    "L08": dict(loc="hall",
        frame=("Wide shot: Ache braces in a low stance holding the grey wooden plank tower shield angled to the left; a giant black "
               "stone claw sweeping in from the left has just crashed into the shield, orange sparks and stone chips bursting from "
               "the impact."),
        who=ACHE + " The black stone claw belongs to the faceless obsidian colossus off-screen.",
        action=("From the very first frame the impact drives him backward: his boots slide back across the cracked floor, scraping "
                "up dust and grit, while he strains to keep the shield up, sparks spraying off its face. The black claw grinds "
                "along the shield and then pulls away to the left out of frame. He stops sliding and holds his braced stance, "
                "panting."),
        cam="A hard shake at the impact, then the camera follows his slide a little.",
        sound=("A huge crash of stone against wood, a long grinding scrape, crackling sparks, boots skidding on stone, a strained "
               "grunt. No words.")),
    "L09": dict(loc="hall",
        frame=("Full shot: Mahiro raises her tall gnarled wooden staff high, a bright burst of white light flaring at its tip, a "
               "glowing magic circle under her feet, her green robe fluttering."),
        who=MAHIRO,
        action=("From the very first frame a long spear of pure white light shoots out of the staff tip toward the right and "
                "streaks away off-screen, leaving a bright trail. The magic circle under her feet flares and spins once, her robe "
                "and hair whip back from the recoil, and she holds her casting pose."),
        cam="Locked-off camera with one short shake as the light spear fires.",
        sound="A rising magical charge, then a sharp whooshing blast of light and a crystalline ring fading away. No words."),
    "L10b": dict(loc="hall",
        frame=("Medium side shot: Rinne is in mid-air leaping toward the right, her black sword pulled far back behind her, her "
               "crimson cape flaring; on the right edge stands the huge black stone chest of the colossus with its glowing white "
               "rhombus core."),
        who=RINNE + " " + BOSS,
        action=("From the very first frame she swings the black sword forward in one horizontal stroke: a wide horizontal arc of "
                "pure white sword light sweeps across the black stone chest of the colossus with a flash, white sparks bursting "
                "along the line of the cut. Her momentum carries her through and she lands out of the swing in a low crouch. The "
                "white core keeps glowing and a bright scratch line remains on the black shell."),
        cam="The camera tracks with her leap to the right, with one sharp shake at the moment of the slash.",
        sound="A sharp ringing sword swing, a heavy crack of impact on stone, a burst of crackling light. No words."),
    "L11": dict(loc="hall",
        frame=("Low-angle medium close-up: the faceless obsidian colossus, glowing cracks spreading across its black stone body, "
               "its white rhombus core blazing, light rays behind it."),
        who=BOSS,
        action=("The colossus throws its upper body back and its whole frame trembles with rage: more glowing white cracks spread "
                "rapidly across its black stone body, the white core flares brighter, and the air around it ripples and distorts "
                "with heat haze. Small stone fragments break off and fall."),
        cam="Locked low-angle camera with a deep rumbling tremor.",
        sound="A deep roaring rumble like grinding stone, cracking rock, a rising high-pitched hum from the core. No words."),
    "L12": dict(loc="hall",
        frame=("Medium shot: Rinne kneels low on the cracked floor having just landed, looking ahead; the tips of a huge black stone "
               "claw reach into the top of the frame above her and a dark round shadow covers the floor around her."),
        who=RINNE + " The black claw belongs to the faceless obsidian colossus off-screen.",
        action=("She looks up sharply, her eyes widening, as the dark shadow on the floor grows larger and darker around her. The "
                "claw above slowly descends toward her, grit trickling down from it, and a downdraft presses her hair and cape "
                "down. She does not move away."),
        cam="Locked-off camera with a slight downward tremor.",
        sound="A rising rush of wind pressure, grit pattering down, a low ominous rumble. No words."),
    "L13": dict(loc="hall",
        frame=("Medium close-up: Ache holds the grey wooden plank tower shield above his head with both arms, gritting his teeth, "
               "blocking a huge black stone claw pressing down from above off the top of the frame; Rinne crouches behind him "
               "to the right; sparks fly."),
        who=ACHE + " " + RINNE,
        action=("The claw presses down harder: sparks spray from the top edge of the shield, the wind pressure blasts dust outward, "
                "and Ache's arms tremble as he is slowly pushed down, his knees bending and his teeth clenched in effort, but he "
                "holds. Rinne stays crouched behind him, looking up."),
        cam="Locked-off camera with a constant heavy tremor.",
        sound="The deep groaning crunch of stone grinding on wood, crackling sparks, a strained growl through clenched teeth. No words."),
    "L15": dict(loc="hall",
        frame=("Medium shot: a white shockwave of air hits Mahiro from the right; she is thrown backward off her feet in mid-air "
               "toward the left, still clutching her long wooden staff, her green robe flaring."),
        who=MAHIRO,
        action=("From the very first frame she is blown backward through the air to the left, lands hard on her back on the "
                "cracked floor and slides a short way. The wooden staff slips out of her hand, clatters across the floor and rolls "
                "away. She lies there, dazed."),
        cam="The camera follows her fall to the left, with one short shake as she lands.",
        sound=("A violent whoosh of a shockwave, a muffled pained groan, a body hitting stone, a wooden staff clattering and "
               "rolling on stone. No words.")),
    "X1": dict(loc="hall",
        frame=("Medium shot: Rinne has just slammed her back into a stone pillar, cracks radiating through the pillar behind her; "
               "she grits her teeth in pain, holding her black sword pointed down in front of her with both hands."),
        who=RINNE,
        action=("Dust bursts from the cracks around her and pebbles fall. Her strength gives out: she slowly slides down the pillar "
                "until she sits slumped at its base with her legs out in front of her, the black sword still in her right hand, "
                "her head tilted back against the stone, panting."),
        cam="The camera tilts down slowly, following her slide.",
        sound="A heavy crunch of a body hitting stone, cracking stone and falling pebbles, a pained gasp, then ragged breathing. No words."),
    "X2": dict(loc="hall",
        frame=("Low-angle shot: Rinne sits slumped against a stone pillar in the lower left, seen partly from behind (the back of "
               "her head and her crimson cape); in front of her the faceless obsidian colossus towers over her, raising one huge "
               "black claw high."),
        who=RINNE + " " + BOSS,
        action=("The colossus slowly raises its huge claw even higher above her, its white core glowing; its shadow creeps across "
                "the floor and falls over her. Rinne stays slumped against the pillar without moving; only her shoulders rise and "
                "fall as she breathes."),
        cam="Locked low-angle camera with a very slow push-in toward the raised claw.",
        sound="Slow grinding stone joints, a deep rumble, her quiet heavy breathing. No words."),
    "L20": dict(loc="hall",
        frame=("Face close-up in the dim stone hall: Rinne looks down at her open palm just below the frame, soft white light from "
               "below illuminating her face, small glowing blue-white light particles floating up from her palm."),
        who=RINNE,
        action=("She gazes down quietly. The light particles drift up past her face one by one and fade. Her eyes soften and a "
                "very slight, gentle smile appears at the corner of her mouth. She stays almost still."),
        cam="Locked-off camera with no movement.",
        sound="A faint airy shimmer of drifting light particles, the quiet calm of the vast empty hall. No words."),
    "L24": dict(loc="village",
        frame=("Low-angle point-of-view shot close to the grass: a small round translucent light blue jelly slime with two black "
               "oval eyes is in mid-bounce above the grass, its shadow on the ground; a windmill and cottages behind."),
        who=SLIME,
        action=("From the very first frame the slime lands on the grass with a squishy wobble and immediately bounces again, "
                "straight toward the camera, growing larger in the frame with each bounce until it fills much of the frame."),
        cam="Locked low camera at grass level.",
        sound="Two squishy springy boings, rustling grass, birds chirping. No words."),
    "L25": dict(loc="village",
        frame=("Medium close-up on the sunny meadow: Ache, grinning broadly, holds up a small plain round wooden shield in front of "
               "him; a small light blue jelly slime has just bumped into the front of the shield; a windmill, fences and cottages "
               "behind."),
        who=ACHE_ROUND + " " + SLIME,
        action=("From the very first frame the slime bounces off the shield with a squishy recoil and tumbles backward out of "
                "frame. Ache peeks out from behind the shield with a big, cheerful, toothy grin and gives the shield a small proud "
                "shake."),
        cam="Locked-off camera with a tiny bump on the impact.",
        sound="A dull squishy bonk on wood, a wobbling jelly squelch, a short hearty chuckle, birds chirping. No words."),
    "L26": dict(loc="village",
        frame=("Medium shot on the sunny meadow: Mahiro adjusts her round glasses with one finger and smiles slightly; a tall thin "
               "vertical glowing pane of light floats beside her on the left; a windmill and red-roofed cottages behind."),
        who=MAHIRO + " The pane of light is blank and glowing, with no writing on it.",
        action=("She pushes her glasses up, glances at the glowing pane beside her and taps it once, sending a ripple of light "
                "through it. Then she turns her eyes toward someone just off-screen to the right with a calm, knowing smile. A "
                "light breeze moves her robe and hair."),
        cam="Locked-off camera with no movement.",
        sound="A soft chime as she taps the pane, a gentle breeze, birds chirping. No words."),
    "L27": dict(loc="village",
        frame=("Medium shot on the sunny meadow: Rinne steps forward with a wooden practice sword raised high over her head, her "
               "crimson cape flaring; a small light blue jelly slime sits on the grass in front of her to the right; a windmill "
               "and cottages behind."),
        who=RINNE_WOOD + " " + SLIME,
        action=("From the very first frame she swings the wooden sword straight down onto the slime in one clean overhead strike; "
                "the slime bursts into a puff of sparkling light particles that scatter and fade. She holds the follow-through for "
                "a moment, then straightens up, a little surprised at herself."),
        cam="Locked-off camera with a small bump at the strike.",
        sound="A wooden swish, a soft squishy pop as the slime bursts into tinkling sparkles, birds chirping. No words."),
    "L28": dict(loc="village",
        frame=("Close-up on the sunny meadow: Rinne in side view looks to the right at something floating beside her off-screen; "
               "a windmill and fences behind her under a blue sky."),
        who=RINNE,
        action=("She looks at the thing floating beside her; her eyes widen slightly, then a soft, genuine smile spreads across her "
                "face. Her hair and cape stir in the breeze."),
        cam="Locked-off close-up with no movement.",
        sound="A gentle breeze, birds chirping, distant village ambience. No words."),
    "L29": dict(loc="village", length=141,
        frame=("Wide shot from behind: three adventurers walk side by side down a dirt path between wooden fences toward green "
               "hills: Ache with a small round wooden shield on his back, Rinne in the middle holding a wooden sword, Mahiro "
               "holding her tall wooden staff; a windmill and cottages, a blue sky with white clouds."),
        who=(ACHE_ROUND.replace("he carries a small plain round wooden beginner shield", "he carries a small plain round wooden "
                                "beginner shield on his back") + " " + RINNE_WOOD + " " + MAHIRO),
        action=("They walk away from the camera at an easy, relaxed pace down the path, side by side, never turning around. "
                "Rinne's crimson cape sways, Ache swings his arms, Mahiro's robe flutters. They grow slightly smaller as they walk "
                "on, and the clouds drift slowly across the sky."),
        cam="Locked-off wide camera with no movement.",
        sound="Footsteps on a dirt path, a gentle breeze through the grass, birds chirping, a distant creaking windmill. No words."),
}
assert list(SHOTS) == ORDER


def prompt(s):
    body = f"[Shot 1] {style(s['loc'])} First frame: {s['frame']} {s['who']} Action: {s['action']} Camera: {s['cam']}"
    return (f"For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.\n\n"
            f"integrated_multimodal_description: {body}\n\noverall_soundscape: {s['sound']}\n\nnon_diegetic_music: N/A")


def main():
    want = [a for a in sys.argv[1:] if a in SHOTS] or ORDER
    if PACK.exists():
        shutil.rmtree(PACK)
    (PACK / "ff").mkdir(parents=True)
    jobs = []
    for take in range(3):  # 轮流出：先每镜各一条
        for k in want:
            i = ORDER.index(k)
            src = ROOT / f"assets/nai/kfL-{k}-s{PICKED[k]}.png"
            shutil.copy(src, PACK / "ff" / f"{k}.png")
            jobs.append({"id": f"{k}-t{take + 1}", "frame": f"ff/{k}.png", "src": src.name, "length": SHOTS[k].get("length", 124),
                         "seed": 1230000 + (i + 1) * 10 + take + 1, "prompt": prompt(SHOTS[k])})
    (PACK / "jobs.json").write_text(json.dumps(jobs, ensure_ascii=False, indent=1), encoding="utf-8")
    shutil.copy(ROOT / "video/h3/server/rpg_queue.py", PACK / "rpg_queue.py")
    words = [len(j["prompt"].split()) for j in jobs]
    print(f"{len(jobs)} 条（{len(want)} 镜 × 3），提示词 {min(words)}–{max(words)} 词 → {PACK}")


if __name__ == "__main__":
    main()
