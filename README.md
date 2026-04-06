# Treasure Room

`Treasure Room` is a runnable MVP for automatic vlog / short-video generation.

Given a folder of media files or a JSON manifest, it will:

- decide whether the material set can generate a `vlog`, a `short`, or `both`
- keep the `vlog` in chronological order and generate subtitles
- compress the `short` into `15-60s`, biasing toward hook + highlight clips
- generate multiple BGM options for both outputs
- render rough-cut `.mp4` videos with synthetic BGM previews

## Why this matches the request

- **Vlog decision**: prefers chronological materials with enough time span and scene diversity.
- **Short-video decision**: looks for enough total duration and highlight density.
- **If both are possible**: generates both.
- **Vlog subtitles**: builds subtitle lines from material descriptions/tags and burns them into the vlog output.
- **Short-video editing style**: uses a first-shot hook, highlight ranking, beat-cut / speed-ramp suggestions, and 15-60 second duration control.
- **Multiple background music options**: produces several selectable BGM previews and search keywords for each style.
- **Choose a style and let the tool search direction for you**: pass `--music-style lofi` / `cinematic` / `travel` / `viral` to bias the returned BGM options and search phrases.

## Requirements

- Python 3.11+
- `ffmpeg`
- `ffprobe`

## Installation

Run directly with `PYTHONPATH=src`, or install locally:

- `python -m pip install -e .`

## Input formats

### 1) Directory input

If you only pass `--input-dir`, the tool scans common image/video files and uses file modification time as the shooting time.

### 2) Manifest input

Manifest gives better results because you can add scene descriptions and tags.

Example:

```json
[
  {
    "path": "/absolute/path/to/morning.mp4",
    "captured_at": "2026-04-05T08:30:00+08:00",
    "description": "出发前的街头和早餐",
    "tags": ["morning", "出发", "daily"]
  },
  {
    "path": "/absolute/path/to/sunset.mp4",
    "captured_at": "2026-04-05T18:00:00+08:00",
    "description": "海边日落高光",
    "tags": ["sunset", "hook", "highlight"]
  }
]
```

## Usage

### Generate automatically

- `PYTHONPATH=src python -m treasure_room.cli --manifest materials.json --output-dir output`

### Force both outputs

- `PYTHONPATH=src python -m treasure_room.cli --manifest materials.json --output-dir output --format both`

### Prefer a music style

- `PYTHONPATH=src python -m treasure_room.cli --manifest materials.json --output-dir output --music-style lofi`

### Only plan, do not render

- `PYTHONPATH=src python -m treasure_room.cli --manifest materials.json --output-dir output --skip-render`

## Output files

Typical output directory:

- `analysis.json`: overall decision and reasons
- `report.md`: readable summary
- `vlog_plan.json`: vlog editing plan
- `short_plan.json`: short-video editing plan
- `vlog.srt`: generated subtitles
- `vlog.mp4`: rendered vlog rough cut
- `short.mp4`: rendered short-video rough cut
- `*_*.mp3`: synthetic BGM preview options for selection

Each BGM option also includes recommended search keywords and providers such as:

- `YouTube Audio Library`
- `Pixabay Music`
- `Uppbeat`
- `Soundstripe`

## Notes

- This MVP focuses on **decision + planning + rough-cut rendering**.
- Subtitle text currently comes from asset descriptions / tags, which makes the tool usable without an ASR model.
- If you later want speech-to-text subtitles, beat detection, or real music-provider APIs, the current structure is ready to extend.
