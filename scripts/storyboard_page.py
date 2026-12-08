#!/usr/bin/env python3
"""生成 board/storyboard-v31.html：每镜两张候选 + 大字说明，可点选并复制选择结果。"""
import glob, html, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHOTS = [
    ("C1", "0:00.0", "2.4s", "全景，机位微震", "Boss 巨爪重砸地面，碎石气浪炸开", "—（开场冲击）", "开场重击，鼓点进", "Boss 血条只剩一丝"),
    ("C2", "0:02.4", "1.6s", "中近景，慢推", "凛音单膝撑剑喘气，猛然抬眼", "抬眼 →", "心跳混进鼓点", "头顶【LV.99】"),
    ("C3", "0:04.0", "2.4s", "她的主观视角，低位仰拍", "尘雾里 Boss 压过来，前景是倒地的大盾和法杖", "→ Boss 和倒下的队友", "低频轰鸣", "Boss 血条一丝闪烁"),
    ("C4", "0:06.4", "3.2s", "手剑近景，锁机位", "左手悬在胸前微颤，咬定往下一拉，白光涌向剑身", "垂眼 → 手与剑", "心跳加快，玻璃碎裂声", "典当条 LV.99→50「永久典当·不可逆」，日期卡碎裂"),
    ("C5", "0:09.6", "2.4s", "中景，快跟微晃", "白光剑猛劈 Boss 胸口，火星炸开，她被震退", "→ 出手受挫", "金属爆鸣", "Boss 血条只颤不掉"),
    ("C6", "0:12.0", "1.6s", "她的主观视角，俯视", "手里的黑剑，裂纹渗出微弱白光", "低头 → 裂剑", "细微的嗡鸣", "—"),
    ("C7", "0:13.6", "3.2s", "面部特写，极慢推", "背靠裂柱，嘴角挂光屑，猛然抬眼开口", "抬眼 → 下决心", "「足りない……なら、全部持ってけ！」", "字幕：还不够……那就全拿去吧！"),
    ("C8", "0:16.8", "3.2s", "中近景，急推", "左手狠拉到底，白光沿剑脊暴涨，断口冲出光刃", "→ 全押", "崩碎声越来越快", "光环炸碎，日期卡全碎，红字【LV.1】"),
    ("C9", "0:20.0", "2.4s", "低机位，仰拍推进", "巨爪压在头顶，她压低身子迎上去，上撩一斩", "→ 一击", "音乐抽空，只剩剑鸣", "—"),
    ("C10", "0:22.4", "3.2s", "全景，定镜微拉", "白光斜贯 Boss，连同光核裂开，化成漫天光粒", "—", "鼓点砸回", "—"),
    ("C11", "0:25.6", "3.2s", "近景，锁机位", "光粒飘落，她跪地撑着残剑，抬头露出虚脱又痛快的笑", "→ 结果", "余韵", "【首杀达成】头顶【LV.1】"),
]

# Claude 的预选（候选编号）和备注
REC = {"C1": 1, "C2": 1, "C3": 1, "C4": 2, "C5": 2, "C6": 1, "C7": 2, "C8": 1, "C9": 2, "C10": 2, "C11": 1}
NOTE = {
    "C1": "2 号多了一块形状不对的黑色尖石。",
    "C5": "两张都像在劈黑石头，看不出是 Boss 胸口和白色核心——出片前要重出。",
    "C6": "2 号偏暖黄，和其他镜头色调不一致。",
    "C7": "1 号背景成了夜色，和石殿对不上。",
    "C8": "“拉到底”的动作静帧里看不出，交给视频演。",
    "C11": "2 号的脸被剑柄挡了一半。",
}

cards = []
for no, t0, dur, cam, act, att, snd, ovl in SHOTS:
    imgs = sorted(glob.glob(str(ROOT / f"assets/nai/kf31-{no}-s*.png")))
    figs = "".join(
        f'<label class="pick"><input type="radio" name="{no}" value="{i+1}"{" checked" if REC.get(no) == i + 1 else ""}><img src="../{pathlib.Path(p).relative_to(ROOT)}" loading="lazy"><span>候选 {i+1}{" · Claude 推荐" if REC.get(no) == i + 1 else ""}</span></label>'
        for i, p in enumerate(imgs)) or '<div class="empty">还没出图</div>'
    note = f'<p class="note">{html.escape(NOTE[no])}</p>' if no in NOTE else ""
    cards.append(f"""<section class="shot"><div class="meta"><div class="no">{no}</div><div class="t">{t0} · {dur}</div><div class="cam">{html.escape(cam)}</div></div>
<div class="imgs">{figs}</div>
<div class="txt"><p class="act">{html.escape(act)}</p><p><b>她的注意力</b> {html.escape(att)}</p><p><b>声音</b> {html.escape(snd)}</p><p><b>后期叠加</b> {html.escape(ovl)}</p>{note}</div></section>""")

page = f"""<!doctype html><html lang="zh"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>零级斩杀 · 故事板 v3.1</title><style>
:root{{--bg:#f4f3f0;--card:#fff;--ink:#1d1d1f;--sub:#6b6b70;--acc:#b3263b}}
@media (prefers-color-scheme:dark){{:root{{--bg:#151517;--card:#1f1f23;--ink:#ececef;--sub:#9a9aa2;--acc:#e0566b}}}}
body{{margin:0;background:var(--bg);color:var(--ink);font-family:-apple-system,"PingFang SC","Hiragino Sans GB",sans-serif}}
header{{padding:24px 16px 8px;max-width:1400px;margin:auto}} h1{{margin:0 0 6px;font-size:26px}} header p{{margin:4px 0;color:var(--sub)}}
.shot{{display:grid;grid-template-columns:110px 1fr 300px;gap:14px;background:var(--card);margin:14px auto;max-width:1400px;padding:14px;border-radius:12px}}
.no{{font-size:34px;font-weight:800;color:var(--acc)}} .t,.cam{{color:var(--sub);font-size:14px;margin-top:4px}}
.imgs{{display:grid;grid-template-columns:1fr 1fr;gap:10px}} .pick{{position:relative;cursor:pointer}} .pick img{{width:100%;border-radius:8px;display:block;border:3px solid transparent}}
.pick input{{position:absolute;opacity:0}} .pick input:checked+img{{border-color:var(--acc)}} .pick span{{position:absolute;left:8px;top:8px;background:#000a;color:#fff;font-size:12px;padding:2px 6px;border-radius:4px}}
.note{{color:var(--acc);font-weight:600}} .act{{font-size:20px;font-weight:700;line-height:1.45;margin:0 0 10px}} .txt p{{margin:6px 0;font-size:14px;line-height:1.5}} .txt b{{color:var(--sub);font-weight:600;margin-right:6px}}
.bar{{position:sticky;bottom:0;background:var(--card);padding:12px 16px;display:flex;gap:12px;align-items:center;justify-content:center;box-shadow:0 -2px 12px #0002}}
button{{font-size:15px;padding:8px 16px;border-radius:8px;border:0;background:var(--acc);color:#fff;cursor:pointer}} #out{{color:var(--sub);font-size:13px}}
@media (max-width:900px){{.shot{{grid-template-columns:1fr}} .imgs{{grid-template-columns:1fr}}}}
</style></head><body><header><h1>《零级斩杀》故事板 v3.1</h1>
<p>28.8 秒 · 150 BPM · 18 小节。画面是 NovelAI 关键帧（还不会动），全息数字和字幕都是后期加。</p>
<p>红框是 Claude 预选的那张，可以改选；都不行就在聊天里说哪里不对。看完点最下面“复制我的选择”贴给我。</p></header>
{''.join(cards)}
<div class="bar"><button onclick="copySel()">复制我的选择</button><span id="out"></span></div>
<script>
function copySel(){{const r=[];document.querySelectorAll('.shot').forEach(s=>{{const n=s.querySelector('.no').textContent;const c=s.querySelector('input:checked');r.push(n+':'+(c?c.value:'都不行'))}});
const t='故事板选择 '+r.join(' ');try{{navigator.clipboard.writeText(t)}}catch(e){{}}document.getElementById('out').textContent=t+'（已复制，可直接贴给我）'}}
</script></body></html>"""
(ROOT / "board/storyboard-v31.html").write_text(page)
print("board/storyboard-v31.html", len(cards), "shots")
