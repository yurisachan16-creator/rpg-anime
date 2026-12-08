# 零级斩杀 — 原创日式 TV 动画风 AI 短片（30 秒样片）

全息 RPG 里刀枪不入的守关 Boss「黑曜巨像」，唯一的破局手段是「典当祭坛」：永久烧掉自己的等级和技能，换一瞬间的爆发，烧了就回不来。99 级剑士凛音先烧到 50 级，一剑劈上去被弹开、剑也裂了；她把等级一口气烧到 1 级，劈出最后一刀。

分镜脚本见 [docs/script-v3.1.md](docs/script-v3.1.md)。长版（2–3 分钟，制作中）的故事大纲见 [docs/long-outline-v2.md](docs/long-outline-v2.md)。

这个仓库是**制作过程的备份**：分镜、提示词、剪辑表、全息界面（HUD）页面、音效合成和合成脚本。视频、音乐、音效音频、生成图片、模型都不在仓库里（见文末「不包含的内容」）。

## 成片规格

- 28.8 秒，11 镜，691 帧，24 fps；发布版 1920×1080
- 配乐 150 BPM，切点吸附在拍子上（第 k 拍 = 第 9.6k 帧）
- 日语台词，中文字幕；等级标签、典当条、日期卡、首杀卡等全息界面逐帧叠加
- 26 个音效全部用程序合成，没有采样

## 制作流程

1. **企划与分镜**：Gemini 提了四个方向，选中《零级斩杀》（[docs/ideas/neon-v1.md](docs/ideas/neon-v1.md)）。分镜脚本从 v1 改到 v3.1，每版都请 Gemini 审稿（[docs/ideas/](docs/ideas/)、[docs/briefs/](docs/briefs/)）。
2. **设定与关键帧**：NovelAI Diffusion 5。客户端 [scripts/nai_gen.py](scripts/nai_gen.py)，提示词在 [prompts/nai/](prompts/nai/)（settei 设定、kf 关键帧、c5v2 打击镜头关键帧），选用的种子在 [docs/keyframes-picked.json](docs/keyframes-picked.json)。
3. **动画**：MiniMax H3 首帧图生视频（ComfyUI 官方蓝图的 Turbo 路线，8 步），每镜 3 个种子人工挑选。任务包和逐镜提示词在 [scripts/h3_jobs.py](scripts/h3_jobs.py)，提示词只写画面里看得见的动作和声音。C2 用 Google Flow 生成。
4. **打击镜头**：[scripts/impact_cut.py](scripts/impact_cut.py) 把关键帧做成蓄力、闪白、反色冲击帧、顿帧、集中线，再接上 H3 视频（C1 砸地、C5 被弹开、C9 上撩斩）。
5. **撮影**：[scripts/satsuei.py](scripts/satsuei.py) 把不同模型出的 11 个镜头统一成同一种画面质感（色调、柔光、颗粒），由 Codex 按 [docs/briefs/codex-satsuei.md](docs/briefs/codex-satsuei.md) 编写。
6. **剪辑**：剪辑表 [docs/edl-v2.json](docs/edl-v2.json)，[scripts/rough_cut.py](scripts/rough_cut.py) 负责裁切、拼接、叠 HUD、混音和限幅。
7. **配乐**：Google Flow Music 生成 150 BPM 的整曲，[scripts/music_analyze.py](scripts/music_analyze.py) 测拍，[scripts/music_edit.py](scripts/music_edit.py) 按小节重排对上画面（[docs/music-v1.json](docs/music-v1.json)）；台词处配乐压低 6 dB；C9 出剑那两秒音乐全停，只剩剑鸣。
8. **全息界面与字幕**：[hud/hud.html](hud/hud.html) 按帧号渲染（`renderFrame(f)`），[hud/capture.mjs](hud/capture.mjs) 用 Chrome 逐帧截透明 PNG，外加玻璃面板的遮罩（合成时模糊面板背后的画面）。标签跟人物走的点跟踪数据在 `hud/track-*.json`（[scripts/track_points.py](scripts/track_points.py)）。
9. **音效**：[scripts/sfx_synth.py](scripts/sfx_synth.py) 合成玻璃碎裂、心跳、界面提示音、典当计数、剑鸣、首杀钟声等；[scripts/sfx_levels.py](scripts/sfx_levels.py) 用 A 计权量每个音效在混音里比其余声音响多少，按数字调音量。
10. **1080p 母版**：[scripts/hd_master.py](scripts/hd_master.py)。Real-ESRGAN anime_6B 超分后只取高频（线条），低频（色调、柔光）取原片放大，再按原片测出的强度补颗粒；HUD 按 1080p 重新截图后叠上。
11. **封面**：[hud/cover.html](hud/cover.html) + [hud/cover.mjs](hud/cover.mjs)，同一套版式出 B 站 16:10 和 16:9 两种尺寸。

整个流程由 Claude Code 编排执行。

## 复现须知

- Python 脚本用 uv 临时装依赖，例如 `uv run --with numpy --with scipy --with pillow python scripts/sfx_synth.py`；1080p 母版还要 `--with torch --with spandrel`。
- ffmpeg 要在 PATH 里。
- NovelAI：令牌放在 `~/.config/novelai/token`（脚本只读文件，不打印）。
- HUD 和封面截图：`cd hud && npm install`（puppeteer-core），用本机 Google Chrome。HUD 用 macOS 自带的 PingFang SC、Avenir Next Condensed；封面另需 Noto Sans SC 可变字重，放在 `assets/fonts/NotoSansSC.ttf`。
- 超分权重 `RealESRGAN_x4plus_anime_6B.pth` 放在 `assets/models/realesrgan/`。
- H3 在自己的 GPU 服务器上用 ComfyUI 跑，服务器端的排队脚本和连接配置不在仓库里。

## 不包含的内容

- 视频：H3、Flow 原片，各版剪辑和成片
- 音频：配乐、台词、合成出来的音效文件（可以用 `scripts/sfx_synth.py` 重新生成）
- NovelAI 生成的设定图和关键帧、模型权重、字体文件
- 制作现场记录页（`board/`）、服务器脚本和连接配置
