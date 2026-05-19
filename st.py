import warnings

from core.utils.streamlit_localization import patch_streamlit_connection_error_text

patch_streamlit_connection_error_text()

import streamlit as st
import os, sys, time
import re
import shutil
from datetime import datetime
from ruamel.yaml import YAML

warnings.filterwarnings(
    "ignore",
    message="Torchaudio's I/O functions now support per-call backend dispatch.*",
    category=UserWarning,
)
from core.st_utils.download_video_section import download_video_section
from core.st_utils.error_display import render_error_box, summarize_error
from core.st_utils.imports_and_utils import (
    button_style,
    download_subtitle_zip_button,
    give_star_button,
)
from core.st_utils.sidebar_setting import page_setting
from core.st_utils.sidebar_setting import LANGS, TTS_METHODS, WHISPER_RUNTIMES
from core.st_utils.task_runner import TaskRunner
from core.utils.config_utils import load_key, update_key
from core.utils.delete_retry_dubbing import delete_dubbing_files
from core.utils.onekeycleanup import cleanup
from core.utils.preflight import run_preflight_checks
from translations.translations import translate as t

# SET PATH
current_dir = os.path.dirname(os.path.abspath(__file__))
os.environ["PATH"] += os.pathsep + current_dir
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(current_dir, ".env"))
except ImportError:
    pass

st.set_page_config(
    page_title="VideoLingo",
    page_icon="docs/logo.svg",
    layout="wide",
    initial_sidebar_state="expanded",
)

SUB_VIDEO = "output/output_sub.mp4"
DUB_VIDEO = "output/output_dub.mp4"
UPLOADED_SOURCE_SUBTITLE = "output/input_subtitle.srt"
CONFIG_PATH = "config.yaml"
CONFIG_BACKUP_DIR = "history/config_backups"
LOG_CANDIDATE_DIRS = ("output/log", "output/gpt_log")
TEXT_LOG_EXTENSIONS = {".txt", ".log", ".json", ".jsonl", ".srt", ".md"}


def _checkpoint(task_context):
    if task_context is not None:
        task_context.wait_if_paused()


def _file_state(path: str) -> str:
    return t("Ready") if os.path.exists(path) else t("Pending")


def _status_class(value: str) -> str:
    return "ready" if value == t("Ready") else "pending"


def _has_source_video() -> bool:
    try:
        from core import _1_ytdlp

        return bool(_1_ytdlp.find_video_files())
    except Exception:
        return False


def _preflight_errors(checks) -> list:
    return [check for check in checks if check.status == "error"]


def _render_checks(checks, compact: bool = False):
    icon_by_status = {"ok": "✅", "warning": "⚠️", "error": "❌"}
    for check in checks:
        line = f"{icon_by_status.get(check.status, '•')} **{check.name}**: {check.message}"
        st.caption(line) if compact else st.markdown(line)


def _run_and_store_preflight(
    key: str = "_main_preflight_checks",
    include_asr: bool = True,
    include_tts: bool = True,
):
    checks = run_preflight_checks(include_asr=include_asr, include_tts=include_tts)
    st.session_state[key] = checks
    return checks


def _ensure_task_ready(kind: str, include_asr: bool = True) -> bool:
    if kind in {"subtitle", "audio"} and not _has_source_video():
        st.warning(t("Please add a source video before starting this task."))
        return False
    if kind == "audio" and not os.path.exists(SUB_VIDEO):
        st.warning(t("Please generate subtitles before starting dubbing."))
        return False

    checks = _run_and_store_preflight(
        include_asr=include_asr if kind == "subtitle" else False,
        include_tts=kind == "audio",
    )
    errors = _preflight_errors(checks)
    if errors:
        st.error(t("Health check failed. Fix the items below before starting."))
        _render_checks(errors, compact=True)
        return False
    return True


def _confirm_danger(label: str, key: str) -> bool:
    return st.checkbox(
        t("Confirm: {action}").replace("{action}", label),
        key=f"{key}_confirm",
    )


def _latest_log_files(limit: int = 8) -> list[str]:
    files = []
    for log_dir in LOG_CANDIDATE_DIRS:
        if not os.path.isdir(log_dir):
            continue
        for name in os.listdir(log_dir):
            path = os.path.join(log_dir, name)
            if os.path.isfile(path) and os.path.splitext(name)[1].lower() in TEXT_LOG_EXTENSIONS:
                files.append(path)
    return sorted(files, key=lambda path: os.path.getmtime(path), reverse=True)[:limit]


def _tail_text(path: str, max_chars: int = 6000) -> str:
    if os.path.splitext(path)[1].lower() not in TEXT_LOG_EXTENSIONS:
        return t("This file is not a text log and cannot be previewed here.")
    try:
        with open(path, "rb") as file:
            file.seek(0, os.SEEK_END)
            size = file.tell()
            file.seek(max(0, size - max_chars))
            content = file.read()
            if b"\x00" in content:
                return t("This file is not a text log and cannot be previewed here.")
            return content.decode("utf-8", errors="replace")
    except Exception as exc:
        return t("Could not read log file: {error}").replace("{error}", str(exc))


def _render_logs_panel():
    with st.expander(t("Recent Logs"), expanded=False):
        files = _latest_log_files()
        if not files:
            st.caption(t("No recent logs found."))
            return
        selected = st.selectbox(
            t("Select log file"),
            options=files,
            format_func=lambda path: os.path.relpath(path, current_dir),
            key="recent_log_file",
        )
        st.code(_tail_text(selected), language="text")


def _render_config_backup_panel():
    with st.expander(t("Config Backup"), expanded=False):
        st.caption(t("Config files may contain API keys. Keep exported files private."))
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH, "rb") as file:
                st.download_button(
                    t("Export config.yaml"),
                    data=file.read(),
                    file_name="videolingo-config.yaml",
                    mime="application/x-yaml",
                    key="export_config_yaml",
                    use_container_width=True,
                )

        uploaded_config = st.file_uploader(
            t("Import config.yaml"),
            type=["yaml", "yml"],
            key="import_config_yaml",
        )
        if uploaded_config is None:
            return

        if not _confirm_danger(t("Import config.yaml"), "import_config_yaml"):
            st.warning(t("Confirm the action above to continue."))
            return

        if st.button(t("Apply imported config"), key="apply_imported_config", use_container_width=True):
            config_bytes = uploaded_config.getvalue()
            try:
                YAML().load(config_bytes.decode("utf-8"))
            except Exception as exc:
                st.error(t("Invalid YAML config: {error}").replace("{error}", str(exc)))
                return
            os.makedirs(CONFIG_BACKUP_DIR, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            backup_path = os.path.join(CONFIG_BACKUP_DIR, f"config-{stamp}.yaml")
            shutil.copy2(CONFIG_PATH, backup_path)
            with open(CONFIG_PATH, "wb") as file:
                file.write(config_bytes)
            st.success(
                t("Config imported. Previous config backed up to {path}").replace(
                    "{path}", backup_path
                )
            )
            st.rerun()


def _render_header():
    st.markdown(
        f"""
        <div class="vl-hero">
            <div class="vl-eyebrow">VideoLingo Studio</div>
            <div class="vl-title">{t("Connect the World, Frame by Frame")}</div>
            <p class="vl-subtitle">
                {t("Upload or download a video, generate polished subtitles, then create dubbed output from one focused workspace.")}
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_status_overview():
    try:
        from core import _1_ytdlp

        video_name = os.path.basename(_1_ytdlp.find_video_files())
    except Exception:
        video_name = t("No video selected")

    cards = [
        (t("Source"), video_name),
        (t("Subtitles"), _file_state(SUB_VIDEO)),
        (t("Dubbing"), _file_state(DUB_VIDEO)),
    ]
    cols = st.columns(3)
    for col, (label, value) in zip(cols, cards):
        with col:
            st.markdown(
                f"""
                <div class="vl-status-card {_status_class(value)}">
                    <div class="vl-status-label">{label}</div>
                    <div class="vl-status-value">{value}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def _render_quick_setup_panel():
    """Keep common workflow settings visible without crowding the sidebar."""
    st.markdown(
        f"""
        <div class="vl-config-heading">
            <div>
                <div class="vl-section-kicker">{t("Common Settings")}</div>
                <div class="vl-config-title">{t("Production Setup")}</div>
            </div>
            <div class="vl-config-copy">
                {t("Only the settings you change often live here. Provider keys and voice details stay in Advanced Settings.")}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.container(border=True):
        top_cols = st.columns([1.05, 1.1, 1, 1])
        with top_cols[0]:
            current_lang = load_key("whisper.language")
            source_lang = st.selectbox(
                t("Recog Lang"),
                options=list(LANGS.keys()),
                index=list(LANGS.values()).index(current_lang)
                if current_lang in LANGS.values()
                else 0,
                key="main_source_lang",
            )
            if LANGS[source_lang] != current_lang:
                update_key("whisper.language", LANGS[source_lang])
                st.rerun()

        with top_cols[1]:
            target_language = st.text_input(
                t("Target Lang"),
                value=load_key("target_language"),
                key="main_target_language",
            )
            if target_language != load_key("target_language"):
                update_key("target_language", target_language)
                st.rerun()

        with top_cols[2]:
            current_runtime = load_key("whisper.runtime")
            runtime = st.selectbox(
                t("WhisperX Runtime"),
                options=WHISPER_RUNTIMES,
                index=WHISPER_RUNTIMES.index(current_runtime)
                if current_runtime in WHISPER_RUNTIMES
                else 0,
                key="main_whisper_runtime",
            )
            if runtime != current_runtime:
                update_key("whisper.runtime", runtime)
                st.rerun()

        with top_cols[3]:
            current_tts_method = load_key("tts_method")
            if current_tts_method not in TTS_METHODS:
                current_tts_method = "doubao_tts"
            select_tts = st.selectbox(
                t("TTS Method"),
                options=TTS_METHODS,
                index=TTS_METHODS.index(current_tts_method),
                key="main_tts_method",
            )
            if select_tts != current_tts_method:
                update_key("tts_method", select_tts)
                st.rerun()

        toggle_cols = st.columns([1, 1, 2])
        with toggle_cols[0]:
            demucs = st.toggle(
                t("Vocal separation enhance"),
                value=load_key("demucs"),
                key="main_demucs",
            )
            if demucs != load_key("demucs"):
                update_key("demucs", demucs)
                st.rerun()

        with toggle_cols[1]:
            burn_subtitles = st.toggle(
                t("Burn-in Subtitles"),
                value=load_key("burn_subtitles"),
                key="main_burn_subtitles",
            )
            if burn_subtitles != load_key("burn_subtitles"):
                update_key("burn_subtitles", burn_subtitles)
                st.rerun()


def _render_step_intro(
    kicker: str,
    title: str,
    steps: list[str],
    status_label: str,
    status_state: str,
):
    step_items = "".join(
        f"<div><strong>{index}.</strong> {step}</div>"
        for index, step in enumerate(steps, 1)
    )
    st.markdown(
        f"""
        <div class="vl-step-head">
            <div>
                <div class="vl-section-kicker">{kicker}</div>
                <h2>{title}</h2>
            </div>
            <div class="vl-step-badge {status_state}">{status_label}</div>
        </div>
        <div class="vl-step-list">{step_items}</div>
        """,
        unsafe_allow_html=True,
    )


def _render_run_panel(state: str, title: str, detail: str = ""):
    st.markdown(
        f"""
        <div class="vl-run-panel {state}">
            <div class="vl-run-title">{title}</div>
            <div class="vl-run-detail">{detail}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_result_header(title: str, detail: str):
    st.markdown(
        f"""
        <div class="vl-result-header">{title}</div>
        <div class="vl-muted-note">{detail}</div>
        """,
        unsafe_allow_html=True,
    )


def _render_video_download_button(
    video_path: str, label: str, key: str, file_name: str | None = None
):
    """Render an explicit download button for generated video files."""
    if not os.path.exists(video_path):
        return
    with open(video_path, "rb") as video_file:
        st.download_button(
            label=label,
            data=video_file.read(),
            file_name=file_name or os.path.basename(video_path),
            mime="video/mp4",
            key=key,
            use_container_width=True,
        )


def _build_subtitle_download_name(video_path: str) -> str:
    """Build download name like: <original-name>-中英.mp4."""
    default_ext = os.path.splitext(video_path)[1] or ".mp4"
    original_name = _original_video_stem()
    if original_name:
        return f"{original_name}（中英）{default_ext}"
    return f"字幕视频（中英）{default_ext}"


def _original_video_stem() -> str:
    try:
        from core import _1_ytdlp

        original_video = _1_ytdlp.find_video_files()
        original_name = os.path.splitext(os.path.basename(original_video))[0]
        original_name = re.sub(r"[_-]+", " ", original_name)
        original_name = re.sub(r"\s+", " ", original_name).strip()
        return original_name
    except Exception:
        return ""


def _build_dub_download_name(video_path: str) -> str:
    default_ext = os.path.splitext(video_path)[1] or ".mp4"
    original_name = _original_video_stem()
    if original_name:
        return f"{original_name}（配音）{default_ext}"
    return f"配音视频{default_ext}"


def _build_subtitle_zip_name() -> str:
    original_name = _original_video_stem()
    if original_name:
        return f"{original_name}（字幕文件）.zip"
    return "字幕文件.zip"


# ─── Task control UI (auto-refreshes every 1s while task is active) ───


@st.fragment(run_every=1)
def _task_control_panel(runner_key: str):
    """Renders progress bar + pause/stop buttons. Auto-refreshes every 1s."""
    runner = TaskRunner.get(st.session_state, runner_key)

    if runner.state == "idle":
        return

    # Progress
    step_text = (
        f"({runner.current_step + 1}/{runner.total_steps}) {runner.current_label}"
        if runner.current_step >= 0
        else ""
    )

    if runner.is_active:
        if runner.state == "paused":
            _render_run_panel("paused", t("Paused"), step_text)
        else:
            _render_run_panel("running", t("Running..."), step_text)
        st.progress(runner.progress)

        # Control buttons
        col1, col2 = st.columns(2)
        with col1:
            if runner.state == "paused":
                if st.button(
                    f"▶️ {t('Resume')}",
                    key=f"{runner_key}_resume",
                    use_container_width=True,
                ):
                    runner.resume()
                    st.rerun()
            else:
                if st.button(
                    f"⏸️ {t('Pause')}",
                    key=f"{runner_key}_pause",
                    use_container_width=True,
                ):
                    runner.pause()
                    st.rerun()
        with col2:
            if st.button(
                f"⏹️ {t('Stop')}",
                key=f"{runner_key}_stop",
                use_container_width=True,
            ):
                runner.stop()
                st.rerun()

    elif runner.state == "completed":
        _render_run_panel("running", t("Task completed!"), t("Preparing results..."))
        st.progress(1.0)
        runner.reset()
        time.sleep(0.5)
        st.rerun(scope="app")

    elif runner.state == "stopped":
        _render_run_panel("stopped", t("Task stopped"), step_text)
        if st.button(t("OK"), key=f"{runner_key}_ack_stop", use_container_width=True):
            runner.reset()
            st.rerun(scope="app")

    elif runner.state == "error":
        summary = summarize_error(runner.error_msg, default_title=t("Task error"))
        _render_run_panel("error", t("Task error"), summary.cause)
        render_error_box(runner.error_msg, default_title=t("Task error"), key=f"{runner_key}_task")
        if st.button(t("OK"), key=f"{runner_key}_ack_error", use_container_width=True):
            runner.reset()
            st.rerun(scope="app")


# ─── Text processing ───


def _text_step_labels(use_uploaded_subtitles: bool = False) -> list[str]:
    if use_uploaded_subtitles:
        return [
            t("Import uploaded SRT subtitles"),
            t("Summarization and multi-step translation"),
            t("Cutting and aligning long subtitles"),
            t("Generating timeline and subtitles"),
            t("Merging subtitles into the video"),
        ]
    return [
        t("WhisperX word-level transcription"),
        t("Sentence segmentation using NLP and LLM"),
        t("Summarization and multi-step translation"),
        t("Cutting and aligning long subtitles"),
        t("Generating timeline and subtitles"),
        t("Merging subtitles into the video"),
    ]


def _clear_subtitle_pipeline_outputs():
    from core.utils.models import (
        _2_CLEANED_CHUNKS,
        _3_1_SPLIT_BY_NLP,
        _3_2_SPLIT_BY_MEANING,
        _4_1_TERMINOLOGY,
        _4_2_TRANSLATION,
        _5_REMERGED,
        _5_SPLIT_SUB,
    )

    output_files = [
        _2_CLEANED_CHUNKS,
        _3_1_SPLIT_BY_NLP,
        _3_2_SPLIT_BY_MEANING,
        _4_1_TERMINOLOGY,
        _4_2_TRANSLATION,
        _5_SPLIT_SUB,
        _5_REMERGED,
        SUB_VIDEO,
        "output/src.srt",
        "output/trans.srt",
        "output/src_trans.srt",
        "output/trans_src.srt",
        "output/audio/src_subs_for_audio.srt",
        "output/audio/trans_subs_for_audio.srt",
    ]
    for path in output_files:
        if os.path.exists(path):
            os.remove(path)


def _save_uploaded_source_subtitle(uploaded_subtitle) -> None:
    os.makedirs(os.path.dirname(UPLOADED_SOURCE_SUBTITLE), exist_ok=True)
    with open(UPLOADED_SOURCE_SUBTITLE, "wb") as file:
        file.write(uploaded_subtitle.getbuffer())


def _get_text_steps(use_uploaded_subtitles: bool = False):
    """Return the subtitle processing steps as (label, callable) list."""
    from core import _7_sub_into_vid

    if use_uploaded_subtitles:
        return [
            (t("Import uploaded SRT subtitles"), _run_uploaded_subtitle_import),
            (
                t("Summarization and multi-step translation"),
                _run_summary_translate_steps,
            ),
            (
                t("Cutting and aligning long subtitles"),
                _run_subtitle_align_steps,
            ),
            (
                t("Merging subtitles into the video"),
                _7_sub_into_vid.merge_subtitles_to_video,
            ),
        ]

    from core import _2_asr

    steps = [
        (t("WhisperX word-level transcription"), _2_asr.transcribe),
        (
            t("Sentence segmentation using NLP and LLM"),
            _run_text_split_steps,
        ),
        (
            t("Summarization and multi-step translation"),
            _run_summary_translate_steps,
        ),
        (
            t("Cutting and aligning long subtitles"),
            _run_subtitle_align_steps,
        ),
        (
            t("Merging subtitles into the video"),
            _7_sub_into_vid.merge_subtitles_to_video,
        ),
    ]
    return steps


def _run_uploaded_subtitle_import(task_context=None):
    from core.subtitle_import import import_srt_as_transcript

    import_srt_as_transcript(UPLOADED_SOURCE_SUBTITLE)
    _checkpoint(task_context)


def _run_text_split_steps(task_context=None):
    from core import _3_1_split_nlp, _3_2_split_meaning

    _3_1_split_nlp.split_by_spacy()
    _checkpoint(task_context)
    _3_2_split_meaning.split_sentences_by_meaning()


def _run_summary_translate_steps(task_context=None):
    from core import _4_1_summarize, _4_2_translate

    _4_1_summarize.get_summary()
    _checkpoint(task_context)
    _4_2_translate.translate_all(task_context=task_context)


def _run_subtitle_align_steps(task_context=None):
    from core import _5_split_sub, _6_gen_sub

    _5_split_sub.split_for_sub_main()
    _checkpoint(task_context)
    _6_gen_sub.align_timestamp_main()


def text_processing_section():
    runner = TaskRunner.get(st.session_state, "_text_runner")
    use_uploaded_subtitles = st.session_state.get("text_subtitle_source") == "upload_srt"

    with st.container(border=True):
        _render_step_intro(
            t("Step 2"),
            t("Translate and Generate Subtitles"),
            _text_step_labels(use_uploaded_subtitles),
            t("Ready")
            if os.path.exists(SUB_VIDEO)
            else t("In progress")
            if runner.is_active
            else t("Pending"),
            "ready"
            if os.path.exists(SUB_VIDEO)
            else "active"
            if runner.is_active
            else "pending",
        )

        if not os.path.exists(SUB_VIDEO):
            if runner.is_active:
                _task_control_panel("_text_runner")
            elif runner.is_done:
                _task_control_panel("_text_runner")
            elif not _has_source_video():
                st.info(t("Add a source video in Step 1 to enable subtitle processing."))
            else:
                subtitle_source = st.radio(
                    t("Subtitle source"),
                    options=["transcribe", "upload_srt"],
                    format_func=lambda value: t("Use existing SRT subtitles")
                    if value == "upload_srt"
                    else t("Transcribe video with WhisperX"),
                    key="text_subtitle_source",
                    horizontal=True,
                )
                use_uploaded_subtitles = subtitle_source == "upload_srt"
                uploaded_subtitle = None
                if use_uploaded_subtitles:
                    uploaded_subtitle = st.file_uploader(
                        t("Upload source subtitle (.srt)"),
                        type=["srt"],
                        key="source_srt_file",
                        help=t("Upload the subtitles you already have. VideoLingo will skip WhisperX and translate these lines."),
                    )

                button_label = (
                    t("Start Translating Uploaded Subtitles")
                    if use_uploaded_subtitles
                    else t("Start Processing Subtitles")
                )
                if st.button(
                    button_label,
                    key="text_processing_button",
                    type="primary",
                    use_container_width=True,
                ):
                    if use_uploaded_subtitles and uploaded_subtitle is None:
                        st.warning(t("Please upload a source SRT subtitle file before starting."))
                        return False
                    if not _ensure_task_ready("subtitle", include_asr=not use_uploaded_subtitles):
                        return False
                    if use_uploaded_subtitles:
                        _clear_subtitle_pipeline_outputs()
                        _save_uploaded_source_subtitle(uploaded_subtitle)
                    steps = _get_text_steps(use_uploaded_subtitles=use_uploaded_subtitles)
                    runner.start(steps)
                    st.rerun()
        else:
            if load_key("burn_subtitles"):
                st.video(SUB_VIDEO)
            _render_result_header(
                t("Subtitle output is ready"),
                t("Review the generated video, download subtitle files, or archive this project."),
            )
            col1, col2, col3 = st.columns(3)
            with col1:
                _render_video_download_button(
                    SUB_VIDEO,
                    t("Download subtitled video"),
                    "download_subtitled_video",
                    file_name=_build_subtitle_download_name(SUB_VIDEO),
                )
            with col2:
                download_subtitle_zip_button(
                    text=t("Download All Srt Files"),
                    key="download_all_srt_files",
                    use_container_width=True,
                    file_name=_build_subtitle_zip_name(),
                )
            with col3:
                can_archive_text = _confirm_danger(
                    t("Archive to 'history'"), "cleanup_in_text_processing"
                )
                if st.button(
                    t("Archive to 'history'"),
                    key="cleanup_in_text_processing",
                    use_container_width=True,
                    disabled=not can_archive_text,
                ):
                    cleanup()
                    st.rerun()
            return True


# ─── Audio processing ───


def _get_audio_steps():
    """Return the audio/dubbing processing steps as (label, callable) list."""
    from core import _9_refer_audio, _10_gen_audio, _11_merge_audio, _12_dub_to_vid

    steps = [
        (
            t("Generate audio tasks and chunks"),
            _run_audio_task_steps,
        ),
        (t("Extract reference audio"), _9_refer_audio.extract_refer_audio_main),
        (t("Generate and merge audio files"), _10_gen_audio.gen_audio),
        (t("Merge full audio"), _11_merge_audio.merge_full_audio),
        (t("Merge final audio into video"), _12_dub_to_vid.merge_video_audio),
    ]
    return steps


def _run_audio_task_steps(task_context=None):
    from core import _8_1_audio_task, _8_2_dub_chunks

    _8_1_audio_task.gen_audio_task_main()
    _checkpoint(task_context)
    _8_2_dub_chunks.gen_dub_chunks()


def audio_processing_section():
    runner = TaskRunner.get(st.session_state, "_audio_runner")

    with st.container(border=True):
        _render_step_intro(
            t("Step 3"),
            t("Dubbing"),
            [
                t("Generate audio tasks and chunks"),
                t("Extract reference audio"),
                t("Generate and merge audio files"),
                t("Merge final audio into video"),
            ],
            t("Ready")
            if os.path.exists(DUB_VIDEO)
            else t("In progress")
            if runner.is_active
            else t("Pending"),
            "ready"
            if os.path.exists(DUB_VIDEO)
            else "active"
            if runner.is_active
            else "pending",
        )

        if not os.path.exists(DUB_VIDEO):
            if runner.is_active:
                _task_control_panel("_audio_runner")
            elif runner.is_done:
                _task_control_panel("_audio_runner")
            elif not os.path.exists(SUB_VIDEO):
                st.info(t("Generate subtitles in Step 2 to enable dubbing."))
            else:
                if st.button(
                    t("Start Audio Processing"),
                    key="audio_processing_button",
                    type="primary",
                    use_container_width=True,
                ):
                    if not _ensure_task_ready("audio"):
                        return
                    steps = _get_audio_steps()
                    runner.start(steps)
                    st.rerun()
        else:
            _render_result_header(
                t("Dubbing output is ready"),
                t("Review the dubbed video, download the final file, or clean up dubbing artifacts."),
            )
            if load_key("burn_subtitles"):
                st.video(DUB_VIDEO)
            col1, col2, col3 = st.columns(3)
            with col1:
                _render_video_download_button(
                    DUB_VIDEO,
                    t("Download dubbed video"),
                    "download_dubbed_video",
                    file_name=_build_dub_download_name(DUB_VIDEO),
                )
            with col2:
                can_delete_dubbing = _confirm_danger(
                    t("Delete dubbing files"), "delete_dubbing_files"
                )
                if st.button(
                    t("Delete dubbing files"),
                    key="delete_dubbing_files",
                    use_container_width=True,
                    disabled=not can_delete_dubbing,
                ):
                    delete_dubbing_files()
                    st.rerun()
            with col3:
                can_archive_audio = _confirm_danger(
                    t("Archive to 'history'"), "cleanup_in_audio_processing"
                )
                if st.button(
                    t("Archive to 'history'"),
                    key="cleanup_in_audio_processing",
                    use_container_width=True,
                    disabled=not can_archive_audio,
                ):
                    cleanup()
                    st.rerun()


# ─── Main ───


def main():
    st.markdown(button_style, unsafe_allow_html=True)
    # add settings
    with st.sidebar:
        st.image("docs/logo.png", width=300)
        page_setting()
        _render_logs_panel()
        _render_config_backup_panel()
        st.markdown(give_star_button, unsafe_allow_html=True)
    _render_header()
    _render_status_overview()
    _render_quick_setup_panel()
    st.markdown('<div class="vl-divider"></div>', unsafe_allow_html=True)
    download_video_section()
    text_processing_section()
    audio_processing_section()


if __name__ == "__main__":
    main()
