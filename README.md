# AutoVlog：vlog / 短视频自动生成器

这个项目提供一个可直接运行的 CLI 工具：你把一批素材（视频/图片）喂进去，它会先判断是：

- 只能生成短视频
- 只能生成 vlog
- 两者都能生成（会同时生成）

并输出结果视频、vlog 字幕文件，以及可选 BGM 列表（内置 + 按风格在线搜索）。

## 主要能力（对应你的需求）

- 自动判断可生成类型：
  - 短视频：需要可视素材不少于 2 个，且有足够总时长用于拼成 15~60 秒。
  - vlog：需要更丰富素材（至少 4 个可视素材、总素材时长更高），以保证叙事连贯。
- vlog 生成：
  - 按素材时间顺序拼接（偏 vlog 叙事风格）。
  - 自动生成并压制字幕（同时保留 `vlog.srt` 字幕文件）。
- 短视频生成：
  - 成片时长控制在 15 秒~1 分钟。
  - 自动挑选“高能片段”并做节奏化切段，强化特点。
- BGM 选择：
  - 提供内置 BGM 候选。
  - 可按风格在线搜索更多候选（例如“清新vlog / 热血动感 / 城市感”）。
  - 你也可以直接指定一首本地音频作为 BGM 自动套用到成片。

## 环境要求

- Python >= 3.10
- `ffmpeg` / `ffprobe` 可执行

## 安装

在仓库根目录执行：

`pip install -e .`

## 使用方式

### 1) 直接生成（自动判定生成 vlog、短视频，或两者）

`autovlog --input /path/to/materials --output-dir /path/to/output --music-style 清新vlog`

### 2) 指定一首本地 BGM 自动套用

`autovlog --input /path/to/materials --output-dir /path/to/output --music-style 热血动感 --apply-bgm /path/to/bgm.mp3`

## 输出结构示例

`--output-dir` 下会产生：

- `vlog_subtitled.mp4`（若满足 vlog 条件）
- `short.mp4`（若满足短视频条件）
- `generation_report.json`（包含判断结果、输出文件路径、BGM 候选列表）
- `_work/.../vlog.srt`（vlog 字幕文件）

## 快速演示（自动造测试素材）

项目自带脚本可生成一组演示素材：

`python3 scripts/generate_demo_assets.py --output-dir ./test_media`

再执行：

`autovlog --input ./test_media --output-dir ./output_demo --music-style 清新vlog`

## 说明

- 在线 BGM 搜索默认使用公开音乐检索接口返回试听信息；若当前环境无外网，会自动退化为仅内置候选。
- 这个版本聚焦“可运行的自动剪辑基线”，后续可以继续加：
  - 镜头语义打分（人物/风景/运动强度）
  - Beat 对齐切点
  - 更丰富的 vlog 模板、转场和字幕样式
