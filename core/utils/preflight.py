from __future__ import annotations

import importlib.util
import subprocess
from dataclasses import dataclass

from core.utils.config_utils import get_ffmpeg_executable, load_key


@dataclass
class PreflightCheck:
    name: str
    status: str
    message: str


def _is_blank_or_placeholder(value) -> bool:
    text = str(value or "").strip()
    if not text:
        return True
    lowered = text.lower()
    return lowered.startswith("your_") or lowered.startswith("your ") or "your_" in lowered


def _add(checks: list[PreflightCheck], name: str, ok: bool, message: str) -> None:
    checks.append(PreflightCheck(name, "ok" if ok else "error", message))


def _add_warn(checks: list[PreflightCheck], name: str, message: str) -> None:
    checks.append(PreflightCheck(name, "warning", message))


def _has_module(module_name: str) -> bool:
    return importlib.util.find_spec(module_name) is not None


def _check_ffmpeg(checks: list[PreflightCheck]) -> None:
    ffmpeg = get_ffmpeg_executable()
    try:
        result = subprocess.run(
            [ffmpeg, "-version"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        _add(checks, "FFmpeg", result.returncode == 0, f"Using {ffmpeg}")
    except Exception as exc:
        _add(checks, "FFmpeg", False, f"Cannot run ffmpeg: {exc}")
        return

    try:
        result = subprocess.run(
            [ffmpeg, "-hide_banner", "-filters"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        filters = (result.stdout or "") + (result.stderr or "")
        has_subtitles = any(
            len(parts := line.split()) >= 2 and parts[1] == "subtitles"
            for line in filters.splitlines()
        )
        if load_key("burn_subtitles"):
            _add(
                checks,
                "FFmpeg subtitles filter",
                has_subtitles,
                "Required for burn-in subtitles",
            )
        elif not has_subtitles:
            _add_warn(
                checks,
                "FFmpeg subtitles filter",
                "Missing, but burn-in subtitles are disabled",
            )
    except Exception as exc:
        _add_warn(checks, "FFmpeg subtitles filter", f"Could not inspect filters: {exc}")


def _check_llm(checks: list[PreflightCheck]) -> None:
    _add(checks, "LLM API key", not _is_blank_or_placeholder(load_key("api.key")), "Configured")
    _add(checks, "LLM base URL", not _is_blank_or_placeholder(load_key("api.base_url")), load_key("api.base_url"))
    _add(checks, "LLM model", not _is_blank_or_placeholder(load_key("api.model")), load_key("api.model"))


def _check_asr(checks: list[PreflightCheck]) -> None:
    runtime = load_key("whisper.runtime")
    valid_runtimes = {"local", "cloud", "elevenlabs"}
    _add(checks, "Whisper runtime", runtime in valid_runtimes, str(runtime))
    if runtime == "local":
        _add(checks, "whisperx package", _has_module("whisperx"), "Required for local ASR")
    elif runtime == "cloud":
        _add(
            checks,
            "WhisperX 302 API key",
            not _is_blank_or_placeholder(load_key("whisper.whisperX_302_api_key")),
            "Required for cloud ASR",
        )
    elif runtime == "elevenlabs":
        _add(
            checks,
            "ElevenLabs API key",
            not _is_blank_or_placeholder(load_key("whisper.elevenlabs_api_key")),
            "Required for ElevenLabs ASR",
        )


def _check_tts(checks: list[PreflightCheck]) -> None:
    method = load_key("tts_method")
    valid_methods = {
        "azure_tts",
        "openai_tts",
        "fish_tts",
        "sf_fish_tts",
        "edge_tts",
        "custom_tts",
        "doubao_tts",
        "gpt_sovits",
        "sf_cosyvoice2",
        "f5tts",
    }
    _add(checks, "TTS method", method in valid_methods, str(method))

    required_keys = {
        "azure_tts": ["azure_tts.api_key", "azure_tts.voice"],
        "openai_tts": ["openai_tts.api_key", "openai_tts.voice"],
        "fish_tts": ["fish_tts.api_key", "fish_tts.character"],
        "sf_fish_tts": ["sf_fish_tts.api_key"],
        "custom_tts": ["custom_tts.api_key", "custom_tts.endpoint", "custom_tts.voice_type"],
        "doubao_tts": ["doubao_tts.api_key", "doubao_tts.endpoint", "doubao_tts.voice_type"],
        "sf_cosyvoice2": ["sf_cosyvoice2.api_key"],
        "f5tts": ["f5tts.302_api"],
    }
    for key in required_keys.get(method, []):
        _add(
            checks,
            f"TTS config: {key}",
            not _is_blank_or_placeholder(load_key(key)),
            "Configured",
        )

    if method == "edge_tts":
        _add(checks, "edge-tts package", _has_module("edge_tts"), "Required for Edge TTS")
    if method in {"custom_tts", "doubao_tts"}:
        auth_mode = str(load_key(f"{method}.auth_mode") or "").strip()
        _add(checks, f"{method}.auth_mode", auth_mode in {"x-api-key", "bearer"}, auth_mode)


def run_preflight_checks(include_asr: bool = True, include_tts: bool = True) -> list[PreflightCheck]:
    checks: list[PreflightCheck] = []
    _check_ffmpeg(checks)
    _check_llm(checks)
    if include_asr:
        _check_asr(checks)
    if include_tts:
        _check_tts(checks)
    return checks
