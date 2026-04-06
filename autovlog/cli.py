from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from autovlog.bgm import BgmOption, local_bgm_options, search_bgm_online
from autovlog.media import collect_assets
from autovlog.models import VideoPlan
from autovlog.planner import build_short_plan, build_vlog_plan, evaluate_capability
from autovlog.renderer import apply_bgm, render_video


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="autovlog",
        description="Auto-generate vlog and short video from mixed media.",
    )
    parser.add_argument(
        "--input",
        nargs="+",
        required=True,
        help="Input media files/directories.",
    )
    parser.add_argument(
        "--output-dir",
        required=True,
        help="Directory to store generated outputs.",
    )
    parser.add_argument(
        "--music-style",
        default="清新vlog",
        help="Preferred BGM style for online search.",
    )
    parser.add_argument(
        "--apply-bgm",
        default="",
        help="Optional local audio path to apply as final BGM to generated videos.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    inputs = [Path(v).expanduser().resolve() for v in args.input]
    output_dir = Path(args.output_dir).expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    workdir = output_dir / "_work"
    workdir.mkdir(parents=True, exist_ok=True)

    assets = collect_assets(inputs, image_default_duration=3.5)
    if not assets:
        print("未找到可处理素材（支持常见视频/图片/音频）。", file=sys.stderr)
        return 2

    decision = evaluate_capability(assets)
    plans: list[VideoPlan] = []
    if decision.can_make_vlog:
        plans.append(build_vlog_plan(assets))
    if decision.can_make_short:
        plans.append(build_short_plan(assets))

    if not plans:
        print("无法生成成片。原因：", file=sys.stderr)
        for reason in decision.reasons:
            print(f"- {reason}", file=sys.stderr)
        return 3

    generated: dict[str, str] = {}
    for plan in plans:
        output_path = output_dir / f"{plan.output_type}.mp4"
        with_subtitles = plan.output_type == "vlog"
        rendered = render_video(
            plan=plan,
            output_path=output_path,
            workdir=workdir / plan.output_type,
            add_subtitles=with_subtitles,
        )
        if args.apply_bgm:
            bgm_path = Path(args.apply_bgm).expanduser().resolve()
            bgm_applied = output_dir / f"{rendered.stem}_with_bgm{rendered.suffix}"
            apply_bgm(rendered, bgm_path, bgm_applied, bgm_volume=0.28)
            generated[plan.output_type] = str(bgm_applied)
        else:
            generated[plan.output_type] = str(rendered)

    options = _collect_bgm_options(args.music_style)
    report = {
        "summary": {
            "asset_count": len(assets),
            "can_make_vlog": decision.can_make_vlog,
            "can_make_short": decision.can_make_short,
            "decision_reasons": decision.reasons,
            "generated_outputs": generated,
        },
        "bgm_options": [asdict(item) for item in options],
        "tips": {
            "vlog": "vlog按素材时间顺序拼接，自动生成字幕文件并压制字幕。",
            "short": "短视频时长限制在15~60秒，采用节奏化片段截取增强冲击力。",
        },
    }
    report_path = output_dir / "generation_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps(report["summary"], ensure_ascii=False, indent=2))
    print(f"BGM 选项已写入: {report_path}")
    return 0


def _collect_bgm_options(style: str) -> list[BgmOption]:
    local = local_bgm_options()
    online = search_bgm_online(style=style, limit_per_term=3)
    return local + online


if __name__ == "__main__":
    raise SystemExit(main())
