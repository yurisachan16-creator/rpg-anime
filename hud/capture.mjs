#!/usr/bin/env node
// 逐帧截 HUD（透明底 PNG）：node hud/capture.mjs 输出目录 [起始帧 结束帧 | --frames 1,2,3] [--scale 1.5]
// --scale 1.5 = 按 1920×1080 截（页面仍按 1280×720 排版，字和线按 1.5 倍像素重新渲染，比放大清楚），给 1080p 母版用。
// 每帧 f0000.png = HUD；有磨砂玻璃面板的帧再截一张 m0000.png（只有面板形状），合成时用来模糊面板背后的画面。
// 没东西的帧不出图（顺手删掉旧图），rough_cut.py 的 overlay 会跳过这些帧。
import puppeteer from "puppeteer-core";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
const outDir = args[0];
if (!outDir) { console.error("用法：node hud/capture.mjs 输出目录 [起始帧 结束帧 | --frames 1,2,3]"); process.exit(1); }
let frames;
const si = args.indexOf("--scale");
const scale = si >= 0 ? +args[si + 1] : 1;
const fi = args.indexOf("--frames");
if (fi >= 0) frames = args[fi + 1].split(",").map(Number);
else { const a = +(args[1] ?? 0), b = +(args[2] ?? 690); frames = Array.from({ length: b - a + 1 }, (_, i) => a + i); }

const udd = fs.mkdtempSync(path.join(process.env.CLAUDE_JOB_DIR ? path.join(process.env.CLAUDE_JOB_DIR, "tmp") : os.tmpdir(), "hudcap-"));
const browser = await puppeteer.launch({
  executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  headless: true, userDataDir: udd,
  args: ["--hide-scrollbars", "--force-color-profile=srgb", "--font-render-hinting=none"],
});
const page = await browser.newPage();
await page.setViewport({ width: 1280, height: 720, deviceScaleFactor: scale });
await page.goto(pathToFileURL(path.join(here, "hud.html")).href, { waitUntil: "load" });
// 先把用到的字都渲染一遍，等系统字体加载完，免得第一帧用了替代字体
await page.evaluate(async () => {
  for (const f of [20, 80, 210, 300, 360, 420, 460, 640, 670]) window.renderFrame(f, false);
  await document.fonts.ready;
  await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
});
fs.mkdirSync(outDir, { recursive: true });
const clip = { x: 0, y: 0, width: 1280, height: 720 };
let n = 0, nm = 0;
const t0 = Date.now();
for (const f of frames) {
  const id = String(f).padStart(4, "0"), fp = path.join(outDir, `f${id}.png`), mp = path.join(outDir, `m${id}.png`);
  const r = await page.evaluate(f => window.renderFrame(f, false), f);
  if (!r.any) { fs.rmSync(fp, { force: true }); fs.rmSync(mp, { force: true }); continue; }
  await page.screenshot({ path: fp, omitBackground: true, clip });
  n++;
  if (r.glass) {
    await page.evaluate(f => window.renderFrame(f, true), f);
    await page.screenshot({ path: mp, omitBackground: true, clip });
    nm++;
  } else fs.rmSync(mp, { force: true });
}
await browser.close();
fs.rmSync(udd, { recursive: true, force: true });
console.log(`${n} 帧 HUD、${nm} 张玻璃遮罩 → ${outDir}（${((Date.now() - t0) / 1000).toFixed(1)} 秒）`);
