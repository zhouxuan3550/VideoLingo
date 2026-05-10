import warnings

from core.utils.streamlit_localization import patch_streamlit_connection_error_text

patch_streamlit_connection_error_text()

import streamlit as st
import os, sys, time
import re

warnings.filterwarnings(
    "ignore",
    message="Torchaudio's I/O functions now support per-call backend dispatch.*",
    category=UserWarning,
)
from core.st_utils.download_video_section import download_video_section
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


def _checkpoint(task_context):
    if task_context is not None:
        task_context.wait_if_paused()


def _file_state(path: str) -> str:
    return t("Ready") if os.path.exists(path) else t("Pending")


def _status_class(value: str) -> str:
    return "ready" if value == t("Ready") else "pending"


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
    try:
        from core import _1_ytdlp

        original_video = _1_ytdlp.find_video_files()
        original_name = os.path.splitext(os.path.basename(original_video))[0]
        # Normalize separators to readable spaces (no underscore, no hyphen)
        original_name = re.sub(r"[_-]+", " ", original_name)
        original_name = re.sub(r"\s+", " ", original_name).strip()
        if original_name:
            return f"{original_name}（中英）{default_ext}"
    except Exception:
        pass
    return f"字幕视频（中英）{default_ext}"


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
        _render_run_panel("error", t("Task error"), runner.error_msg)
        if st.button(t("OK"), key=f"{runner_key}_ack_error", use_container_width=True):
            runner.reset()
            st.rerun(scope="app")


# ─── Text processing ───


def _get_text_steps():
    """Return the subtitle processing steps as (label, callable) list."""
    from core import _2_asr, _7_sub_into_vid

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

    with st.container(border=True):
        _render_step_intro(
            t("Step 2"),
            t("Translate and Generate Subtitles"),
            [
                t("WhisperX word-level transcription"),
                t("Sentence segmentation using NLP and LLM"),
                t("Summarization and multi-step translation"),
                t("Cutting and aligning long subtitles"),
                t("Generating timeline and subtitles"),
                t("Merging subtitles into the video"),
            ],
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
            else:
                if st.button(
                    t("Start Processing Subtitles"),
                    key="text_processing_button",
                    type="primary",
                    use_container_width=True,
                ):
                    steps = _get_text_steps()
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
                )
            with col3:
                if st.button(
                    t("Archive to 'history'"),
                    key="cleanup_in_text_processing",
                    use_container_width=True,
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
            else:
                if st.button(
                    t("Start Audio Processing"),
                    key="audio_processing_button",
                    type="primary",
                    use_container_width=True,
                ):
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
                )
            with col2:
                if st.button(
                    t("Delete dubbing files"),
                    key="delete_dubbing_files",
                    use_container_width=True,
                ):
                    delete_dubbing_files()
                    st.rerun()
            with col3:
                if st.button(
                    t("Archive to 'history'"),
                    key="cleanup_in_audio_processing",
                    use_container_width=True,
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
