# Gameplay Highlight Studio

一个面向游戏实况/录播视频的自动剪辑原型。

当前版本先解决最核心的问题：**把一段长视频自动切成高光片段**，并可选择拼成一个 highlight reel。它不是一次性定死的成品，而是一个方便持续迭代的基础工程。

## 这版已经能做什么

- 输入一个或多个本地游戏视频
- 读取视频时长、音频轨和画面信息
- 用两类简单但实用的启发式规则找高光：
  - **音量波动**：爆炸、喊叫、集火、胜利音效等
  - **画面变化**：高速移动、战斗、转场、密集动作
- 将高光窗口自动合并成可剪辑片段
- 导出多个短视频片段
- 可选地把所有片段再拼成一个 `highlight_reel.mp4`
- 输出 `segments.json` 方便后续接入 UI、数据库或人工复核流程

## 为什么先这样做

你提到“我也不知道要什么功能，需要不断完善”，所以第一版不能做成难以修改的黑盒。

这个仓库现在采用的是**可扩展的 MVP 结构**：

- `analysis.py`：负责分析音频和画面
- `segments.py`：负责从分数生成片段
- `media.py`：负责和 `ffmpeg/ffprobe` 交互
- `config.py`：负责读取配置
- `cli.py`：负责命令行入口

后续要加新功能时，可以直接继续往这几个模块里扩，不需要重写整个项目。

## 运行要求

- Python 3.12+
- `ffmpeg`
- `ffprobe`

## 快速开始

### 0. 启动桌面界面（推荐）

安装依赖后，直接启动桌面版：

```bash
python3 -m gameplay_highlight_studio gui
```

或者：

```bash
gameclip-gui
```

打开窗口后，你可以：

- 直接把视频文件拖进窗口
- 也可以把一个包含多个录像的文件夹拖进去
- 程序会自动开始分析并导出高光
- 窗口里会实时显示处理日志、识别出的片段数量、输出目录

当前桌面版已经支持：

- 拖拽导入视频/目录
- 自动开始剪辑
- 自定义输出目录
- 选择配置文件
- 打开输出目录
- 后台线程处理，避免界面卡死

### 1. 查看分析结果

```bash
python3 -m gameplay_highlight_studio plan /path/to/video.mp4
```

或者分析一个目录：

```bash
python3 -m gameplay_highlight_studio plan /path/to/videos
```

运行后会：

- 在终端打印识别出的片段时间段
- 在 `output/<视频名>/segments.json` 里写出结构化结果

### 2. 直接导出高光片段

```bash
python3 -m gameplay_highlight_studio render /path/to/video.mp4
```

导出后默认会得到：

```text
output/
  your_video/
    01_your_video_highlight.mp4
    02_your_video_highlight.mp4
    ...
    highlight_reel.mp4
    segments.json
```

如果不想拼总集：

```bash
python3 -m gameplay_highlight_studio render /path/to/video.mp4 --no-reel
```

## 使用配置文件

可以复制 `config.example.toml`，根据你的游戏类型做调参：

```bash
python3 -m gameplay_highlight_studio render /path/to/video.mp4 --config config.example.toml
```

可以调的重点包括：

- 分析帧率
- 分析分辨率
- 音量权重 / 画面权重
- 最低高光阈值
- 每段高光的最小时长 / 最长时长
- 片段之间的合并间隔

## 当前算法思路

第一版没有上重型 AI，而是优先保证“能跑通、能调参、能继续演进”。

流程如下：

1. 使用 `ffprobe` 读取视频基础信息
2. 使用 `ffmpeg` 抽取单声道 PCM 音频，按时间窗口计算 RMS
3. 使用 `ffmpeg` 抽取低分辨率灰度帧，计算相邻帧差异
4. 将音频分数和运动分数分别归一化
5. 根据权重合成高光分数
6. 把高于阈值的窗口合并为片段
7. 自动补足最小时长、裁剪超长片段
8. 调用 `ffmpeg` 导出视频

## 建议的下一步功能

如果你想把它逐步做成真正可用的软件，我建议优先按下面顺序继续扩：

### 第二阶段：提高准确度

- 不同游戏类型预设
  - FPS
  - MOBA
  - 赛车
  - 生存建造
- 场景切换检测
- 人声/尖叫/欢呼识别
- 更稳定的片段评分策略
- 去除片头、黑屏、菜单界面

### 第三阶段：提升可用性

- 桌面 GUI（当前已提供 PySide6 桌面版）
- 拖拽导入视频（当前已支持）
- 预览时间线
- 一键勾选/删除误判片段
- 批量处理整个录播目录

### 第四阶段：更像“智能剪辑软件”

- 字幕识别（ASR）
- 击杀提示 / HUD 事件识别
- OCR 读取比分、存活人数、击杀信息
- 自动加片头片尾
- 自动加背景音乐
- 自动套模板导出短视频比例（16:9 / 9:16）
- 发布到 B 站 / YouTube / 抖音前的导出预设

## 测试

运行基础单元测试：

```bash
python3 -m unittest discover -s tests
```

## 当前定位

这不是“最终版本”，而是一个**已经能运行、并且很适合不断完善的自动剪辑基础版**。

如果你愿意，我下一轮可以继续在这个基础上帮你往任意一个方向深入，例如：

- 做成**桌面图形界面**
- 增加**击杀/团战识别**
- 加入**字幕和语音识别**
- 做成**批量自动处理整个录像文件夹**
