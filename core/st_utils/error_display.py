import re
from dataclasses import dataclass

import streamlit as st

from translations.translations import translate as t

ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


@dataclass
class ErrorSummary:
    title: str
    cause: str
    suggestions: list[str]
    raw: str


def clean_error_text(error, max_chars: int = 12000) -> str:
    text = str(error or "")
    text = ANSI_RE.sub("", text)
    text = CONTROL_RE.sub("", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if len(text) > max_chars:
        text = text[-max_chars:]
        text = t("Error log was too long; showing the last part only.") + "\n\n" + text
    return text or t("No error details were returned.")


def summarize_error(error, default_title: str | None = None) -> ErrorSummary:
    raw = clean_error_text(error)
    lowered = raw.lower()

    if "sign in to confirm" in lowered or "youtube authentication still failed" in lowered:
        return ErrorSummary(
            t("YouTube authentication failed"),
            t("YouTube rejected the current browser/cookies login state."),
            [
                t("Open YouTube in the selected browser profile and confirm it is logged in."),
                t("Open youtube.com/robots.txt once in that same profile, then retry."),
                t("If it still fails, upload a fresh Netscape-format cookies.txt."),
            ],
            raw,
        )

    if "netscape" in lowered and "cookies" in lowered:
        return ErrorSummary(
            t("cookies.txt format is invalid"),
            t("The selected file is not a Netscape-format cookies export."),
            [
                t("Export cookies with a browser extension instead of saving a web page."),
                t("Make sure the exported file contains youtube.com cookies."),
            ],
            raw,
        )

    if "requested format is not available" in lowered or "only images are available" in lowered:
        return ErrorSummary(
            t("Requested video quality is unavailable"),
            t("The selected resolution or format cannot be downloaded for this video."),
            [
                t("Try switching the resolution to Best."),
                t("If YouTube authentication is enabled, verify the browser/cookies state."),
            ],
            raw,
        )

    if "ffmpeg" in lowered:
        return ErrorSummary(
            t("FFmpeg processing failed"),
            t("The video/audio processing command failed."),
            [
                t("Run Health Check to verify FFmpeg and subtitle filter support."),
                t("Check whether the source file path contains unusual characters."),
            ],
            raw,
        )

    if "api key" in lowered or "unauthorized" in lowered or "401" in lowered:
        return ErrorSummary(
            t("API authentication failed"),
            t("The configured API key or provider endpoint was rejected."),
            [
                t("Check API Key, Base URL, and model name in Advanced Settings."),
                t("Use Check API before starting a long task."),
            ],
            raw,
        )

    if "rate limit" in lowered or "429" in lowered:
        return ErrorSummary(
            t("Provider rate limit reached"),
            t("The provider temporarily refused more requests."),
            [
                t("Wait a moment and retry."),
                t("If this happens often, lower concurrency or switch provider/model."),
            ],
            raw,
        )

    if "timeout" in lowered or "connection" in lowered or "network" in lowered:
        return ErrorSummary(
            t("Network request failed"),
            t("A network request timed out or could not connect."),
            [
                t("Check the network/proxy connection."),
                t("Retry after the provider or YouTube page is reachable."),
            ],
            raw,
        )

    if "length mismatch" in lowered:
        return ErrorSummary(
            t("Translation result format mismatch"),
            t("The LLM returned a result whose length did not match the expected subtitle blocks."),
            [
                t("Retry the task; cached partial results may help it continue faster."),
                t("If it repeats, try another model or enable JSON format support only if the model supports it."),
            ],
            raw,
        )

    if "filenotfound" in lowered or "no such file" in lowered:
        return ErrorSummary(
            t("Required file is missing"),
            t("A needed intermediate file was not found."),
            [
                t("Confirm the previous step completed successfully."),
                t("If files were moved manually, restart from the earlier step."),
            ],
            raw,
        )

    return ErrorSummary(
        default_title or t("Task failed"),
        t("VideoLingo hit an unexpected error."),
        [
            t("Open the raw error details below for the exact traceback."),
            t("If this happened after changing settings, run Health Check and retry."),
        ],
        raw,
    )


def render_error_box(error, default_title: str | None = None, key: str | None = None) -> ErrorSummary:
    summary = summarize_error(error, default_title=default_title)
    st.error(summary.title)
    st.markdown(f"**{t('Likely cause')}**: {summary.cause}")
    st.markdown(f"**{t('Recommended next steps')}**")
    for suggestion in summary.suggestions:
        st.markdown(f"- {suggestion}")
    with st.expander(t("Show raw error details"), expanded=False):
        st.code(summary.raw, language="text")
    return summary
