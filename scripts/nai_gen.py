#!/usr/bin/env python3
"""NovelAI 生图客户端（仅标准库）。token 只从文件读取，绝不打印、绝不写入日志。

用法:
  nai_gen.py balance
  nai_gen.py probe MODEL              # 用非法尺寸探测模型名是否存在，不消耗点数
  nai_gen.py gen ... --image base.png --strength 0.55   # 以图改图
  nai_gen.py gen --name N01 --prompt-file p.txt --char "girl, rumia" --uc-file uc.txt \
             [--w 1216 --h 832 --steps 28 --scale 5 --seed 123 --model MODEL --reserve 200]
"""
import argparse, base64, csv, datetime, io, json, os, pathlib, random, sys, urllib.error, urllib.request, zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
TOKEN = pathlib.Path.home() / ".config/novelai/token"
LEDGER = ROOT / "logs/nai_ledger.csv"
OUT = ROOT / "assets/nai"
UA = "rpg-anime/0.1"


def token():
    t = TOKEN.read_text().strip()
    if not t:
        sys.exit("token 文件为空")
    return t


def req(url, body=None):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Authorization": "Bearer " + token(), "User-Agent": UA}
    if data is not None:
        headers["Content-Type"] = "application/json"
    r = urllib.request.Request(url, data=data, headers=headers)
    return urllib.request.urlopen(r, timeout=180)


def balance():
    d = json.load(req("https://text.novelai.net/user/subscription"))
    s = d.get("trainingStepsLeft") or {}
    return {"tier": d.get("tier"), "active": d.get("active"),
            "anlas": (s.get("fixedTrainingStepsLeft") or 0) + (s.get("purchasedTrainingSteps") or 0)}


def ref_b64(path):
    """精确参考（Precise Reference）用的参考图：按比例缩放后居中贴到黑底 1024x1536 / 1536x1024 / 1472x1472，转纯 base64 PNG。"""
    from PIL import Image  # 只有用参考图时才需要 Pillow
    im = Image.open(path).convert("RGB"); W, H = im.size
    tw, th = min([(1024, 1536), (1536, 1024), (1472, 1472)], key=lambda s: abs(s[0] / s[1] - W / H))
    s = min(tw / W, th / H); im = im.resize((round(W * s), round(H * s)), Image.LANCZOS)
    c = Image.new("RGB", (tw, th)); c.paste(im, ((tw - im.width) // 2, (th - im.height) // 2))
    b = io.BytesIO(); c.save(b, "PNG"); return base64.b64encode(b.getvalue()).decode()


def payload(a, prompt, char, uc, seed):
    chars = [(c, x, y) for c, x, y in ((char, a.cx, a.cy), (getattr(a, "char2", ""), getattr(a, "cx2", 0.5), getattr(a, "cy2", 0.5)),
                                       (getattr(a, "char3", ""), getattr(a, "cx3", 0.5), getattr(a, "cy3", 0.5))) if c]
    coords = len(chars) > 1 or (a.cx, a.cy) != (0.5, 0.5)
    return {"input": prompt, "model": a.model, "action": "generate", "parameters": {
        "params_version": 3, "width": a.w, "height": a.h, "scale": a.scale,
        "sampler": "k_euler_ancestral", "noise_schedule": "karras", "steps": a.steps,
        "n_samples": 1, "ucPreset": 4, "qualityToggle": False, "seed": seed,
        "cfg_rescale": 0, "negative_prompt": uc,
        "characterPrompts": [{"prompt": c, "uc": "", "center": {"x": x, "y": y}, "enabled": True} for c, x, y in chars],
        "v4_prompt": {"use_coords": coords, "use_order": True, "caption": {
            "base_caption": prompt,
            "char_captions": [{"char_caption": c, "centers": [{"x": x, "y": y}]} for c, x, y in chars]}},
        "v4_negative_prompt": {"legacy_uc": False, "caption": {
            "base_caption": uc,
            "char_captions": [{"char_caption": "", "centers": [{"x": x, "y": y}]} for c, x, y in chars]}},
    }}


def add_ref(body, a):
    if not getattr(a, "ref", None):
        return body
    p = body["parameters"]
    p["director_reference_images"] = [ref_b64(a.ref)]
    p["director_reference_descriptions"] = [{"use_coords": False, "use_order": False, "legacy_uc": False,
                                             "caption": {"base_caption": a.ref_type, "char_captions": []}}]
    p["director_reference_strength_values"] = [a.ref_strength]
    p["director_reference_secondary_strength_values"] = [a.ref_secondary]
    p["director_reference_information_extracted"] = [1.0]
    return body


def add_img2img(body, a):
    """以图改图：底图缩放到出图尺寸，strength 越高改得越多（0.5 左右保构图、能加人）。"""
    if not getattr(a, "image", None):
        return body
    from PIL import Image
    im = Image.open(a.image).convert("RGB").resize((a.w, a.h), Image.LANCZOS)
    b = io.BytesIO(); im.save(b, "PNG")
    body["action"] = "img2img"
    p = body["parameters"]
    p["image"] = base64.b64encode(b.getvalue()).decode()
    p["strength"] = a.strength; p["noise"] = a.noise; p["extra_noise_seed"] = p["seed"]
    return body


def post(body):
    return req("https://image.novelai.net/ai/generate-image", body)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("balance")
    p = sub.add_parser("probe"); p.add_argument("model")
    g = sub.add_parser("gen")
    g.add_argument("--name", required=True); g.add_argument("--prompt-file", required=True)
    g.add_argument("--char", default=""); g.add_argument("--uc-file", required=True)
    g.add_argument("--w", type=int, default=1216); g.add_argument("--h", type=int, default=832)
    g.add_argument("--steps", type=int, default=28); g.add_argument("--scale", type=float, default=5)
    g.add_argument("--seed", type=int); g.add_argument("--model", required=True)
    g.add_argument("--reserve", type=int, default=200)
    g.add_argument("--ref", help="精确参考：角色定稿图路径（每张约加 5 点）")
    g.add_argument("--ref-type", default="character", choices=["character", "style", "character&style"])
    g.add_argument("--ref-strength", type=float, default=1.0); g.add_argument("--ref-secondary", type=float, default=0.0)
    g.add_argument("--image", help="以图改图的底图路径"); g.add_argument("--strength", type=float, default=0.55)
    g.add_argument("--noise", type=float, default=0.0)
    g.add_argument("--cx", type=float, default=0.5); g.add_argument("--cy", type=float, default=0.5)  # 人物在画面里的位置（0–1）
    g.add_argument("--char2", default=""); g.add_argument("--cx2", type=float, default=0.5); g.add_argument("--cy2", type=float, default=0.5)  # 第二个角色
    g.add_argument("--char3", default=""); g.add_argument("--cx3", type=float, default=0.5); g.add_argument("--cy3", type=float, default=0.5)  # 第三个角色
    a = ap.parse_args()

    if a.cmd == "balance":
        print(json.dumps(balance(), ensure_ascii=False)); return
    if a.cmd == "probe":
        # steps=0 必然非法，不会真正生成。对照假模型名的报错来判断模型名是否存在。
        a2 = argparse.Namespace(model=a.model, w=1024, h=1024, scale=5, steps=0, cx=0.5, cy=0.5)
        try:
            post(payload(a2, "x", "", "", 1)); print("意外成功")
        except urllib.error.HTTPError as e:
            print(e.code, e.read().decode(errors="replace")[:300])
        return

    before = balance()["anlas"]
    if before < a.reserve:
        sys.exit(f"预算保护：余额 {before} 低于保留线 {a.reserve}，停止")
    prompt = pathlib.Path(a.prompt_file).read_text().strip()
    uc = pathlib.Path(a.uc_file).read_text().strip()
    seed = a.seed if a.seed is not None else random.randrange(2**32)
    try:
        resp = post(add_img2img(add_ref(payload(a, prompt, a.char, uc, seed), a), a))
    except urllib.error.HTTPError as e:
        sys.exit(f"HTTP {e.code}: {e.read().decode(errors='replace')[:400]}")
    z = zipfile.ZipFile(io.BytesIO(resp.read()))
    OUT.mkdir(parents=True, exist_ok=True)
    out = OUT / f"{a.name}-s{seed}.png"
    out.write_bytes(z.read(z.namelist()[0]))
    after = balance()["anlas"]
    new = not LEDGER.exists()
    with LEDGER.open("a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["time", "name", "model", "w", "h", "steps", "seed", "cost", "balance", "file"])
        w.writerow([datetime.datetime.now().isoformat(timespec="seconds"), a.name, a.model, a.w, a.h, a.steps, seed, before - after, after, out.name])
    print(f"OK {out.name} cost={before-after} balance={after}")


if __name__ == "__main__":
    main()
