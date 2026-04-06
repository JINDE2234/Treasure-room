from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

from vlogforge.analyze import collect_inputs
from vlogforge.bgm import discover_library_bgm, load_presets, match_preset_by_style
from vlogforge.plan import GenerationPlan, plan_generation
from vlogforge.render import render_timeline
from vlogforge.search_bgm import build_queries_for_preset, freesound_search_first_download
from vlogforge.srt import segments_to_srt
from vlogforge.timeline import build_short_segments, build_vlog_segments


def pick_target_short_duration(total: float) -> float:
    target = total * 0.42
    return max(15.0, min(60.0, target))


def resolve_bgm(
    *,
    presets_path: Path,
    library_dir: Path,
    bgm_index: int | None,
    bgm_path: Path | None,
    style: str | None,
    download_dir: Path,
    log: list[str],
) -> Path | None:
    presets = load_presets(presets_path)
    lib = discover_library_bgm(library_dir)
    candidates: list[Path] = [c.path for c in lib]

    if bgm_path:
        p = bgm_path.expanduser().resolve()
        if not p.exists():
            raise FileNotFoundError(f"配乐文件不存在: {p}")
        return p

    if bgm_index is not None:
        if bgm_index < 0 or bgm_index >= len(candidates):
            raise IndexError(
                f"bgm-index 超出范围（0–{max(len(candidates) - 1, 0)}）。"
                f"请将音频放入 {library_dir} 或使用自定义配乐。"
            )
        return candidates[bgm_index]

    if style:
        pid = match_preset_by_style(presets, style)
        preset = next((p for p in presets if p.get("id") == pid), None) if pid else None
        if not preset:
            log.append("未匹配到预设风格，尝试用 Freesound 搜索首个查询词…")
            preset = presets[0] if presets else None
        if preset:
            for q in build_queries_for_preset(preset):
                got = freesound_search_first_download(q, download_dir)
                if got:
                    log.append(f"已下载候选配乐: {got}")
                    return got
        log.append("风格检索未获得文件（可设置 FREESOUND_API_KEY 或放入 bgm_library/）。")

    return None


def plan_to_dict(plan: GenerationPlan) -> dict:
    return {
        "can_vlog": plan.can_vlog,
        "can_short": plan.can_short,
        "total_duration_sec": round(plan.total_duration_sec, 2),
        "clip_count": plan.clip_count,
        "reason_vlog": plan.reason_vlog,
        "reason_short": plan.reason_short,
    }


@dataclass
class RunConfig:
    input_paths: list[Path]
    out_dir: Path
    presets_path: Path
    bgm_library: Path
    bgm_index: int | None = None
    bgm_path: Path | None = None
    style: str | None = None
    plan_only: bool = False
    short_seconds: float | None = None
    no_bgm: bool = False
    mute_vlog_voice: bool = False
    width: int = 1280
    height: int = 720


@dataclass
class PipelineResult:
    plan: GenerationPlan
    messages: list[str] = field(default_factory=list)
    bgm_path: Path | None = None
    vlog_mp4: Path | None = None
    short_mp4: Path | None = None
    srt_path: Path | None = None


def run_pipeline(cfg: RunConfig) -> PipelineResult:
    msgs: list[str] = []
    paths = [p.expanduser().resolve() for p in cfg.input_paths]
    clips = collect_inputs(paths)
    if not clips:
        raise ValueError("未找到支持的素材（mp4/mov/jpg/png/mp3 等）")

    plan = plan_generation(clips)

    lib = discover_library_bgm(cfg.bgm_library)
    if lib:
        msgs.append("本地配乐选项（索引从 0 起）：")
        for i, c in enumerate(lib):
            msgs.append(f"  [{i}] {c.path.name}")
    else:
        msgs.append(f"本地配乐库为空：{cfg.bgm_library}（放入 mp3/wav 即可多选）")

    if cfg.plan_only:
        return PipelineResult(plan=plan, messages=msgs)

    bgm: Path | None = None
    if not cfg.no_bgm:
        bgm = resolve_bgm(
            presets_path=cfg.presets_path,
            library_dir=cfg.bgm_library,
            bgm_index=cfg.bgm_index,
            bgm_path=cfg.bgm_path,
            style=cfg.style,
            download_dir=cfg.out_dir / "_downloads",
            log=msgs,
        )
        if bgm:
            msgs.append(f"使用配乐: {bgm}")

    cfg.out_dir.mkdir(parents=True, exist_ok=True)
    size = (cfg.width, cfg.height)

    vlog_path: Path | None = None
    short_path: Path | None = None
    srt_path: Path | None = None

    if plan.can_vlog:
        segs = build_vlog_segments(clips)
        srt_path = cfg.out_dir / "vlog_subtitles.srt"
        segments_to_srt(segs, srt_path)
        vlog_path = cfg.out_dir / "vlog_chronological.mp4"
        render_timeline(
            segs,
            vlog_path,
            bgm=bgm,
            srt_path=srt_path,
            size=size,
            mute_source_audio=cfg.mute_vlog_voice,
        )
        msgs.append(f"已生成 vlog: {vlog_path}")

    if plan.can_short:
        total = plan.total_duration_sec
        target = cfg.short_seconds if cfg.short_seconds is not None else pick_target_short_duration(total)
        target = max(15.0, min(60.0, target))
        segs = build_short_segments(clips, target)
        short_path = cfg.out_dir / f"short_punchy_{int(target)}s.mp4"
        render_timeline(
            segs,
            short_path,
            bgm=bgm,
            srt_path=None,
            size=size,
            mute_source_audio=False,
        )
        msgs.append(f"已生成短视频: {short_path}")

    if not plan.can_vlog and not plan.can_short:
        raise ValueError("当前素材无法生成 vlog 或短视频，请补充更多片段或更长时长。")

    return PipelineResult(
        plan=plan,
        messages=msgs,
        bgm_path=bgm,
        vlog_mp4=vlog_path,
        short_mp4=short_path,
        srt_path=srt_path,
    )


def run_pipeline_cli_compat(cfg: RunConfig) -> None:
    """Print plan JSON to stdout; other messages to stderr (CLI behavior)."""
    res = run_pipeline(cfg)
    print(json.dumps(plan_to_dict(res.plan), ensure_ascii=False, indent=2))
    for line in res.messages:
        print(line, file=sys.stderr)
