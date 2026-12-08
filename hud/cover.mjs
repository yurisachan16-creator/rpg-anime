#!/usr/bin/env node
// 封面三尺寸：node hud/cover.mjs 背景图 输出目录 [--q "px=58%&ty=6vh"]
// 背景图用 1080p 母版里不带 HUD 的画面帧（hd_master.py 的 pic 层），版式在 hud/cover.html。
// 出 cover-1920x1080.png、cover-bilibili-1146x717.png（B 站 16:10）、cover-youtube-1280x720.jpg。
import puppeteer from "puppeteer-core";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const [bg, outDir] = process.argv.slice(2);
if (!bg || !outDir) { console.error("用法：node hud/cover.mjs 背景图 输出目录 [--q 额外参数]"); process.exit(1); }
const qi = process.argv.indexOf("--q");
const extra = qi >= 0 ? "&" + process.argv[qi + 1] : "";
const SIZES = [
  { name: "cover-1920x1080.png", w: 1920, h: 1080, q: "" },
  { name: "cover-bilibili-1146x717.png", w: 1146, h: 717, q: "px=62%" },  // 16:10 比 16:9 窄，左右各裁一点，人物偏右所以多裁左边
  { name: "cover-youtube-1280x720.jpg", w: 1280, h: 720, q: "" },
];

const udd = fs.mkdtempSync(path.join(process.env.CLAUDE_JOB_DIR ? path.join(process.env.CLAUDE_JOB_DIR, "tmp") : os.tmpdir(), "cover-"));
const browser = await puppeteer.launch({
  executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  headless: true, userDataDir: udd,
  args: ["--hide-scrollbars", "--force-color-profile=srgb", "--font-render-hinting=none", "--allow-file-access-from-files"],
});
const page = await browser.newPage();
fs.mkdirSync(outDir, { recursive: true });
for (const s of SIZES) {
  await page.setViewport({ width: s.w, height: s.h, deviceScaleFactor: 1 });
  const url = pathToFileURL(path.join(here, "cover.html")).href + "?bg=" + encodeURIComponent(pathToFileURL(path.resolve(bg)).href) + (s.q ? "&" + s.q : "") + extra;
  await page.goto(url, { waitUntil: "load" });
  await page.evaluate(async () => {
    await document.fonts.ready;
    const img = document.getElementById("bg");
    if (!img.complete) await new Promise(r => { img.onload = r; img.onerror = r; });
    await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
  });
  const ok = await page.evaluate(() => document.getElementById("bg").naturalWidth > 0 && document.fonts.check('900 40px "Noto Sans SC V"', "零级斩杀"));
  if (!ok) throw new Error("背景图或字体没加载上：" + s.name);
  const fp = path.join(outDir, s.name);
  await page.screenshot(s.name.endsWith(".jpg") ? { path: fp, type: "jpeg", quality: 92 } : { path: fp });
  console.log("→", fp);
}
await browser.close();
fs.rmSync(udd, { recursive: true, force: true });
