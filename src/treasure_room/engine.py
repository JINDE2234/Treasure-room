from __future__ import annotations

import json
import math
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Iterable, Literal

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".avi", ".webm"}

DEFAULT_IMAGE_DURATION = 3.5
SHORT_MIN_SECONDS = 15.0
SHORT_MAX_SECONDS = 60.0
VLOG_MIN_SECONDS = 24.0
VLOG_MAX_SECONDS = 180.0

SHORT_HIGHLIGHT_WEIGHTS = {
    "hook": 2.2,
    "高潮": 2.2,
    "转场": 1.8,
    "speed": 1.6,
    "food": 1.5,
    "美食": 1.5,
    "city": 1.2,
    "城市": 1.2,
    "sunset": 1.4,
    "日落": 1.4,
    "action": 1.6,
    "运动": 1.6,
    "cute": 1.3,
    "萌": 1.3,
    "closeup": 1.3,
    "特写": 1.3,
}

VLOG_SEQUENCE_WEIGHTS = {
    "arrival": 1.5,
    "出发": 1.5,
    "morning": 1.2,
    "早晨": 1.2,
    "travel": 1.3,
    "旅途": 1.3,
    "朋友": 1.2,
    "friends": 1.2,
    "food": 1.1,
    "美食": 1.1,
    "sunset": 1.3,
    "日落": 1.3,
    "night": 1.4,
    "夜景": 1.4,
    "ending": 1.5,
    "收尾": 1.5,
}

BGM_LIBRARY = [
    {
        "id": "travel_acoustic",
        "label": "Travel Acoustic",
        "style": "warm travel vlog",
        "moods": {"warm", "calm", "travel", "daily", "vlog"},
        "providers": ["YouTube Audio Library", "Pixabay Music", "Uppbeat"],
        "search_queries": [
            "travel vlog acoustic ukulele royalty free",
            "warm daily vlog guitar background music",
            "轻快 旅行 vlog 木吉他 免版权",
        ],
        "ffmpeg_recipe": {
            "base": 220,
            "lead": 330,
            "accent": 494,
            "noise": 0.012,
            "tempo": 0.7,
        },
    },
    {
        "id": "lofi_day",
        "label": "Lofi Day",
        "style": "lofi relaxed montage",
        "moods": {"lofi", "calm", "daily", "study", "soft"},
        "providers": ["YouTube Audio Library", "Pixabay Music", "Free Music Archive"],
        "search_queries": [
            "lofi chill vlog background music royalty free",
            "轻松 vlog lofi 背景音乐 免版权",
            "soft chill beat montage music",
        ],
        "ffmpeg_recipe": {
            "base": 180,
            "lead": 270,
            "accent": 405,
            "noise": 0.02,
            "tempo": 0.55,
        },
    },
    {
        "id": "cinematic_drive",
        "label": "Cinematic Drive",
        "style": "cinematic emotional highlight",
        "moods": {"cinematic", "emotional", "highlight", "epic"},
        "providers": ["Pixabay Music", "Uppbeat", "Artlist"],
        "search_queries": [
            "cinematic travel highlight background music royalty free",
            "情绪感 旅行 高光 背景音乐 免版权",
            "emotional cinematic short video music",
        ],
        "ffmpeg_recipe": {
            "base": 110,
            "lead": 220,
            "accent": 330,
            "noise": 0.008,
            "tempo": 0.45,
        },
    },
    {
        "id": "viral_electro",
        "label": "Viral Electro",
        "style": "beat-driven short form",
        "moods": {"energetic", "viral", "beat", "short", "trendy"},
        "providers": ["Pixabay Music", "YouTube Audio Library", "Soundstripe"],
        "search_queries": [
            "viral beat short video background music royalty free",
            "卡点 短视频 爆款 节奏感 背景音乐",
            "electro beat drop reels shorts music",
        ],
        "ffmpeg_recipe": {
            "base": 130,
            "lead": 520,
            "accent": 780,
            "noise": 0.015,
            "tempo": 0.95,
        },
    },
]


class EngineError(RuntimeError):
    """Raised when generation cannot proceed."""


@dataclass(slots=True)
class Asset:
    path: Path
    kind: Literal["video", "image"]
    captured_at: datetime
    duration_seconds: float
    title: str
    description: str
    tags: list[str] = field(default_factory=list)
    width: int | None = None
    height: int | None = None

    @property
    def display_duration(self) -> float:
        if self.kind == "image":
            return self.duration_seconds or DEFAULT_IMAGE_DURATION
        return max(1.0, self.duration_seconds)


@dataclass(slots=True)
class ClipPlan:
    source: str
    start_seconds: float
    duration_seconds: float
    caption: str
    effect: str
    reason: str


@dataclass(slots=True)
class BgmOption:
    id: str
    label: str
    style: str
    providers: list[str]
    search_queries: list[str]
    preview_path: str | None = None
    selected: bool = False


@dataclass(slots=True)
class RenderPlan:
    format_type: Literal["vlog", "short"]
    title: str
    rationale: list[str]
    target_duration_seconds: float
    clips: list[ClipPlan]
    subtitles: list[dict[str, Any]]
    editing_notes: list[str]
    bgm_options: list[BgmOption]
    selected_bgm_id: str
    output_path: str | None = None


@dataclass(slots=True)
class ProjectAnalysis:
    input_mode: str
    total_assets: int
    total_source_duration_seconds: float
    time_span_seconds: float
    decision: Literal["vlog", "short", "both", "insufficient"]
    reasons: list[str]
    music_style_hint: str


@dataclass(slots=True)
class ProjectResult:
    analysis: ProjectAnalysis
    vlog: RenderPlan | None
    short: RenderPlan | None
    output_dir: str


def _run(command: list[str], *, check: bool = True, capture: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        check=check,
        text=True,
        capture_output=capture,
    )


def _require_binary(name: str) -> None:
    if shutil.which(name) is None:
        raise EngineError(f"Required binary '{name}' is not installed.")


def _parse_datetime(raw: str | None, fallback: float | None = None) -> datetime:
    if raw:
        normalized = raw.replace("Z", "+00:00")
        parsed = datetime.fromisoformat(normalized)
        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=UTC)
        return parsed
    if fallback is None:
        fallback = datetime.now(tz=UTC).timestamp()
    return datetime.fromtimestamp(fallback, tz=UTC)


def _slugify(value: str) -> str:
    cleaned = "".join(ch.lower() if ch.isalnum() else "_" for ch in value.strip())
    while "__" in cleaned:
        cleaned = cleaned.replace("__", "_")
    return cleaned.strip("_") or "clip"


def _probe_media(path: Path) -> dict[str, Any]:
    _require_binary("ffprobe")
    result = _run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration:stream=codec_type,width,height",
            "-of",
            "json",
            str(path),
        ]
    )
    payload = json.loads(result.stdout or "{}")
    streams = payload.get("streams", [])
    video_stream = next((stream for stream in streams if stream.get("codec_type") == "video"), {})
    duration = float(payload.get("format", {}).get("duration") or 0.0)
    return {
        "duration": duration,
        "width": video_stream.get("width"),
        "height": video_stream.get("height"),
    }


def _normalize_tags(tags: Iterable[str]) -> list[str]:
    return [tag.strip().lower() for tag in tags if tag and tag.strip()]


def load_assets(input_dir: str | None = None, manifest_path: str | None = None) -> list[Asset]:
    if manifest_path:
        return _load_assets_from_manifest(Path(manifest_path))
    if input_dir:
        return _load_assets_from_directory(Path(input_dir))
    raise EngineError("Either input_dir or manifest_path is required.")


def _load_assets_from_manifest(manifest_path: Path) -> list[Asset]:
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(payload, list):
        raise EngineError("Manifest must be a JSON array.")
    base_dir = manifest_path.parent
    assets: list[Asset] = []
    for index, item in enumerate(payload, start=1):
        if not isinstance(item, dict):
            raise EngineError(f"Manifest entry #{index} is not an object.")
        source = item.get("path") or item.get("file")
        if not source:
            raise EngineError(f"Manifest entry #{index} is missing 'path'.")
        path = Path(source)
        if not path.is_absolute():
            path = (base_dir / path).resolve()
        if not path.exists():
            raise EngineError(f"Asset does not exist: {path}")
        suffix = path.suffix.lower()
        if suffix in VIDEO_EXTENSIONS:
            kind: Literal["video", "image"] = "video"
        elif suffix in IMAGE_EXTENSIONS:
            kind = "image"
        else:
            raise EngineError(f"Unsupported asset type: {path.name}")
        metadata = _probe_media(path) if kind == "video" else {}
        duration_seconds = float(
            item.get("duration_seconds")
            or item.get("duration")
            or metadata.get("duration")
            or DEFAULT_IMAGE_DURATION
        )
        stat = path.stat()
        captured_at = _parse_datetime(item.get("captured_at"), stat.st_mtime)
        title = str(item.get("title") or path.stem.replace("_", " "))
        description = str(item.get("description") or title)
        tags = _normalize_tags(item.get("tags") or [])
        assets.append(
            Asset(
                path=path,
                kind=kind,
                captured_at=captured_at,
                duration_seconds=duration_seconds,
                title=title,
                description=description,
                tags=tags,
                width=metadata.get("width"),
                height=metadata.get("height"),
            )
        )
    return sorted(assets, key=lambda asset: (asset.captured_at, asset.path.name))


def _load_assets_from_directory(input_dir: Path) -> list[Asset]:
    if not input_dir.exists():
        raise EngineError(f"Input directory does not exist: {input_dir}")
    assets: list[Asset] = []
    for path in sorted(input_dir.iterdir()):
        if not path.is_file():
            continue
        suffix = path.suffix.lower()
        if suffix not in IMAGE_EXTENSIONS | VIDEO_EXTENSIONS:
            continue
        kind: Literal["video", "image"] = "video" if suffix in VIDEO_EXTENSIONS else "image"
        stat = path.stat()
        metadata = _probe_media(path) if kind == "video" else {}
        assets.append(
            Asset(
                path=path.resolve(),
                kind=kind,
                captured_at=_parse_datetime(None, stat.st_mtime),
                duration_seconds=float(metadata.get("duration") or DEFAULT_IMAGE_DURATION),
                title=path.stem.replace("_", " "),
                description=path.stem.replace("_", " "),
                tags=[],
                width=metadata.get("width"),
                height=metadata.get("height"),
            )
        )
    if not assets:
        raise EngineError(f"No supported assets found in: {input_dir}")
    return sorted(assets, key=lambda asset: (asset.captured_at, asset.path.name))


def analyze_assets(assets: list[Asset]) -> ProjectAnalysis:
    if not assets:
        raise EngineError("At least one asset is required.")
    total_duration = sum(asset.display_duration for asset in assets)
    span = max(0.0, (assets[-1].captured_at - assets[0].captured_at).total_seconds())
    unique_hours = len({asset.captured_at.strftime("%Y-%m-%dT%H") for asset in assets})
    unique_tags = {tag for asset in assets for tag in asset.tags}
    video_count = sum(1 for asset in assets if asset.kind == "video")

    can_vlog = len(assets) >= 4 and total_duration >= 20 and (span >= 1800 or unique_hours >= 3 or len(unique_tags) >= 4)
    can_short = len(assets) >= 3 and total_duration >= 10

    reasons: list[str] = []
    if can_vlog:
        reasons.append("素材有明显时间线，可按顺序剪成带叙事的 vlog。")
    if can_short:
        reasons.append("素材总量足够提炼高光片段，可压缩成 15-60 秒短视频。")
    if not can_vlog and can_short:
        reasons.append("素材更集中在单一主题或高光时刻，更适合短视频。")
    if not can_short and not can_vlog:
        reasons.append("素材数量或时长不足，建议先补更多镜头。")

    music_style_hint = "warm travel vlog"
    if video_count >= max(2, math.ceil(len(assets) * 0.7)):
        music_style_hint = "beat-driven short form"
    if any(tag in unique_tags for tag in {"night", "夜景", "city", "城市"}):
        music_style_hint = "cinematic emotional highlight"
    if any(tag in unique_tags for tag in {"daily", "朋友", "friends", "早晨", "morning"}):
        music_style_hint = "lofi relaxed montage"

    decision: Literal["vlog", "short", "both", "insufficient"]
    if can_vlog and can_short:
        decision = "both"
    elif can_vlog:
        decision = "vlog"
    elif can_short:
        decision = "short"
    else:
        decision = "insufficient"

    return ProjectAnalysis(
        input_mode="manifest" if any(asset.tags or asset.description for asset in assets) else "directory",
        total_assets=len(assets),
        total_source_duration_seconds=round(total_duration, 2),
        time_span_seconds=round(span, 2),
        decision=decision,
        reasons=reasons,
        music_style_hint=music_style_hint,
    )


def _weighted_score(asset: Asset, weights: dict[str, float], baseline: float = 1.0) -> float:
    score = baseline
    score += 1.4 if asset.kind == "video" else 0.6
    score += min(asset.display_duration, 8.0) / 8.0
    searchable = f"{asset.title} {asset.description} {' '.join(asset.tags)}".lower()
    for token, weight in weights.items():
        if token in searchable:
            score += weight
    return score


def _infer_caption(asset: Asset, *, include_time: bool) -> str:
    core = asset.description.strip() or asset.title.strip() or "记录此刻"
    if include_time:
        return f"{asset.captured_at.strftime('%H:%M')} {core}"
    return core


def _compress_durations(durations: list[float], target_total: float, minimum: float) -> list[float]:
    current = sum(durations)
    if current <= target_total:
        return durations
    scale = target_total / current
    scaled = [max(minimum, round(duration * scale, 2)) for duration in durations]
    if sum(scaled) <= target_total:
        return scaled
    overflow = sum(scaled) - target_total
    for index in range(len(scaled) - 1, -1, -1):
        room = scaled[index] - minimum
        if room <= 0:
            continue
        delta = min(room, overflow)
        scaled[index] = round(scaled[index] - delta, 2)
        overflow = round(overflow - delta, 2)
        if overflow <= 0:
            break
    return scaled


def _expand_durations(durations: list[float], target_total: float, maximum: float) -> list[float]:
    current = sum(durations)
    if current >= target_total or not durations:
        return durations
    expanded = durations[:]
    deficit = round(target_total - current, 2)
    while deficit > 0.01:
        adjustable = [index for index, value in enumerate(expanded) if value < maximum]
        if not adjustable:
            break
        step = round(deficit / len(adjustable), 2)
        if step <= 0:
            step = min(0.1, deficit)
        progressed = False
        for index in adjustable:
            room = round(maximum - expanded[index], 2)
            if room <= 0:
                continue
            delta = min(room, step, deficit)
            expanded[index] = round(expanded[index] + delta, 2)
            deficit = round(deficit - delta, 2)
            progressed = True
            if deficit <= 0.01:
                break
        if not progressed:
            break
    return expanded


def _pick_bgm_options(style_hint: str, *, preferred_style: str | None = None, count: int = 3) -> list[BgmOption]:
    wanted = (preferred_style or style_hint or "").lower()
    scored: list[tuple[float, dict[str, Any]]] = []
    for item in BGM_LIBRARY:
        score = 0.0
        style_text = f"{item['id']} {item['label']} {item['style']} {' '.join(sorted(item['moods']))}".lower()
        if wanted:
            if wanted in style_text:
                score += 3.0
            for token in wanted.replace("-", " ").split():
                if token in style_text:
                    score += 0.8
        scored.append((score, item))
    scored.sort(key=lambda pair: (-pair[0], pair[1]["id"]))
    selected_items = [item for _, item in scored[:count]]
    options = [
        BgmOption(
            id=item["id"],
            label=item["label"],
            style=item["style"],
            providers=list(item["providers"]),
            search_queries=list(item["search_queries"]),
            selected=item is selected_items[0],
        )
        for item in selected_items
    ]
    return options


def build_vlog_plan(assets: list[Asset], preferred_style: str | None = None) -> RenderPlan:
    durations = [
        max(2.8, min(8.0, asset.display_duration if asset.kind == "video" else 3.8))
        for asset in assets
    ]
    target_duration = min(VLOG_MAX_SECONDS, max(VLOG_MIN_SECONDS, sum(durations)))
    durations = _compress_durations(durations, target_duration, 2.4)

    clips: list[ClipPlan] = []
    subtitles: list[dict[str, Any]] = []
    cursor = 0.0
    for index, (asset, duration) in enumerate(zip(assets, durations), start=1):
        reason = "按拍摄时间顺序串联故事"
        if index == 1:
            reason = "开场建立时间和地点"
        elif index == len(assets):
            reason = "结尾收束整天情绪"
        clips.append(
            ClipPlan(
                source=str(asset.path),
                start_seconds=0.0,
                duration_seconds=duration,
                caption=_infer_caption(asset, include_time=True),
                effect="clean-cut",
                reason=reason,
            )
        )
        subtitles.append(
            {
                "start": round(cursor, 2),
                "end": round(cursor + duration, 2),
                "text": _infer_caption(asset, include_time=True),
            }
        )
        cursor += duration

    style_hint = "warm travel vlog"
    if any("night" in tag or "夜景" in tag for asset in assets for tag in asset.tags):
        style_hint = "cinematic emotional highlight"
    elif any("daily" in tag or "朋友" in tag for asset in assets for tag in asset.tags):
        style_hint = "lofi relaxed montage"
    bgm_options = _pick_bgm_options(style_hint, preferred_style=preferred_style)

    return RenderPlan(
        format_type="vlog",
        title="Auto Vlog",
        rationale=[
            "默认按拍摄时间排序，优先保留事件推进感。",
            "为每个镜头生成叙述型字幕，方便直接产出 vlog 成片。",
            "整体节奏偏自然，适合旅行/日常/记录类素材。",
        ],
        target_duration_seconds=round(cursor, 2),
        clips=clips,
        subtitles=subtitles,
        editing_notes=[
            "开头先给环境镜头或抵达镜头。",
            "中段保留人物、场景、细节之间的自然切换。",
            "结尾使用收束镜头并保留 1-2 秒余味。",
        ],
        bgm_options=bgm_options,
        selected_bgm_id=bgm_options[0].id,
    )


def build_short_plan(assets: list[Asset], preferred_style: str | None = None) -> RenderPlan:
    ranked = sorted(
        assets,
        key=lambda asset: (
            -_weighted_score(asset, SHORT_HIGHLIGHT_WEIGHTS),
            asset.captured_at,
        ),
    )
    chosen: list[Asset] = ranked[: min(len(ranked), 8)]
    chosen = sorted(chosen[:1], key=lambda asset: asset.captured_at) + sorted(
        chosen[1:],
        key=lambda asset: -_weighted_score(asset, SHORT_HIGHLIGHT_WEIGHTS),
    )

    durations: list[float] = []
    for index, asset in enumerate(chosen):
        base = 3.2 if asset.kind == "video" else 2.4
        if index == 0:
            base = min(4.0, max(2.0, base))
        durations.append(min(7.0, max(1.8, base + min(asset.display_duration, 3.0) * 0.35)))

    target_duration = min(SHORT_MAX_SECONDS, max(SHORT_MIN_SECONDS, sum(durations)))
    durations = _compress_durations(durations, target_duration, 1.8)
    durations = _expand_durations(durations, target_duration, 7.5)

    clips: list[ClipPlan] = []
    cursor = 0.0
    for index, (asset, duration) in enumerate(zip(chosen, durations), start=1):
        effect = "beat-cut"
        reason = "用高光镜头做卡点切换"
        if index == 1:
            effect = "hook-zoom"
            reason = "前 3 秒直接抛出最强记忆点"
        elif index % 3 == 0:
            effect = "speed-ramp"
            reason = "插入速度变化，提升新颖感"
        clips.append(
            ClipPlan(
                source=str(asset.path),
                start_seconds=0.0,
                duration_seconds=duration,
                caption=_infer_caption(asset, include_time=False),
                effect=effect,
                reason=reason,
            )
        )
        cursor += duration

    style_hint = "beat-driven short form"
    if any("cinematic" in tag or "夜景" in tag for asset in chosen for tag in asset.tags):
        style_hint = "cinematic emotional highlight"
    bgm_options = _pick_bgm_options(style_hint, preferred_style=preferred_style)

    return RenderPlan(
        format_type="short",
        title="Auto Short",
        rationale=[
            "总时长压缩在 15-60 秒内。",
            "优先选择高分高光镜头，第一镜头负责吸引停留。",
            "交替使用卡点、快切和速度变化建议，贴近短视频风格。",
        ],
        target_duration_seconds=round(cursor, 2),
        clips=clips,
        subtitles=[],
        editing_notes=[
            "首镜头优先用最强视觉信息或动作镜头。",
            "中段用高频切换和节奏感强化记忆点。",
            "结尾可保留一个视觉反差镜头做收尾。",
        ],
        bgm_options=bgm_options,
        selected_bgm_id=bgm_options[0].id,
    )


def _serialize_dataclass(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if hasattr(value, "__dataclass_fields__"):
        return {key: _serialize_dataclass(getattr(value, key)) for key in value.__dataclass_fields__}
    if isinstance(value, dict):
        return {key: _serialize_dataclass(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_serialize_dataclass(item) for item in value]
    return value


def write_project_files(result: ProjectResult) -> None:
    output_dir = Path(result.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "analysis.json").write_text(
        json.dumps(_serialize_dataclass(result.analysis), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    for plan in [result.vlog, result.short]:
        if not plan:
            continue
        (output_dir / f"{plan.format_type}_plan.json").write_text(
            json.dumps(_serialize_dataclass(plan), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    report_lines = [
        "# Auto Video Report",
        "",
        f"- Decision: `{result.analysis.decision}`",
        f"- Assets: `{result.analysis.total_assets}`",
        f"- Total duration: `{result.analysis.total_source_duration_seconds}` seconds",
        "",
        "## Reasons",
    ]
    report_lines.extend(f"- {reason}" for reason in result.analysis.reasons)
    for plan in [result.vlog, result.short]:
        if not plan:
            continue
        report_lines.extend(
            [
                "",
                f"## {plan.format_type.title()}",
                f"- Target duration: `{plan.target_duration_seconds}` seconds",
                f"- Selected BGM: `{plan.selected_bgm_id}`",
                "- Notes:",
            ]
        )
        report_lines.extend(f"  - {note}" for note in plan.editing_notes)
    (output_dir / "report.md").write_text("\n".join(report_lines) + "\n", encoding="utf-8")


def _format_srt_timestamp(seconds: float) -> str:
    total_ms = int(round(seconds * 1000))
    hours, remainder = divmod(total_ms, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    secs, millis = divmod(remainder, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def _write_srt(subtitles: list[dict[str, Any]], path: Path) -> None:
    lines: list[str] = []
    for index, item in enumerate(subtitles, start=1):
        lines.extend(
            [
                str(index),
                f"{_format_srt_timestamp(float(item['start']))} --> {_format_srt_timestamp(float(item['end']))}",
                str(item["text"]),
                "",
            ]
        )
    path.write_text("\n".join(lines), encoding="utf-8")


def _aspect_dimensions(aspect: Literal["portrait", "landscape"]) -> tuple[int, int]:
    return (720, 1280) if aspect == "portrait" else (1280, 720)


def _generate_bgm_preview(option_id: str, output_path: Path, duration: float) -> None:
    _require_binary("ffmpeg")
    library_item = next(item for item in BGM_LIBRARY if item["id"] == option_id)
    recipe = library_item["ffmpeg_recipe"]
    base = recipe["base"]
    lead = recipe["lead"]
    accent = recipe["accent"]
    tempo = recipe["tempo"]
    noise = recipe["noise"]
    beat_window = max(0.08, min(0.22, tempo * 0.18))
    volume_expr = f"if(lt(mod(t,{tempo:.3f}),{beat_window:.3f}),0.18,0.04)"
    out_at = max(0.1, duration - 0.8)
    command = [
        "ffmpeg",
        "-y",
        "-f",
        "lavfi",
        "-t",
        f"{duration:.2f}",
        "-i",
        f"sine=frequency={base}:sample_rate=44100",
        "-f",
        "lavfi",
        "-t",
        f"{duration:.2f}",
        "-i",
        f"sine=frequency={lead}:sample_rate=44100",
        "-f",
        "lavfi",
        "-t",
        f"{duration:.2f}",
        "-i",
        f"sine=frequency={accent}:sample_rate=44100",
        "-f",
        "lavfi",
        "-t",
        f"{duration:.2f}",
        "-i",
        f"anoisesrc=color=pink:sample_rate=44100:amplitude={noise}",
        "-filter_complex",
        (
            f"[0:a]volume=0.05[a0];"
            f"[1:a]volume='{volume_expr}',lowpass=f=1300[a1];"
            f"[2:a]volume=0.02,highpass=f=300,lowpass=f=2400[a2];"
            f"[3:a]lowpass=f=800,volume=0.25[a3];"
            f"[a0][a1][a2][a3]amix=inputs=4,afade=t=in:st=0:d=0.8,"
            f"afade=t=out:st={out_at:.2f}:d=0.8,alimiter=limit=0.8"
        ),
        "-c:a",
        "libmp3lame",
        "-q:a",
        "4",
        str(output_path),
    ]
    _run(command)


def _render_clip(
    clip: ClipPlan,
    segment_path: Path,
    width: int,
    height: int,
    fps: int,
) -> None:
    _require_binary("ffmpeg")
    source = Path(clip.source)
    filter_chain = f"scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:black,setsar=1,format=yuv420p"
    command: list[str]
    if source.suffix.lower() in VIDEO_EXTENSIONS:
        command = [
            "ffmpeg",
            "-y",
            "-ss",
            f"{clip.start_seconds:.2f}",
            "-t",
            f"{clip.duration_seconds:.2f}",
            "-i",
            str(source),
            "-an",
            "-vf",
            filter_chain,
            "-r",
            str(fps),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(segment_path),
        ]
    else:
        command = [
            "ffmpeg",
            "-y",
            "-loop",
            "1",
            "-t",
            f"{clip.duration_seconds:.2f}",
            "-i",
            str(source),
            "-vf",
            f"{filter_chain},fps={fps}",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(segment_path),
        ]
    _run(command)


def _concat_segments(segment_paths: list[Path], output_path: Path, bgm_path: Path) -> None:
    concat_file = output_path.parent / f"{output_path.stem}_concat.txt"
    concat_lines = [f"file '{_escape_concat_path(path)}'" for path in segment_paths]
    concat_file.write_text("\n".join(concat_lines) + "\n", encoding="utf-8")
    command = [
        "ffmpeg",
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(concat_file),
        "-i",
        str(bgm_path),
        "-filter_complex",
        "[1:a]volume=0.20[a1]",
        "-map",
        "0:v:0",
        "-map",
        "[a1]",
        "-shortest",
        "-c:v",
        "libx264",
        "-c:a",
        "aac",
        str(output_path),
    ]
    _run(command)


def _escape_subtitles_path(path: Path) -> str:
    escaped = str(path).replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
    return escaped


def _escape_concat_path(path: Path) -> str:
    return str(path).replace("'", "'\\''")


def _render_with_subtitles(video_path: Path, subtitle_path: Path, final_path: Path) -> None:
    command = [
        "ffmpeg",
        "-y",
        "-i",
        str(video_path),
        "-vf",
        f"subtitles='{_escape_subtitles_path(subtitle_path)}'",
        "-c:v",
        "libx264",
        "-c:a",
        "copy",
        str(final_path),
    ]
    _run(command)


def render_plan(plan: RenderPlan, output_dir: str, *, aspect: Literal["portrait", "landscape"] = "portrait") -> RenderPlan:
    output_root = Path(output_dir)
    output_root.mkdir(parents=True, exist_ok=True)
    width, height = _aspect_dimensions(aspect)
    fps = 25

    for option in plan.bgm_options:
        preview_path = output_root / f"{plan.format_type}_{option.id}.mp3"
        _generate_bgm_preview(option.id, preview_path, max(plan.target_duration_seconds, 12.0))
        option.preview_path = str(preview_path)

    selected_bgm = next(option for option in plan.bgm_options if option.id == plan.selected_bgm_id)
    selected_bgm_path = Path(selected_bgm.preview_path or "")

    with tempfile.TemporaryDirectory(prefix=f"treasure_room_{plan.format_type}_") as temp_dir_name:
        temp_dir = Path(temp_dir_name)
        segments: list[Path] = []
        for index, clip in enumerate(plan.clips, start=1):
            segment_path = temp_dir / f"{index:02d}_{_slugify(Path(clip.source).stem)}.mp4"
            _render_clip(clip, segment_path, width, height, fps)
            segments.append(segment_path)

        if not segments:
            raise EngineError(f"No clips selected for {plan.format_type}.")

        base_video = output_root / f"{plan.format_type}_base.mp4"
        _concat_segments(segments, base_video, selected_bgm_path)

        if plan.subtitles:
            subtitle_path = output_root / f"{plan.format_type}.srt"
            _write_srt(plan.subtitles, subtitle_path)
            final_video = output_root / f"{plan.format_type}.mp4"
            _render_with_subtitles(base_video, subtitle_path, final_video)
        else:
            final_video = output_root / f"{plan.format_type}.mp4"
            shutil.copyfile(base_video, final_video)

    plan.output_path = str(final_video)
    return plan


def generate_project(
    *,
    input_dir: str | None = None,
    manifest_path: str | None = None,
    output_dir: str,
    requested_format: Literal["auto", "vlog", "short", "both"] = "auto",
    preferred_style: str | None = None,
    aspect: Literal["portrait", "landscape"] = "portrait",
    render: bool = True,
) -> ProjectResult:
    assets = load_assets(input_dir=input_dir, manifest_path=manifest_path)
    analysis = analyze_assets(assets)
    analysis.input_mode = "manifest" if manifest_path else "directory"
    output_root = Path(output_dir)
    output_root.mkdir(parents=True, exist_ok=True)

    if analysis.decision == "insufficient":
        result = ProjectResult(analysis=analysis, vlog=None, short=None, output_dir=str(output_root))
        write_project_files(result)
        return result

    want_vlog = requested_format in {"auto", "both", "vlog"} and analysis.decision in {"both", "vlog"}
    want_short = requested_format in {"auto", "both", "short"} and analysis.decision in {"both", "short"}
    if requested_format == "both":
        want_vlog = analysis.decision in {"both", "vlog"}
        want_short = analysis.decision in {"both", "short"}
    elif requested_format == "vlog":
        want_short = False
    elif requested_format == "short":
        want_vlog = False

    vlog_plan = build_vlog_plan(assets, preferred_style=preferred_style) if want_vlog else None
    short_plan = build_short_plan(assets, preferred_style=preferred_style) if want_short else None

    if render:
        if vlog_plan:
            vlog_plan = render_plan(vlog_plan, str(output_root), aspect=aspect)
        if short_plan:
            short_plan = render_plan(short_plan, str(output_root), aspect=aspect)

    result = ProjectResult(
        analysis=analysis,
        vlog=vlog_plan,
        short=short_plan,
        output_dir=str(output_root),
    )
    write_project_files(result)
    return result


def result_to_json(result: ProjectResult) -> str:
    return json.dumps(_serialize_dataclass(result), ensure_ascii=False, indent=2)
