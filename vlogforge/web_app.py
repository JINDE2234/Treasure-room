from __future__ import annotations

import shutil
import uuid
from pathlib import Path

from vlogforge.pipeline import RunConfig, plan_to_dict, run_pipeline


def _repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def main() -> None:
    try:
        import streamlit as st
    except ImportError as e:
        raise SystemExit(
            "请先安装 Web 依赖：pip install streamlit\n"
            "然后运行：streamlit run vlogforge/web_app.py"
        ) from e

    root = _repo_root()
    default_presets = root / "config" / "bgm_presets.json"
    default_lib = root / "bgm_library"
    default_out = root / "output"

    st.set_page_config(page_title="VlogForge", page_icon="🎬", layout="centered")
    st.title("VlogForge")
    st.caption(
        "上传素材，自动判断可生成 vlog / 短视频，并导出成片。"
        " 本地使用需安装 ffmpeg；若部署到云端（如 Streamlit Community Cloud），服务器会安装 ffmpeg，你只需打开网页上传即可。"
    )

    uploads = st.file_uploader(
        "拖拽或点击上传素材",
        type=["mp4", "mov", "mkv", "webm", "avi", "m4v", "jpg", "jpeg", "png", "webp", "mp3", "m4a", "wav", "aac", "flac", "ogg"],
        accept_multiple_files=True,
        help="支持多选；与桌面软件类似的「选择文件」体验",
    )

    col1, col2 = st.columns(2)
    with col1:
        w = st.number_input("输出宽度", min_value=640, max_value=3840, value=1280, step=64)
    with col2:
        h = st.number_input("输出高度", min_value=360, max_value=2160, value=720, step=36)

    mute_vlog = st.checkbox("vlog 静音原片人声（仅保留配乐）", value=False)

    st.subheader("配乐")
    bgm_mode = st.radio(
        "配乐来源",
        ("不使用配乐", "本地曲库（bgm_library）", "上传一首配乐", "按风格搜索（需 FREESOUND_API_KEY）"),
        horizontal=False,
    )

    bgm_index: int | None = None
    bgm_path: Path | None = None
    style: str | None = None

    lib = sorted(
        [p for p in default_lib.iterdir() if p.suffix.lower() in {".mp3", ".m4a", ".wav", ".aac", ".flac"} and p.is_file()],
        key=lambda p: p.name.lower(),
    )

    if bgm_mode == "本地曲库（bgm_library）":
        if lib:
            labels = [f"[{i}] {p.name}" for i, p in enumerate(lib)]
            choice = st.selectbox("选择一首", range(len(labels)), format_func=lambda i: labels[i])
            bgm_index = int(choice)
        else:
            st.info(f"请将音频文件放入 `{default_lib}` 后刷新页面。")
    elif bgm_mode == "上传一首配乐":
        up_bgm = st.file_uploader("上传配乐", type=["mp3", "wav", "m4a", "aac", "flac"])
        if up_bgm is not None:
            session_dir = root / "output" / ".web_session"
            session_dir.mkdir(parents=True, exist_ok=True)
            dest = session_dir / f"upload_bgm_{uuid.uuid4().hex}{Path(up_bgm.name).suffix}"
            dest.write_bytes(up_bgm.getvalue())
            bgm_path = dest
    elif bgm_mode == "按风格搜索（需 FREESOUND_API_KEY）":
        style = st.text_input("风格关键词", placeholder="例如：轻松、抖音、电影感")

    short_override = st.text_input("短视频目标时长（秒，可选）", placeholder="留空则自动 15–60 秒")
    short_seconds: float | None = None
    if short_override.strip():
        try:
            short_seconds = float(short_override.strip())
        except ValueError:
            st.warning("时长请输入数字")

    plan_only = st.checkbox("仅分析（不渲染视频）", value=False)

    if st.button("开始处理", type="primary", disabled=not uploads):
        session_upload = root / "output" / ".web_uploads" / uuid.uuid4().hex
        session_upload.mkdir(parents=True, exist_ok=True)
        try:
            paths: list[Path] = []
            for i, f in enumerate(uploads):
                name = Path(f.name).name
                dest = session_upload / f"{i:03d}_{name}"
                dest.write_bytes(f.getvalue())
                paths.append(dest)

            cfg = RunConfig(
                input_paths=paths,
                out_dir=default_out,
                presets_path=default_presets,
                bgm_library=default_lib,
                bgm_index=bgm_index,
                bgm_path=bgm_path,
                style=(style or None) if bgm_mode == "按风格搜索（需 FREESOUND_API_KEY）" else None,
                plan_only=plan_only,
                short_seconds=short_seconds,
                no_bgm=(bgm_mode == "不使用配乐"),
                mute_vlog_voice=mute_vlog,
                width=int(w),
                height=int(h),
            )

            with st.spinner("处理中，请稍候…"):
                try:
                    result = run_pipeline(cfg)
                except Exception as e:
                    st.error(str(e))
                    return

            st.success("完成")
            st.json(plan_to_dict(result.plan))

            for line in result.messages:
                st.text(line)

            if result.vlog_mp4 and result.vlog_mp4.exists():
                st.subheader("Vlog 预览")
                st.video(str(result.vlog_mp4))
                with open(result.vlog_mp4, "rb") as vf:
                    st.download_button("下载 Vlog MP4", vf.read(), file_name=result.vlog_mp4.name, mime="video/mp4")
            if result.srt_path and result.srt_path.exists():
                st.download_button(
                    "下载字幕 SRT",
                    result.srt_path.read_bytes(),
                    file_name=result.srt_path.name,
                    mime="text/plain",
                )

            if result.short_mp4 and result.short_mp4.exists():
                st.subheader("短视频预览")
                st.video(str(result.short_mp4))
                with open(result.short_mp4, "rb") as sf:
                    st.download_button("下载短视频 MP4", sf.read(), file_name=result.short_mp4.name, mime="video/mp4")
        finally:
            shutil.rmtree(session_upload, ignore_errors=True)


if __name__ == "__main__":
    main()
