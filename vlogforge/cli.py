from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from vlogforge.analyze import collect_inputs
from vlogforge.bgm import discover_library_bgm, load_presets, match_preset_by_style
from vlogforge.plan import plan_generation
from vlogforge.render import render_timeline
from vlogforge.search_bgm import build_queries_for_preset, freesound_search_first_download
from vlogforge.srt import segments_to_srt
from vlogforge.timeline import build_short_segments, build_vlog_segments


def _repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def _pick_target_short_duration(total: float) -> float:
    # Prefer ~40% of material, clamped to platform window
    target = total * 0.42
    return max(15.0, min(60.0, target))


def _resolve_bgm(
    *,
    presets_path: Path,
    library_dir: Path,
    bgm_index: int | None,
    bgm_path: Path | None,
    style: str | None,
    download_dir: Path,
) -> Path | None:
    presets = load_presets(presets_path)
    lib = discover_library_bgm(library_dir)
    candidates: list[Path] = [c.path for c in lib]

    if bgm_path:
        p = bgm_path.expanduser().resolve()
        if not p.exists():
            raise SystemExit(f"配乐文件不存在: {p}")
        return p

    if bgm_index is not None:
        if bgm_index < 0 or bgm_index >= len(candidates):
            raise SystemExit(
                f"bgm-index 超出范围（0–{max(len(candidates) - 1, 0)}）。"
                f"请将音频放入 {library_dir} 或使用 --bgm-path。"
            )
        return candidates[bgm_index]

    if style:
        pid = match_preset_by_style(presets, style)
        preset = next((p for p in presets if p.get("id") == pid), None) if pid else None
        if not preset:
            print("未匹配到预设风格，尝试用 Freesound 搜索首个查询词…", file=sys.stderr)
            preset = presets[0] if presets else None
        if preset:
            for q in build_queries_for_preset(preset):
                got = freesound_search_first_download(q, download_dir)
                if got:
                    print(f"已下载候选配乐: {got}", file=sys.stderr)
                    return got
        print("风格检索未获得文件（可设置 FREESOUND_API_KEY 或放入 bgm_library/）。", file=sys.stderr)

    return None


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
    clips = collect_inputs(paths)
    if not clips:
        raise SystemExit("未找到支持的素材（mp4/mov/jpg/png/mp3 等）")

    plan = plan_generation(clips)
    print(
        json.dumps(
            {
                "can_vlog": plan.can_vlog,
                "can_short": plan.can_short,
                "total_duration_sec": round(plan.total_duration_sec, 2),
                "clip_count": plan.clip_count,
                "reason_vlog": plan.reason_vlog,
                "reason_short": plan.reason_short,
            },
            ensure_ascii=False,
            indent=2,
        )
    )

    lib = discover_library_bgm(args.bgm_library)
    if lib:
        print("\n本地配乐选项（配合 --bgm-index N）：", file=sys.stderr)
        for i, c in enumerate(lib):
            print(f"  [{i}] {c.path.name}", file=sys.stderr)
    else:
        print(f"\n本地配乐库为空：{args.bgm_library}（放入 mp3/wav 即可多选）", file=sys.stderr)

    if args.plan_only:
        return

    bgm: Path | None = None
    if not args.no_bgm:
        bgm = _resolve_bgm(
            presets_path=args.presets,
            library_dir=args.bgm_library,
            bgm_index=args.bgm_index,
            bgm_path=args.bgm_path,
            style=args.style,
            download_dir=args.out_dir / "_downloads",
        )
        if bgm:
            print(f"使用配乐: {bgm}", file=sys.stderr)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    size = (args.width, args.height)

    if plan.can_vlog:
        segs = build_vlog_segments(clips)
        srt_path = args.out_dir / "vlog_subtitles.srt"
        segments_to_srt(segs, srt_path)
        out_v = args.out_dir / "vlog_chronological.mp4"
        render_timeline(
            segs,
            out_v,
            bgm=bgm,
            srt_path=srt_path,
            size=size,
            mute_source_audio=args.mute_vlog_voice,
        )
        print(f"已生成 vlog: {out_v}", file=sys.stderr)

    if plan.can_short:
        total = plan.total_duration_sec
        target = args.short_seconds if args.short_seconds is not None else _pick_target_short_duration(total)
        target = max(15.0, min(60.0, target))
        segs = build_short_segments(clips, target)
        out_s = args.out_dir / f"short_punchy_{int(target)}s.mp4"
        render_timeline(
            segs,
            out_s,
            bgm=bgm,
            srt_path=None,
            size=size,
            mute_source_audio=False,
        )
        print(f"已生成短视频: {out_s}", file=sys.stderr)

    if not plan.can_vlog and not plan.can_short:
        raise SystemExit("当前素材无法生成 vlog 或短视频，请补充更多片段或更长时长。")


if __name__ == "__main__":
    main()
