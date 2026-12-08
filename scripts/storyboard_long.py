#!/usr/bin/env python3
"""生成 board/storyboard-long-v1.html：长版分镜 v2 的选图页。
按 S0–S5 故事顺序排；新镜头列出全部候选（Claude 预选的那张先勾上），样片 11 镜只放一帧成片截图作对照。
候选图转成 JPEG 放在 board/storyboard-long/，点图打开原始 PNG。底部按钮把选择复制成一行文字。
预选读 docs/keyframes-long-picked.json。"""
import html, json, pathlib, subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "board/storyboard-long"
RELEASE = ROOT / "release/零级斩杀-1080p.mp4"
SAMPLE_T = {"C1": 1.2, "C2": 3.4, "C3": 5.4, "C4": 8.4, "C5": 10.6, "C6": 12.9, "C7": 15.6, "C8": 18.8, "C9": 21.0,
            "C10": 24.6, "C11": 27.6}


def S(id, dur, kind, cam, pic, snd="", ovl=""):
    return dict(id=id, dur=dur, kind=kind, cam=cam, pic=pic, snd=snd, ovl=ovl)


SECTIONS = [
    ("S0 冷开场", [
        S("L01", 3.2, "H3", "中景，固定", "白天的新手村草地。首帧：穿新手布衣、拿木剑的凛音刚被一只蓝色史莱姆撞上胸口；只演她向后仰面摔倒",
          "史莱姆“啵”一声，她“呜哇”", "头顶【凛音 LV.1】；角落小字“2024.11.02”"),
        S("L01b", 1.6, "字卡", "黑场", "白字“两年后”", "配乐第一记低音", "和 HUD 同一套字"),
    ]),
    ("S1 立赌局", [
        S("L02", 4.0, "静帧", "大全景，慢上摇", "夜。白色石塔直插云层，塔顶亮着一点冷白光，云从塔身边流过", "风声，配乐低音铺底", "右下小字“白塔 · 第 100 层”"),
        S("L03", 3.2, "H3", "全景，从背后，慢推", "Boss 房门前：中间凛音，左边阿彻扛着灰色木板大塔盾，右边真寻拄着棕色节疤木法杖。门缝漏出冷光，披风轻轻飘",
          "低鸣", "三人头顶名牌 LV.99；门上方战报“银冠 第 41 次团灭”“最低打到 1.2%”"),
        S("L03b", 3.2, "静帧", "大全景，从门口往回看，固定", "台阶下黑压压排着四十个人的剪影，看不清脸，肩上一排银色王冠徽记反光；最前面的人抱着手臂",
          "低低的人声嘈杂", "小字“下一队：银冠（40 人）”"),
        S("L04", 4.0, "H3", "近景，固定", "真寻侧脸，面前浮着计算图，手指快速点算", "轻快的点按声",
          "【真寻 LV.99】；计算图：伤害条刚好顶到 1.2%，红字“永久典当 · 不可逆”；气泡“烧 49 级刚好够，算过三遍了。”"),
        S("L05", 2.4, "H3", "近景，固定", "阿彻咧嘴一笑，把大塔盾往地上一顿", "盾底砸地“咚”（卡拍）", "【阿彻 LV.99】；气泡“老规矩，站我后面。”"),
        S("L06", 3.2, "H3", "面部近景，极慢推", "凛音抬眼看向门，轻轻点头", "一声心跳", "【凛音 LV.99】"),
        S("L07", 2.4, "静帧", "全景，正面", "巨门正中一道竖直的冷光，后期把光缝撑开到满屏过曝，三人成了剪影", "石门摩擦轰响，鼓点进",
          "“当前入场：凛音小队 · 下一队：银冠”，倒计时 03:00"),
    ]),
    ("S2 开战到倒地", [
        S("L08", 1.6, "H3", "全景", "首帧：巨爪横扫正撞上阿彻举起的大盾；只演火花四溅、阿彻脚下往后滑", "金属撞击（卡重拍）", "队伍栏、Boss 血条出现，Boss 剩 15%；倒计时 00:50"),
        S("L09", 1.6, "H3", "中景", "真寻举杖，一道光枪射出", "法术呼啸", "Boss 血条掉一截"),
        S("L10b", 2.4, "H3", "中景，侧面", "首帧：凛音跃起在半空、剑已经拉到身后；只演「断空斩」，一道横向白色剑光扫过巨像胸口的黑壳", "剑鸣，重击",
          "技能名“断空斩”；Boss 血条掉到 1.2%"),
        S("L11", 2.4, "H3", "中近景，仰拍", "巨像仰头，全身裂纹透出白光，空气在它身边扭曲", "低吼般的轰鸣，配乐转调", "Boss 血条停在 1.2%，红字“狂暴”"),
        S("L12", 2.4, "H3", "中景", "凛音落地，抬头：一只巨爪的阴影已经罩住她", "风压", "—"),
        S("L13", 2.4, "H3", "中近景", "首帧：阿彻已经挡在她身前，盾顶住巨爪；只演火星和风压、阿彻咬牙被压得往下沉", "盾被砸的巨响", "闪回 6 帧：下面这张 2024.11.20"),
        S("M1120", 0, "回忆", "L13 闪 6 帧 · C8 闪 4 帧", "2024.11.20 野外：同一个背影举盾挡在 LV.1 的她前面，一只灰狼扑来"),
        S("L14", 2.4, "静帧", "全景", "阿彻倒在地上，大塔盾平落在他前面，尘土还没散；后期震屏加尘土粒子", "重击，盾落地", "队伍栏阿彻头像变灰，标“倒地”"),
        S("L15", 2.4, "H3", "中景", "首帧：气浪正打到施法中的真寻；只演真寻被掀倒在地，法杖脱手", "一声闷哼，法杖落地", "队伍栏真寻头像变灰，标“倒地”"),
    ]),
    ("S3 两次押注（样片 11 镜原样，插 X1、X2）", [
        S("C1", 2.4, "样片", "", "Boss 巨爪砸地", "", "倒计时 00:33；真寻灰头像弹气泡“就是现在，49 级！”"),
        S("C2", 1.6, "样片", "", "凛音单膝撑剑，抬眼", "", "气泡接上；倒计时"),
        S("C3", 2.4, "样片", "", "主观：Boss 压来，前景是倒地的大盾和法杖", "", "倒计时；队伍栏和气泡不显示"),
        S("C4", 3.2, "样片", "", "烧到 50", "", "第一张卡改为“LV.99 达成 2026.09.21”，碎时闪回 4 帧：下面这张"),
        S("M0921", 0, "回忆", "C4 闪 4 帧", "2026.09.21 满级那晚，三人放烟花"),
        S("C5", 2.4, "样片", "", "劈上去被弹开", "", "红色标签“残血硬化 · 破防不足”；倒计时 00:23"),
        S("X1", 2.4, "H3", "中景", "首帧：她刚被震飞撞上石柱；只演顺着柱子滑坐下来（C7 的“背靠裂柱”从这里来）", "",
          "真寻气泡“难怪银冠灭 41 次……”；倒计时 00:21，跌破 20 秒变红"),
        S("C6", 1.6, "样片", "", "主观：裂剑渗光", "", "真寻气泡“停手！50 级还能练回来，撤！”"),
        S("X2", 2.4, "H3", "低机位，从她身后仰拍", "她背靠石柱坐着（前景是肩和后脑），巨像缓缓举起巨爪，阴影罩下来", "滴答声",
          "倒计时 00:17 闪红，“归零后移交银冠”；后半拍阿彻气泡“……烧吧。”"),
        S("C7", 4.8, "样片", "", "面部特写，抬眼开口「足りない……なら、全部持ってけ！」", "", "中文字幕；比样片往前多取 38 帧"),
        S("C8", 3.2, "样片", "", "全押，光环炸碎，LV.1", "", "最后两张卡碎时各闪回 4 帧：2024.11.20 → 2024.11.02（L01）"),
        S("C9", 2.4, "样片", "", "上撩一斩，音乐全停", "", "—"),
        S("C10", 3.2, "样片", "", "巨像裂开", "", "—"),
        S("C11", 3.2, "样片", "", "首杀达成，头顶 LV.1", "", "首杀卡下加“剩余窗口 00:01 · 首杀锁定”"),
    ]),
    ("S4 刻碑与当票", [
        S("L16", 4.8, "静帧", "大全景，高位俯拍，慢降", "光粒像雪一样落满柱厅，凛音一个人跪在正中，显得很小", "配乐只剩一层弦",
          "世界频道滚动“1 级？？”“她烧了 98 级”“银冠的人呢”；公告“首杀：凛音小队”"),
        S("L17", 4.0, "静帧", "中景，慢推", "柱厅尽头的石碑亮起", "刻字的细碎光声", "碑文一行行刻出：“白塔 第 100 层 首杀”“凛音 LV.1”“阿彻 LV.99”“真寻 LV.99”"),
        S("L19", 2.4, "静帧", "近景（手），固定", "她摊开的手上方浮着背包，九张日期卡变成灰色当票排成一排", "安静", "每张当票盖着“不可赎回”"),
        S("L20", 3.2, "H3", "面部近景，固定", "她低头看着当票，嘴角很轻地笑了一下", "九声很轻的“嗒”", "当票一张张飞进收藏栏"),
    ]),
    ("S5 新手村", [
        S("L21", 4.8, "静帧", "大全景，慢横摇", "第二天的新手村（和 L01 同一个地方）：一群新手，拿着木剑的凛音站在中间，显得很小", "鸟叫，轻快配乐进",
          "“第二天”；气泡“是那个 1 级首杀！”“LV.1？？”；【凛音 LV.1】"),
        S("L24", 1.6, "H3", "她的主观视角，低机位", "一只史莱姆弹跳着朝镜头撞过来（和 L01 同一种）", "“啵、啵”", "—"),
        S("L25", 2.4, "H3", "中近景", "首帧：一面新手木盾已经挡在她面前，盾后阿彻探出头；只演史莱姆被弹开、阿彻咧嘴笑", "闷响", "【阿彻 LV.99】；气泡“站我后面。”"),
        S("L26", 3.2, "H3", "中景", "真寻在一旁，面前浮着计算图", "—", "【真寻 LV.99】；气泡“两个满级带你，四个月回 99。”"),
        S("L27", 2.4, "H3", "中景", "首帧：她已经从木盾后跨出、木剑举过头；只演一剑劈下，史莱姆炸成光粒（和 L01 构图对称）", "史莱姆炸开", "—"),
        S("L28", 2.4, "H3", "近景", "她看着身边弹出的新日期卡，笑了", "升级钟声", "LV.1 跳成【LV.2】；日期卡“LV.2 达成 2026.12.08”"),
        S("L29", 5.6, "H3", "大全景，固定", "三人背影走向村外的小路：木剑、木盾、法杖", "配乐收尾", "第二小节起片名「零级斩杀」"),
        S("L30", 3.2, "字卡", "黑场", "片尾字幕", "余韵", "制作工具名单"),
    ]),
]

# Claude 对候选的备注（按镜号）
NOTE = {
    "L02": "选的这张塔身宽，更压人。",
    "L03b": "只有选的这张方向对。领头抱手臂的人站在人群后面，不是最前面。",
    "L07": "另一张烟尘发黄绿，偏色。",
    "L14": "前两张是尖底盾，作废；只有选的这张是方角木板盾，人也是昏过去的样子。",
    "L17": "碑面偏窄，四行碑文合成时可能要做成浮在碑前的光字。",
    "L29": "选的这张天空留得多，第二小节叠片名放得下。",
    "M0921": "前两张没写队友外貌，发色全错。",
    "M1120": "前两张没画出狼。",
    "L01": "选的这张腿踢起来、正往后倒，更像刚被撞上那一刻。",
    "L04": "两张都是半身，比近景远；选的这张眼镜反光，计算图后期叠在光板上。",
    "L05": "两张都比近景远一点；选的这张盾已经立在地上、人在笑。",
    "L06": "第一轮两张是半身和远景（门还在她背后），重画了两张；选的这张光正好落在脸上。",
    "L08": "选的这张巨爪从侧面撞上来；另一张是从上往下砸。",
    "L10b": "选的这张在半空；另一张是在地上冲。",
    "L11": "裂纹偏蓝紫，撮影时压成白光。",
    "L12": "选的这张地上有一圈影子罩住她。",
    "L13": "选的这张凛音的脸更对；阿彻皮肤稍深，还在设定图的小麦色范围内。另一张凛音像男生。",
    "L15": "选的这张是气浪正打中的那一刻；另一张已经倒地，是结束的样子。",
    "X1": "选的这张刚撞上柱子、还站着，H3 接着演滑坐下来；另一张已经坐下了。",
    "X2": "四张都没做到“从她身后、前景是肩和后脑”的过肩镜头；选的这张巨像最大、离她最近。",
    "L20": "第一轮两张是半身、在往上看，重画了两张；选的这张低头看手心的光粒。",
    "L25": "选的这张史莱姆正弹在盾上。",
    "L26": "计算图后期叠在那道光的位置。",
    "L27": "选的这张木剑看得清；史莱姆在右边，和 L01 左右对称。",
    "L28": "选的这张侧头看向一边，日期卡叠在她看的方向；另一张头顶多画了一个小白东西。",
}


def jpg(src, dst):
    if not dst.exists() or dst.stat().st_mtime < src.stat().st_mtime:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vf", "format=yuvj420p", "-q:v", "4", str(dst)], check=True)


def fmt(t):
    return f"{int(t // 60)}:{t % 60:04.1f}"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    picks = json.load(open(ROOT / "docs/keyframes-long-picked.json"))
    t = 0.0
    parts, nsel = [], 0
    for title, shots in SECTIONS:
        t_sec = t
        cards = []
        for s in shots:
            k = s["id"]
            when = fmt(t) + f" · {s['dur']:.1f} 秒" if s["dur"] else "回忆闪帧"
            t += s["dur"]
            kind = s["kind"]
            if kind == "样片":
                f = OUT / f"sample-{k}.jpg"
                if not f.exists():
                    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(SAMPLE_T[k]), "-i", str(RELEASE), "-frames:v", "1",
                                    "-vf", "scale=960:540,format=yuvj420p", "-q:v", "4", str(f)], check=True)
                imgs = f'<figure class="sample"><img src="storyboard-long/{f.name}" alt="样片 {k} 成片截图" loading="lazy"><figcaption>样片成片截图，不重出</figcaption></figure>'
            elif kind == "字卡":
                imgs = f'<div class="card-text">{html.escape(s["pic"])}</div>'
            else:
                files = sorted(ROOT.glob(f"assets/nai/kfL-{k}-s*.png"))
                rec = picks.get(k)
                opts = []
                for i, p in enumerate(files):
                    seed = int(p.stem.rsplit("-s", 1)[1])
                    j = OUT / (p.stem + ".jpg")
                    jpg(p, j)
                    on = seed == rec
                    opts.append(f'<label class="pick"><input type="radio" name="{k}" value="{seed}"{" checked" if on else ""}>'
                                f'<img src="storyboard-long/{j.name}" alt="{k} 候选 {i + 1}" loading="lazy">'
                                f'<span>候选 {i + 1}{" · 我选的" if on else ""}</span></label>')
                opts.append(f'<label class="pick none"><input type="radio" name="{k}" value="都不行"><span class="none-t">都不行</span></label>')
                imgs = "".join(opts) if files else '<div class="empty">还没出图</div>'
                nsel += 1
            note = f'<p class="note">{html.escape(NOTE[k])}</p>' if k in NOTE else ""
            rows = "".join(f"<p><b>{lab}</b>{html.escape(v)}</p>" for lab, v in (("声音", s["snd"]), ("后期", s["ovl"])) if v and v != "—")
            cls = {"样片": " is-sample", "字卡": " is-card", "回忆": " is-memory"}.get(kind, "")
            cards.append(f'<section class="shot{cls}" data-id="{k}"><div class="meta"><div class="no">{k}</div><div class="kind">{kind}</div>'
                         f'<div class="t">{when}</div><div class="cam">{html.escape(s["cam"])}</div></div>'
                         f'<div class="imgs">{imgs}</div><div class="txt"><p class="act">{html.escape(s["pic"])}</p>{rows}{note}</div></section>')
        parts.append(f'<h2>{html.escape(title)}<span>{fmt(t_sec)}–{fmt(t)}</span></h2>' + "".join(cards))

    page = f"""<!doctype html><html lang="zh"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>零级斩杀 · 长版选图</title><style>
:root{{--bg:#f4f3f0;--card:#fff;--ink:#1d1d1f;--sub:#6b6b70;--acc:#b3263b;--line:#e2e0dc}}
@media (prefers-color-scheme:dark){{:root{{--bg:#151517;--card:#1f1f23;--ink:#ececef;--sub:#9a9aa2;--acc:#e0566b;--line:#2e2e34}}}}
body{{margin:0;background:var(--bg);color:var(--ink);font-family:-apple-system,"PingFang SC","Hiragino Sans GB",sans-serif}}
header{{padding:24px max(16px,env(safe-area-inset-left)) 8px;max-width:1400px;margin:auto}} h1{{margin:0 0 6px;font-size:26px;text-wrap:balance}}
header p{{margin:4px 0;color:var(--sub);line-height:1.6}}
h2{{max-width:1400px;margin:28px auto 6px;padding:0 16px;font-size:19px;display:flex;gap:12px;align-items:baseline}} h2 span{{color:var(--sub);font-size:14px;font-weight:500;font-variant-numeric:tabular-nums}}
.shot{{display:grid;grid-template-columns:110px minmax(0,1fr) 300px;gap:14px;background:var(--card);margin:10px auto;max-width:1400px;padding:14px;border-radius:12px;box-sizing:border-box}}
.no{{font-size:30px;font-weight:800;color:var(--acc)}} .kind{{font-size:13px;font-weight:700;margin-top:2px}} .t,.cam{{color:var(--sub);font-size:13px;margin-top:4px;font-variant-numeric:tabular-nums}}
.imgs{{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:10px;min-width:0}}
.pick{{position:relative;cursor:pointer;display:block}} .pick img{{width:100%;border-radius:8px;display:block;border:3px solid transparent;box-sizing:border-box}}
.pick input{{position:absolute;opacity:0}} .pick input:checked+img{{border-color:var(--acc)}}
.pick span{{position:absolute;left:8px;top:8px;background:#000a;color:#fff;font-size:12px;padding:2px 6px;border-radius:4px}}
.pick.none{{display:flex;align-items:center;justify-content:center;min-height:60px;border:2px dashed var(--line);border-radius:8px}}
.pick.none .none-t{{position:static;background:none;color:var(--sub);font-size:14px}} .pick.none:has(input:checked){{border-color:var(--acc)}} .pick.none:has(input:checked) .none-t{{color:var(--acc);font-weight:700}}
.sample img{{width:100%;max-width:520px;border-radius:8px;display:block}} .sample figcaption{{color:var(--sub);font-size:12px;margin-top:4px}} .sample{{margin:0}}
.card-text{{background:#000;color:#fff;border-radius:8px;min-height:120px;display:flex;align-items:center;justify-content:center;font-size:22px;max-width:520px}}
.is-sample,.is-card{{opacity:.82}} .is-sample .no,.is-card .no{{color:var(--sub)}} .is-memory{{border-left:4px solid var(--acc)}}
.note{{color:var(--acc);font-weight:600}} .act{{font-size:18px;font-weight:700;line-height:1.5;margin:0 0 10px}} .txt p{{margin:6px 0;font-size:14px;line-height:1.55}} .txt b{{color:var(--sub);font-weight:600;margin-right:6px}}
.bar{{position:sticky;bottom:0;background:var(--card);padding:12px 16px;display:flex;flex-wrap:wrap;gap:12px;align-items:center;justify-content:center;box-shadow:0 -2px 12px #0002}}
button{{font-size:15px;padding:8px 16px;border-radius:8px;border:0;background:var(--acc);color:#fff;cursor:pointer}} #out{{color:var(--sub);font-size:13px;max-width:100%;max-height:24vh;overflow:auto;overflow-wrap:anywhere;user-select:all}}
@media (max-width:900px){{.shot{{grid-template-columns:1fr;margin:10px 16px}} .imgs{{grid-template-columns:1fr 1fr}}}}
@media (max-width:520px){{.imgs{{grid-template-columns:1fr}}}}
</style></head><body><header><h1>《零级斩杀》长版选图</h1>
<p>2 分整 · 150 BPM · 75 小节。画面是 NovelAI 关键画面（还不会动），名牌、气泡、倒计时这些都是后期叠的。标“H3”的镜头，选中的这张就是动画的第一帧。</p>
<p>红框是我先选的那张，可以改选；都不行就点“都不行”，再在聊天里说哪里不对。样片 11 镜和字卡只是放在这里接上故事，不用选。看完点最下面“复制我的选择”贴给我。</p></header>
{''.join(parts)}
<div class="bar"><button type="button" onclick="copySel()">复制我的选择</button><span id="out"></span></div>
<script>
function copySel(){{const r=[];document.querySelectorAll('.shot').forEach(s=>{{const c=s.querySelector('input:checked');if(s.querySelector('input'))r.push(s.dataset.id+'='+(c?c.value:'未选'))}});
const t='长版选图 '+r.join(' ');const o=document.getElementById('out');o.textContent=t;
const fail=()=>{{o.textContent=t+'（自动复制失败，请手动选中这行复制）'}};
try{{navigator.clipboard.writeText(t).then(()=>{{o.textContent=t+'（已复制，可直接贴给我）'}},fail)}}catch(e){{fail()}}}}
</script></body></html>"""
    (ROOT / "board/storyboard-long-v1.html").write_text(page, encoding="utf-8")
    print("board/storyboard-long-v1.html", nsel, "个要选的镜头，时长", fmt(t))


if __name__ == "__main__":
    main()
