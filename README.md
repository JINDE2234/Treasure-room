# gamecut

面向游戏实况录像的**可扩展自动剪辑**工具：当前用 FFmpeg 做静音检测与片段拼接，后续可继续加「高光」「死亡回放」「固定片头片尾」等检测器。

## 依赖

- Python 3.10+
- 系统已安装 `ffmpeg` 与 `ffprobe`（在 PATH 中可执行）

## 安装

```bash
pip install -e .
```

## 用法

```bash
# 预览剪辑计划（JSON：保留的时间段）
gamecut plan 输入.mp4

# 导出剪辑后视频
gamecut run 输入.mp4 输出.mp4
```

## 环境变量（可选，前缀 `GAMECUT_`）

| 变量 | 说明 | 默认 |
|------|------|------|
| `GAMECUT_SILENCE_NOISE_DB` | 静音判定阈值（dB，越小越严格） | -35 |
| `GAMECUT_SILENCE_MIN_SEC` | 连续静音至少多少秒才剪掉 | 1.0 |
| `GAMECUT_SILENCE_PAD_BEFORE` / `AFTER` | 静音段前后留白（秒） | 0.15 |
| `GAMECUT_INTRO_SEC` / `OUTRO_SEC` | 固定去掉片头/片尾时长（秒） | 0 |

## 扩展方式

在 `gamecut/detectors/` 实现 `CutDetector`，在 `detect_remove` 中返回要**删除**的时间段；`planner` 会合并后与全长做差得到保留片段。把新检测器挂到 `cli.py` 的 `_default_detectors` 即可。
