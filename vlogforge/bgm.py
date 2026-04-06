from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass
class BgmCandidate:
    path: Path
    label: str
    preset_id: str | None = None


def load_presets(config_path: Path) -> list[dict]:
    data = json.loads(config_path.read_text(encoding="utf-8"))
    return list(data.get("presets") or [])


def discover_library_bgm(library_dir: Path) -> list[BgmCandidate]:
    if not library_dir.is_dir():
        return []
    exts = {".mp3", ".m4a", ".wav", ".aac", ".flac"}
    out: list[BgmCandidate] = []
    for p in sorted(library_dir.iterdir()):
        if p.suffix.lower() in exts and p.is_file():
            out.append(BgmCandidate(path=p.resolve(), label=p.stem))
    return out


def match_preset_by_style(presets: list[dict], style_hint: str) -> str | None:
    hint = style_hint.strip().lower()
    if not hint:
        return None
    for pr in presets:
        kws = [str(k).lower() for k in (pr.get("style_keywords") or [])]
        if any(hint in k or k in hint for k in kws):
            return str(pr.get("id"))
    return None
