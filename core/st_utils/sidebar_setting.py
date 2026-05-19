import streamlit as st
import requests
from translations.translations import translate as t
from translations.translations import DISPLAY_LANGUAGES
from core.utils import *
from core.utils.preflight import run_preflight_checks

MANUAL_MODEL_OPTION = "__manual_model__"
LLM_PROFILE_LABELS = {
    "xiaomi_mimo": "Xiaomi MiMo",
    "deepseek": "DeepSeek",
    "openai": "OpenAI",
    "openrouter": "OpenRouter",
    "siliconflow": "SiliconFlow",
    "ollama": "Ollama",
    "custom": "Custom Provider",
}
LLM_PROFILE_PRESETS = {
    "xiaomi_mimo": {
        "base_url": "https://token-plan-sgp.xiaomimimo.com/v1",
        "models": ["mimo-v2.5"],
    },
    "deepseek": {
        "base_url": "https://api.deepseek.com",
        "models": ["deepseek-chat", "deepseek-reasoner"],
    },
    "openai": {
        "base_url": "https://api.openai.com/v1",
        "models": ["gpt-5.2", "gpt-5.4-mini", "gpt-5.4"],
        "llm_support_json": True,
    },
    "openrouter": {
        "base_url": "https://openrouter.ai/api/v1",
        "models": [
            "openai/gpt-5.2",
            "anthropic/claude-sonnet-4.6",
            "google/gemini-3-flash",
            "deepseek/deepseek-v3",
        ],
        "llm_support_json": True,
    },
    "siliconflow": {
        "base_url": "https://api.siliconflow.cn/v1",
        "models": [
            "deepseek-ai/DeepSeek-V3",
            "deepseek-ai/DeepSeek-R1",
            "Qwen/Qwen3-235B-A22B-Instruct-2507",
        ],
        "llm_support_json": True,
    },
    "ollama": {
        "base_url": "http://localhost:11434/v1",
        "models": ["qwen3", "llama3.1", "gemma3"],
    },
    "custom": {
        "base_url": "",
        "models": [],
    },
}
DEEPSEEK_MODEL_PRESETS = [
    "deepseek-v4-flash",
    "deepseek-v4-pro",
    "deepseek-chat",
    "deepseek-reasoner",
]
LANGS = {
    "🇺🇸 English": "en",
    "🇨🇳 简体中文": "zh",
    "🇪🇸 Español": "es",
    "🇷🇺 Русский": "ru",
    "🇫🇷 Français": "fr",
    "🇩🇪 Deutsch": "de",
    "🇮🇹 Italiano": "it",
    "🇯🇵 日本語": "ja",
}
WHISPER_RUNTIMES = ["local", "cloud", "elevenlabs"]
TTS_METHODS = [
    "azure_tts",
    "openai_tts",
    "fish_tts",
    "sf_fish_tts",
    "edge_tts",
    "gpt_sovits",
    "doubao_tts",
    "custom_tts",
    "sf_cosyvoice2",
    "f5tts",
]


def config_input(label, key, help=None, placeholder=None):
    """Generic config input handler"""
    val = st.text_input(label, value=load_key(key), help=help, placeholder=placeholder)
    if val != load_key(key):
        update_key(key, val)
    return val


def _load_optional_key(key, default=None):
    try:
        return load_key(key)
    except Exception:
        return default


def _normalize_base_url(base_url):
    return str(base_url or "").strip().rstrip("/")


def _fetch_model_list(base_url, api_key):
    """Fetch available models from OpenAI-compatible /v1/models endpoint."""
    if not api_key or not base_url:
        return []
    url = _normalize_base_url(base_url)
    if not url.endswith("/v1"):
        url += "/v1"
    url += "/models"
    try:
        resp = requests.get(
            url, headers={"Authorization": f"Bearer {api_key}"}, timeout=10
        )
        resp.raise_for_status()
        data = resp.json().get("data", [])
        return sorted([m["id"] for m in data if "id" in m])
    except Exception:
        return []


def _provider_model_presets(base_url):
    base_url = _normalize_base_url(base_url).lower()
    if "deepseek.com" in base_url:
        return DEEPSEEK_MODEL_PRESETS
    return []


def _profile_model_presets(profile_id):
    return LLM_PROFILE_PRESETS.get(profile_id, {}).get("models", [])


def _unique_non_empty(values):
    unique = []
    seen = set()
    for value in values:
        value = str(value or "").strip()
        if not value or value in seen:
            continue
        seen.add(value)
        unique.append(value)
    return unique


def _get_cached_model_list(base_url):
    if st.session_state.get("_model_list_base_url") != _normalize_base_url(base_url):
        return []
    return st.session_state.get("_model_list", [])


def _set_cached_model_list(base_url, models):
    st.session_state["_model_list_base_url"] = _normalize_base_url(base_url)
    st.session_state["_model_list"] = models


def _build_model_options(profile_id, base_url, current_model, fetched_models):
    return _unique_non_empty(
        _profile_model_presets(profile_id)
        + _provider_model_presets(base_url)
        + list(fetched_models or [])
        + [current_model]
    )


def _infer_llm_profile():
    active_profile = str(_load_optional_key("api.active_profile", "") or "").strip()
    if active_profile in LLM_PROFILE_LABELS:
        return active_profile

    base_url = _normalize_base_url(_load_optional_key("api.base_url", "")).lower()
    if "xiaomimimo.com" in base_url:
        return "xiaomi_mimo"
    if "deepseek.com" in base_url:
        return "deepseek"
    if "openrouter.ai" in base_url:
        return "openrouter"
    if "siliconflow.cn" in base_url:
        return "siliconflow"
    if "api.openai.com" in base_url:
        return "openai"
    if "localhost:11434" in base_url or "127.0.0.1:11434" in base_url:
        return "ollama"
    return "custom"


def _load_llm_profile(profile_id):
    profile = _load_optional_key(f"api.profiles.{profile_id}", {}) or {}
    if not isinstance(profile, dict):
        profile = {}
    preset = LLM_PROFILE_PRESETS.get(profile_id, {})
    return {
        "api_key": str(profile.get("api_key", "")),
        "base_url": str(profile.get("base_url") or preset.get("base_url", "")),
        "model": str(profile.get("model") or next(iter(preset.get("models", [])), "")),
        "llm_support_json": bool(
            profile.get(
                "llm_support_json",
                preset.get("llm_support_json", False),
            )
        ),
    }


def _safe_update_key(key, value):
    try:
        update_key(key, value)
        return True
    except Exception:
        return False


def _sync_active_llm_profile(profile_id):
    profile = _load_llm_profile(profile_id)
    _safe_update_key("api.active_profile", profile_id)
    _safe_update_key("api.key", profile["api_key"])
    _safe_update_key("api.base_url", profile["base_url"])
    _safe_update_key("api.model", profile["model"])
    _safe_update_key("api.llm_support_json", profile["llm_support_json"])
    _set_cached_model_list(profile["base_url"], [])


def _save_llm_profile_value(profile_id, field, value):
    profile_key = f"api.profiles.{profile_id}.{field}"
    _safe_update_key(profile_key, value)
    if profile_id == _infer_llm_profile():
        global_key_by_field = {
            "api_key": "api.key",
            "base_url": "api.base_url",
            "model": "api.model",
            "llm_support_json": "api.llm_support_json",
        }
        global_key = global_key_by_field.get(field)
        if global_key:
            _safe_update_key(global_key, value)


def _render_preflight_checks():
    with st.expander(t("Health Check"), expanded=False):
        if st.button(t("Run Health Check"), key="run_preflight", use_container_width=True):
            st.session_state["_preflight_checks"] = run_preflight_checks()

        checks = st.session_state.get("_preflight_checks", [])
        if not checks:
            st.caption(t("Run Health Check before long tasks to catch config issues early."))
            return

        icon_by_status = {"ok": "✅", "warning": "⚠️", "error": "❌"}
        for check in checks:
            st.markdown(
                f"{icon_by_status.get(check.status, '•')} "
                f"**{check.name}**: {check.message}"
            )


def page_setting():
    # Keep the sidebar focused; common workflow settings now live on the main page.
    st.markdown(
        """
        <style>
        [data-testid="stSidebar"] {
            width: min(350px, 86vw) !important;
            min-width: min(350px, 86vw) !important;
            max-width: min(350px, 86vw) !important;
        }
        [data-testid="stSidebar"] img {
            max-width: 250px !important;
            height: auto !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    display_language = st.selectbox(
        t("Display Language 🌐"),
        options=list(DISPLAY_LANGUAGES.keys()),
        index=list(DISPLAY_LANGUAGES.values()).index(load_key("display_language")),
    )
    if DISPLAY_LANGUAGES[display_language] != load_key("display_language"):
        update_key("display_language", DISPLAY_LANGUAGES[display_language])
        st.rerun()

    _render_preflight_checks()

    # with st.expander(t("Youtube Settings"), expanded=True):
    #     config_input(t("Cookies Path"), "youtube.cookies_path")

    with st.expander(t("LLM Configuration"), expanded=False):
        profile_ids = list(LLM_PROFILE_LABELS.keys())
        active_profile = _infer_llm_profile()
        selected_profile = st.selectbox(
            t("LLM Provider"),
            options=profile_ids,
            index=profile_ids.index(active_profile),
            format_func=lambda profile_id: t(LLM_PROFILE_LABELS[profile_id]),
        )
        if selected_profile != active_profile:
            _sync_active_llm_profile(selected_profile)
            st.rerun()

        profile = _load_llm_profile(selected_profile)
        api_key = st.text_input(
            t("API_KEY"),
            value=profile["api_key"],
            placeholder=t("Enter your API key"),
            key=f"llm_api_key_{selected_profile}",
        )
        if api_key != profile["api_key"]:
            _save_llm_profile_value(selected_profile, "api_key", api_key)
            profile["api_key"] = api_key

        base_url = st.text_input(
            t("BASE_URL"),
            value=profile["base_url"],
            help=t("Openai format, will add /v1/chat/completions automatically"),
            key=f"llm_base_url_{selected_profile}",
        )
        if base_url != profile["base_url"]:
            _save_llm_profile_value(selected_profile, "base_url", base_url)
            _set_cached_model_list(base_url, [])
            profile["base_url"] = base_url

        if st.button(t("Fetch Model List"), key="fetch_models", use_container_width=True):
            with st.spinner(t("Fetching models...")):
                models = _fetch_model_list(base_url, api_key)
                _set_cached_model_list(base_url, models)
                if models:
                    st.toast(
                        t("Fetched {n} models").replace("{n}", str(len(models))),
                        icon="✅",
                    )
                else:
                    st.toast(
                        t("Failed to fetch models, please check API Key and Base URL"),
                        icon="❌",
                    )

        current_model = str(profile["model"] or "").strip()
        model_options = _build_model_options(
            selected_profile,
            base_url,
            current_model,
            _get_cached_model_list(base_url),
        )
        select_options = model_options + [MANUAL_MODEL_OPTION]
        selected_option = (
            current_model if current_model in model_options else MANUAL_MODEL_OPTION
        )

        chosen_model = st.selectbox(
            t("MODEL"),
            options=select_options,
            index=select_options.index(selected_option),
            format_func=lambda option: (
                t("Custom Model") if option == MANUAL_MODEL_OPTION else option
            ),
            key=f"llm_model_{selected_profile}",
        )
        if chosen_model != MANUAL_MODEL_OPTION and chosen_model != current_model:
            _save_llm_profile_value(selected_profile, "model", chosen_model)
            st.rerun()

        if chosen_model == MANUAL_MODEL_OPTION:
            custom_model = st.text_input(
                t("Custom Model"),
                value=current_model if current_model not in model_options else "",
                placeholder=t("Search or enter model name"),
                key=f"llm_custom_model_{selected_profile}",
            ).strip()
            if custom_model and custom_model != current_model:
                _save_llm_profile_value(selected_profile, "model", custom_model)

        if st.button("📡 " + t("Check API"), key="api", use_container_width=True):
            with st.spinner(t("Check API") + "..."):
                is_valid = check_api()
            st.toast(
                t("API Key is valid") if is_valid else t("API Key is invalid"),
                icon="✅" if is_valid else "❌",
            )
        llm_support_json = st.toggle(
            t("LLM JSON Format Support"),
            value=profile["llm_support_json"],
            help=t("Enable if your LLM supports JSON mode output"),
            key=f"llm_support_json_{selected_profile}",
        )
        if llm_support_json != profile["llm_support_json"]:
            _save_llm_profile_value(
                selected_profile,
                "llm_support_json",
                llm_support_json,
            )
            st.rerun()
    with st.expander(t("Subtitles Settings"), expanded=False):
        st.caption(t("Change common subtitle settings in Production Setup."))
        runtime = load_key("whisper.runtime")
        if runtime == "cloud":
            config_input(t("WhisperX 302ai API"), "whisper.whisperX_302_api_key")
        elif runtime == "elevenlabs":
            config_input(t("ElevenLabs API"), "whisper.elevenlabs_api_key")
        else:
            st.caption(t("No extra subtitle provider keys are needed for local runtime."))
    with st.expander(t("Dubbing Settings"), expanded=False):
        subtitle_mode_options = {
            "zh_only": t("Chinese only"),
            "bilingual": t("Bilingual (Chinese + Source)"),
        }
        try:
            current_subtitle_mode = str(load_key("dub.subtitle_mode"))
        except Exception:
            current_subtitle_mode = "zh_only"
        if current_subtitle_mode not in subtitle_mode_options:
            current_subtitle_mode = "zh_only"

        dub_subtitle_mode = st.selectbox(
            t("Dub subtitle mode"),
            options=list(subtitle_mode_options.keys()),
            format_func=lambda x: subtitle_mode_options[x],
            index=list(subtitle_mode_options.keys()).index(current_subtitle_mode),
            help=t("Choose subtitle style for the final dubbed video burn-in."),
        )
        if dub_subtitle_mode != current_subtitle_mode:
            try:
                update_key("dub.subtitle_mode", dub_subtitle_mode)
            except Exception:
                pass
            st.rerun()

        current_tts_method = load_key("tts_method")
        if current_tts_method not in TTS_METHODS:
            current_tts_method = "doubao_tts"
        select_tts = current_tts_method
        st.caption(
            t("Current TTS method: {method}").replace("{method}", select_tts)
        )

        # sub settings for each tts method
        if select_tts == "sf_fish_tts":
            config_input(t("SiliconFlow API Key"), "sf_fish_tts.api_key")

            # Add mode selection dropdown
            mode_options = {
                "preset": t("Preset"),
                "custom": t("Refer_stable"),
                "dynamic": t("Refer_dynamic"),
            }
            selected_mode = st.selectbox(
                t("Mode Selection"),
                options=list(mode_options.keys()),
                format_func=lambda x: mode_options[x],
                index=list(mode_options.keys()).index(load_key("sf_fish_tts.mode"))
                if load_key("sf_fish_tts.mode") in mode_options.keys()
                else 0,
            )
            if selected_mode != load_key("sf_fish_tts.mode"):
                update_key("sf_fish_tts.mode", selected_mode)
                st.rerun()
            if selected_mode == "preset":
                config_input("Voice", "sf_fish_tts.voice")

        elif select_tts == "openai_tts":
            config_input("302ai API", "openai_tts.api_key")
            config_input(t("OpenAI Voice"), "openai_tts.voice")

        elif select_tts == "fish_tts":
            config_input("302ai API", "fish_tts.api_key")
            fish_tts_character = st.selectbox(
                t("Fish TTS Character"),
                options=list(load_key("fish_tts.character_id_dict").keys()),
                index=list(load_key("fish_tts.character_id_dict").keys()).index(
                    load_key("fish_tts.character")
                ),
            )
            if fish_tts_character != load_key("fish_tts.character"):
                update_key("fish_tts.character", fish_tts_character)
                st.rerun()

        elif select_tts == "azure_tts":
            config_input("302ai API", "azure_tts.api_key")
            config_input(t("Azure Voice"), "azure_tts.voice")

        elif select_tts == "gpt_sovits":
            st.info(t("Please refer to Github homepage for GPT_SoVITS configuration"))
            config_input(t("SoVITS Character"), "gpt_sovits.character")

            refer_mode_options = {
                1: t("Mode 1: Use provided reference audio only"),
                2: t("Mode 2: Use first audio from video as reference"),
                3: t("Mode 3: Use each audio from video as reference"),
            }
            selected_refer_mode = st.selectbox(
                t("Refer Mode"),
                options=list(refer_mode_options.keys()),
                format_func=lambda x: refer_mode_options[x],
                index=list(refer_mode_options.keys()).index(
                    load_key("gpt_sovits.refer_mode")
                ),
                help=t("Configure reference audio mode for GPT-SoVITS"),
            )
            if selected_refer_mode != load_key("gpt_sovits.refer_mode"):
                update_key("gpt_sovits.refer_mode", selected_refer_mode)
                st.rerun()

        elif select_tts == "edge_tts":
            config_input(t("Edge TTS Voice"), "edge_tts.voice")

        elif select_tts in ("doubao_tts", "custom_tts"):
            key_prefix = "doubao_tts" if select_tts == "doubao_tts" else "custom_tts"
            fallback_prefix = "custom_tts" if key_prefix == "doubao_tts" else None

            def _read_tts_setting(field, default):
                primary_key = f"{key_prefix}.{field}"
                try:
                    return load_key(primary_key)
                except Exception:
                    if fallback_prefix:
                        try:
                            return load_key(f"{fallback_prefix}.{field}")
                        except Exception:
                            return default
                    return default

            if select_tts == "doubao_tts":
                st.info(t("Doubao TTS uses Volcengine OpenSpeech API (x-api-key)."))
            else:
                st.info(
                    t("Custom TTS uses Volcengine OpenSpeech API by default (supports x-api-key).")
                )

            config_input(t("API Key"), f"{key_prefix}.api_key")
            config_input(t("Endpoint"), f"{key_prefix}.endpoint")
            auth_mode_options = ["x-api-key", "bearer"]
            try:
                current_auth_mode = str(_read_tts_setting("auth_mode", "x-api-key")).strip().lower()
            except Exception:
                current_auth_mode = "x-api-key"
            if current_auth_mode not in auth_mode_options:
                current_auth_mode = "x-api-key"
            auth_mode = st.selectbox(
                t("Auth Mode"),
                options=auth_mode_options,
                index=auth_mode_options.index(current_auth_mode),
                help=t("Doubao new method uses x-api-key"),
            )
            if auth_mode != current_auth_mode:
                update_key(f"{key_prefix}.auth_mode", auth_mode)
                st.rerun()

            config_input("Cluster", f"{key_prefix}.cluster")
            config_input("UID", f"{key_prefix}.uid")
            try:
                voice_candidates = _read_tts_setting("voice_type_candidates", [])
            except Exception:
                voice_candidates = []
            if not isinstance(voice_candidates, list):
                voice_candidates = []

            current_voice_type = str(_read_tts_setting("voice_type", "")).strip()
            if current_voice_type and current_voice_type not in voice_candidates:
                voice_candidates = [current_voice_type] + voice_candidates
            if not voice_candidates:
                voice_candidates = [
                    "zh_male_liufei_uranus_bigtts",
                    "zh_female_meilinvyou_uranus_bigtts",
                ]

            voice_type = st.selectbox(
                t("Voice Type"),
                options=voice_candidates,
                index=voice_candidates.index(current_voice_type)
                if current_voice_type in voice_candidates
                else 0,
                help=t("Select a preset voice type. You can still edit config.yaml for custom IDs."),
            )
            if voice_type != current_voice_type:
                update_key(f"{key_prefix}.voice_type", voice_type)
                st.rerun()

            encoding_options = ["wav", "mp3", "pcm"]
            try:
                current_encoding = str(_read_tts_setting("encoding", "wav")).strip().lower()
            except Exception:
                current_encoding = "wav"
            if current_encoding not in encoding_options:
                current_encoding = "wav"
            encoding = st.selectbox(
                t("Encoding"),
                options=encoding_options,
                index=encoding_options.index(current_encoding),
            )
            if encoding != current_encoding:
                update_key(f"{key_prefix}.encoding", encoding)
                st.rerun()

            try:
                current_speed_ratio = float(_read_tts_setting("speed_ratio", 1.0))
            except Exception:
                current_speed_ratio = 1.0
            try:
                current_volume_ratio = float(_read_tts_setting("volume_ratio", 1.0))
            except Exception:
                current_volume_ratio = 1.0
            try:
                current_pitch_ratio = float(_read_tts_setting("pitch_ratio", 1.0))
            except Exception:
                current_pitch_ratio = 1.0

            speed_ratio = st.number_input(
                t("Speed Ratio"),
                min_value=0.5,
                max_value=2.0,
                value=current_speed_ratio,
                step=0.05,
            )
            if speed_ratio != current_speed_ratio:
                update_key(f"{key_prefix}.speed_ratio", float(speed_ratio))
                st.rerun()

            volume_ratio = st.number_input(
                t("Volume Ratio"),
                min_value=0.1,
                max_value=3.0,
                value=current_volume_ratio,
                step=0.05,
            )
            if volume_ratio != current_volume_ratio:
                update_key(f"{key_prefix}.volume_ratio", float(volume_ratio))
                st.rerun()

            pitch_ratio = st.number_input(
                t("Pitch Ratio"),
                min_value=0.5,
                max_value=2.0,
                value=current_pitch_ratio,
                step=0.05,
            )
            if pitch_ratio != current_pitch_ratio:
                update_key(f"{key_prefix}.pitch_ratio", float(pitch_ratio))
                st.rerun()

        elif select_tts == "sf_cosyvoice2":
            config_input(t("SiliconFlow API Key"), "sf_cosyvoice2.api_key")

        elif select_tts == "f5tts":
            config_input("302ai API", "f5tts.302_api")


def check_api():
    try:
        resp = ask_gpt(
            "This is a test, response 'message':'success' in json format.",
            resp_type="json",
            log_title="None",
        )
        return resp.get("message") == "success"
    except Exception:
        return False


if __name__ == "__main__":
    check_api()
