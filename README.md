# VlogForge

命令行工具：把一批视频 / 图片 / 音频素材自动拼成 **vlog**（按时间顺序、带字幕）和/或 **15–60 秒短视频**（跳剪节奏）。依赖本机已安装的 **ffmpeg** 与 **ffprobe**。

## 快速开始

### 不想在电脑里安装？用网页版（推荐）

视频处理必须在 **服务器** 上跑（浏览器里没法装 ffmpeg），所以「纯静态网页」无法完成导出成片。做法是：**把应用部署到免费云端**，你只负责打开链接、在网页里上传。

1. 把本仓库推到你的 GitHub（或 Fork）。
2. 打开 [Streamlit Community Cloud](https://streamlit.io/cloud)，用 GitHub 登录，**New app**。
3. Repository 选这个仓库，**Main file path** 填：`streamlit_app.py`。
4. 保存后等待构建；云端会通过根目录的 `packages.txt` 安装 **ffmpeg**，通过 `requirements.txt` 安装依赖。
5. 部署完成后会给你一个 **`https://xxx.streamlit.app`** 链接，在任意设备浏览器打开即可 **拖拽上传**，无需在你本机安装 Python。

说明：免费档有资源与上传大小限制；大文件可改用下面「本地界面」。

### 图形界面（本机运行）

安装 Web 依赖后启动本地页面，支持 **拖拽 / 多文件上传**、预览与下载成片：

```bash
pip install -e ".[ui]"
vlogforge-web
# 或：streamlit run vlogforge/web_app.py
```

浏览器打开终端里提示的地址（一般为 `http://localhost:8501`）。

### 命令行

```bash
python3 -m vlogforge.cli ./我的素材夹 --out-dir ./output
```

- 会先打印 JSON，说明当前素材 **能否做 vlog**、**能否做短视频**；两者皆可时会 **各导出一条**。
- vlog 输出：`output/vlog_chronological.mp4`，字幕：`output/vlog_subtitles.srt`。
- 短视频输出：`output/short_punchy_XXs.mp4`（时长在 15–60 秒之间，按总素材长度估算）。

仅分析、不渲染：

```bash
python3 -m vlogforge.cli ./素材 --plan-only
```

## 配乐（多选）

1. **本地曲库（推荐）**：把若干 `.mp3` / `.wav` 等放进仓库下的 `bgm_library/`，运行时会列出索引；用 `--bgm-index N` 选用第 N 首。
2. **直接指定文件**：`--bgm-path /path/to/track.mp3`
3. **按风格尝试联网检索**：`--style 轻松` 或 `--style 抖音` 等（中文关键词）。需在环境变量中设置 `FREESOUND_API_KEY`，工具会按 `config/bgm_presets.json` 里的查询词从 Freesound 拉取 **预览音频**（请自行确认授权与使用范围）。

禁用配乐：`--no-bgm`

## vlog 人声

若希望 vlog **几乎只听 BGM**（原片人声/环境声静音）：`--mute-vlog-voice`

## 说明

- **时间顺序**：优先使用文件元数据里的创建时间；缺失时退回文件修改时间。
- **字幕**：当前按「每个片段文件名」生成简单卡片式字幕，便于日常 vlog 观感；若要口播逐字稿，需另行接入语音识别（ASR）模块。
- **短视频剪辑**：在素材间做 **随机起剪点 + 多变片段长度** 的跳剪，突出节奏感；若要严格「抖音爆款」模板，可在此基础上再叠加转场、贴纸、文案层（本版本聚焦自动拼接与 BGM）。
