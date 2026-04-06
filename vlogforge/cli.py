from __future__ import annotations

import argparse
import sys
from pathlib import Path

from vlogforge.pipeline import RunConfig, run_pipeline_cli_compat


def _repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def main(argv: list[str] | None = None) -> None:
    argv = argv if argv is not None else sys.argv[1:]
    root = _repo_root()
    default_presets = root / "config" / "bgm_presets.json"
    default_lib = root / "bgm_library"
    default_out = root / "output"

    p = argparse.ArgumentParser(
        description="从素材自动生成 vlog（时间线+字幕）与/或 15–60 秒短视频（跳剪）。需要系统已安装 ffmpeg/ffprobe。"
    )
    p.add_argument(
        "inputs",
        nargs="+",
        help="素材文件或文件夹路径（视频/图片/音频）",
    )
    p.add_argument("--out-dir", type=Path, default=default_out, help="输出目录")
    p.add_argument("--presets", type=Path, default=default_presets, help="配乐预设 JSON")
    p.add_argument("--bgm-library", type=Path, default=default_lib, help="本地配乐库目录")
    p.add_argument(
        "--bgm-index",
        type=int,
        default=None,
        help="从本地配乐库按文件名排序后选择第 N 个（0 起）",
    )
    p.add_argument("--bgm-path", type=Path, default=None, help="直接指定配乐文件路径")
    p.add_argument(
        "--style",
        type=str,
        default=None,
        help="中文风格关键词（如：轻松、抖音、电影感）；将尝试联网检索（需 FREESOUND_API_KEY）",
    )
    p.add_argument("--plan-only", action="store_true", help="只分析可否生成，不导出视频")
    p.add_argument("--short-seconds", type=float, default=None, help="短视频目标时长（默认按素材自动落在 15–60s）")
    p.add_argument("--no-bgm", action="store_true", help="不混入配乐")
    p.add_argument("--mute-vlog-voice", action="store_true", help="vlog 中压低/静音原片人声，仅保留配乐")
    p.add_argument("--width", type=int, default=1280)
    p.add_argument("--height", type=int, default=720)

    args = p.parse_args(argv)
    paths = [Path(x) for x in args.inputs]
    cfg = RunConfig(
        input_paths=paths,
        out_dir=args.out_dir,
        presets_path=args.presets,
        bgm_library=args.bgm_library,
        bgm_index=args.bgm_index,
        bgm_path=args.bgm_path,
        style=args.style,
        plan_only=args.plan_only,
        short_seconds=args.short_seconds,
        no_bgm=args.no_bgm,
        mute_vlog_voice=args.mute_vlog_voice,
        width=args.width,
        height=args.height,
    )
    try:
        run_pipeline_cli_compat(cfg)
    except (ValueError, FileNotFoundError, IndexError) as e:
        raise SystemExit(str(e)) from e


if __name__ == "__main__":
    main()
