import streamlit as st
import requests
from translations.translations import translate as t
from translations.translations import DISPLAY_LANGUAGES
from core.utils import *

LLM_PROVIDER_PRESETS = {
    "custom": {
        "label": "Custom / OpenAI-Compatible",
        "base_url": None,
        "suggested_models": [],
        "llm_support_json": None,
        "matchers": [],
    },
    "deepseek": {
        "label": "DeepSeek",
        "base_url": "https://api.deepseek.com/v1",
        "suggested_models": [
            "deepseek-v4-flash",
            "deepseek-v4-pro",
            "deepseek-chat",
            "deepseek-reasoner",
        ],
        "llm_support_json": True,
        "matchers": ["api.deepseek.com"],
    },
    "zhipu": {
        "label": "Zhipu AI",
        "base_url": "https://open.bigmodel.cn/api/paas/v4/",
        "suggested_models": [
            "glm-4.7",
            "glm-4.7-flash",
            "glm-4.7-flashx",
            "glm-4.6",
            "glm-4.5-air",
        ],
        "llm_support_json": True,
        "matchers": ["open.bigmodel.cn/api/paas/v4", "open.bigmodel.cn/api/coding/paas/v4"],
    },
    "siliconflow": {
        "label": "SiliconFlow",
        "base_url": "https://api.siliconflow.cn/v1",
        "suggested_models": [
            "Qwen/Qwen2.5-72B-Instruct",
            "deepseek-ai/DeepSeek-V3",
            "THUDM/glm-4-9b-chat",
        ],
        "llm_support_json": True,
        "matchers": ["api.siliconflow.cn"],
    },
    "openai": {
        "label": "OpenAI",
        "base_url": "https://api.openai.com/v1",
        "suggested_models": [
            "gpt-4.1",
            "gpt-4.1-mini",
            "gpt-4.1-nano",
        ],
        "llm_support_json": True,
        "matchers": ["api.openai.com"],
    },
    "xiaomi_mimo": {
        "label": "Xiaomi MiMo",
        "base_url": "https://api.xiaomimimo.com/v1",
        "suggested_models": [
            "xiaomi/mimo-v2-flash",
            "xiaomi/mimo-v2-pro",
            "xiaomi/mimo-v2-omni",
        ],
        "llm_support_json": True,
        "matchers": ["api.xiaomimimo.com"],
    },
}


def config_input(label, key, help=None, placeholder=None):
    """Generic config input handler"""
    val = st.text_input(label, value=load_key(key), help=help, placeholder=placeholder)
    if val != load_key(key):
        update_key(key, val)
    return val


def _normalize_base_url(base_url):
    """Normalize provider base_url for compatible SDK usage."""
    if not base_url:
        return ""
    url = base_url.strip().rstrip("/")
    lower_url = url.lower()
    if "ark" in lower_url:
        return "https://ark.cn-beijing.volces.com/api/v3"
    return url


def _guess_provider_preset(base_url):
    """Guess preset from current base_url so the selectbox reflects existing config."""
    normalized = _normalize_base_url(base_url).lower()
    for provider_key, provider in LLM_PROVIDER_PRESETS.items():
        if provider_key == "custom":
            continue
        if any(matcher in normalized for matcher in provider["matchers"]):
            return provider_key
    return "custom"


def _fetch_model_list(base_url, api_key):
    """Fetch available models from OpenAI-compatible /v1/models endpoint."""
    if not api_key or not base_url:
        return []
    normalized = _normalize_base_url(base_url)
    candidate_urls = []
    if normalized.endswith("/v1"):
        candidate_urls.append(normalized + "/models")
    else:
        candidate_urls.append(normalized + "/v1/models")
        candidate_urls.append(normalized + "/models")

    seen = set()
    for url in candidate_urls:
        if url in seen:
            continue
        seen.add(url)
        try:
            resp = requests.get(
                url, headers={"Authorization": f"Bearer {api_key}"}, timeout=10
            )
            resp.raise_for_status()
            data = resp.json().get("data", [])
            models = sorted([m["id"] for m in data if "id" in m])
            if models:
                return models
        except Exception:
            continue
    return []


def _search_models(search_term, **kwargs):
    """Search function for st_searchbox — returns models matching the search term."""
    models = st.session_state.get("_model_list", [])
    if not search_term:
        return models if models else []
    term = search_term.lower()
    matched = [m for m in models if term in m.lower()]
    # Always include the raw input as an option so users can type custom model names
    if search_term not in matched:
        matched.insert(0, search_term)
    return matched


def page_setting():
    # Widen the sidebar slightly to accommodate the model searchbox
    st.markdown(
        """<style>[data-testid="stSidebar"] {min-width: 420px; max-width: 420px;}</style>""",
        unsafe_allow_html=True,
    )

    display_language = st.selectbox(
        "Display Language 🌐",
        options=list(DISPLAY_LANGUAGES.keys()),
        index=list(DISPLAY_LANGUAGES.values()).index(load_key("display_language")),
    )
    if DISPLAY_LANGUAGES[display_language] != load_key("display_language"):
        update_key("display_language", DISPLAY_LANGUAGES[display_language])
        st.rerun()

    with st.expander(t("Youtube Settings"), expanded=False):
        st.caption(
            t("Use a cookies file or import cookies from a local browser when YouTube asks for sign-in.")
        )
        config_input(t("Cookies Path"), "youtube.cookies_path")
        config_input(
            t("Cookies Browser Profile"),
            "youtube.cookies_browser_profile",
            help=t("Optional: set this if your YouTube login is stored in a non-default browser profile, for example `Profile 1`."),
            placeholder="Default / Profile 1",
        )

        browser_options = [
            "auto",
            "none",
            "safari",
            "chrome",
            "edge",
            "brave",
            "firefox",
            "chromium",
        ]
        current_browser = load_key("youtube.cookies_from_browser")
        if current_browser not in browser_options:
            current_browser = "auto"
        selected_browser = st.selectbox(
            t("Cookies from browser"),
            options=browser_options,
            index=browser_options.index(current_browser),
            format_func=lambda value: {
                "auto": t("Auto"),
                "none": t("Disabled"),
            }.get(value, value.title()),
        )
        if selected_browser != load_key("youtube.cookies_from_browser"):
            update_key("youtube.cookies_from_browser", selected_browser)
            st.rerun()

    with st.expander(t("LLM Configuration"), expanded=True):
        current_provider = _guess_provider_preset(load_key("api.base_url"))
        provider_options = list(LLM_PROVIDER_PRESETS.keys())
        selected_provider = st.selectbox(
            t("LLM Provider"),
            options=provider_options,
            index=provider_options.index(current_provider),
            format_func=lambda key: LLM_PROVIDER_PRESETS[key]["label"],
            help=t("Choose a preset provider to auto-fill Base URL and suggested models"),
        )
        selected_provider_config = LLM_PROVIDER_PRESETS[selected_provider]

        if (
            selected_provider != "custom"
            and selected_provider != current_provider
        ):
            update_key("api.base_url", selected_provider_config["base_url"])
            if selected_provider_config["suggested_models"]:
                st.session_state["_model_list"] = selected_provider_config[
                    "suggested_models"
                ]
                update_key("api.model", selected_provider_config["suggested_models"][0])
            if (
                selected_provider_config["llm_support_json"] is not None
                and selected_provider_config["llm_support_json"]
                != load_key("api.llm_support_json")
            ):
                update_key(
                    "api.llm_support_json",
                    selected_provider_config["llm_support_json"],
                )
            st.rerun()

        config_input(t("API_KEY"), "api.key", placeholder=t("Enter your API key"))
        config_input(
            t("BASE_URL"),
            "api.base_url",
            help=t("Openai format, will add /v1/chat/completions automatically"),
        )
        if selected_provider_config["suggested_models"]:
            st.caption(
                t("Suggested models: {models}").replace(
                    "{models}", ", ".join(selected_provider_config["suggested_models"])
                )
            )
            preset_state_key = "_model_list_provider"
            if st.session_state.get(preset_state_key) != selected_provider:
                st.session_state["_model_list"] = selected_provider_config[
                    "suggested_models"
                ]
                st.session_state[preset_state_key] = selected_provider

        # Try to use searchbox for model selection, fall back to text_input
        try:
            from streamlit_searchbox import st_searchbox
            from streamlit_searchbox import _list_to_options_js, _list_to_options_py

            if st.button(
                t("Fetch Model List"), key="fetch_models", use_container_width=True
            ):
                with st.spinner(t("Fetching models...")):
                    models = _fetch_model_list(
                        load_key("api.base_url"), load_key("api.key")
                    )
                    st.session_state["_model_list"] = models
                    st.session_state["_model_list_provider"] = selected_provider
                    if models:
                        # Update searchbox internal state directly so dropdown shows options
                        sb_key = "model_searchbox"
                        if sb_key in st.session_state:
                            st.session_state[sb_key]["options_js"] = (
                                _list_to_options_js(models)
                            )
                            st.session_state[sb_key]["options_py"] = (
                                _list_to_options_py(models)
                            )
                        st.toast(
                            t("Fetched {n} models").replace("{n}", str(len(models))),
                            icon="✅",
                        )
                    else:
                        st.toast(
                            t(
                                "Failed to fetch models, please check API Key and Base URL"
                            ),
                            icon="❌",
                        )

            current_model = load_key("api.model")
            model_list = st.session_state.get("_model_list", None)

            sb_key = "model_searchbox"
            selected = st_searchbox(
                _search_models,
                placeholder=t("Search or enter model name"),
                default=current_model if current_model else None,
                default_searchterm=current_model if current_model else "",
                default_use_searchterm=True,
                default_options=model_list if model_list else None,
                key=sb_key,
                clear_on_submit=False,
            )
            if selected and selected != load_key("api.model"):
                update_key("api.model", selected)

            if st.button("📡 " + t("Check API"), key="api", use_container_width=True):
                with st.spinner(t("Check API") + "..."):
                    is_valid = check_api()
                st.toast(
                    t("API Key is valid") if is_valid else t("API Key is invalid"),
                    icon="✅" if is_valid else "❌",
                )
        except ImportError:
            c1, c2 = st.columns([4, 1])
            with c1:
                config_input(
                    t("MODEL"),
                    "api.model",
                    help=t("click to check API validity") + " 👉",
                    placeholder=t("Search or enter model name"),
                )
            with c2:
                if st.button("📡", key="api"):
                    is_valid = check_api()
                    st.toast(
                        t("API Key is valid") if is_valid else t("API Key is invalid"),
                        icon="✅" if is_valid else "❌",
                    )
        llm_support_json = st.toggle(
            t("LLM JSON Format Support"),
            value=load_key("api.llm_support_json"),
            help=t("Enable if your LLM supports JSON mode output"),
        )
        if llm_support_json != load_key("api.llm_support_json"):
            update_key("api.llm_support_json", llm_support_json)
            st.rerun()
    with st.expander(t("Subtitles Settings"), expanded=True):
        c1, c2 = st.columns(2)
        with c1:
            langs = {
                "🇺🇸 English": "en",
                "🇨🇳 简体中文": "zh",
                "🇪🇸 Español": "es",
                "🇷🇺 Русский": "ru",
                "🇫🇷 Français": "fr",
                "🇩🇪 Deutsch": "de",
                "🇮🇹 Italiano": "it",
                "🇯🇵 日本語": "ja",
            }
            lang = st.selectbox(
                t("Recog Lang"),
                options=list(langs.keys()),
                index=list(langs.values()).index(load_key("whisper.language")),
            )
            if langs[lang] != load_key("whisper.language"):
                update_key("whisper.language", langs[lang])
                st.rerun()

        runtime = st.selectbox(
            t("WhisperX Runtime"),
            options=["local", "cloud", "elevenlabs"],
            index=["local", "cloud", "elevenlabs"].index(load_key("whisper.runtime")),
            help=t(
                "Local runtime requires >8GB GPU, cloud runtime requires 302ai API key, elevenlabs runtime requires ElevenLabs API key"
            ),
        )
        if runtime != load_key("whisper.runtime"):
            update_key("whisper.runtime", runtime)
            st.rerun()
        if runtime == "cloud":
            config_input(t("WhisperX 302ai API"), "whisper.whisperX_302_api_key")
        if runtime == "elevenlabs":
            config_input(("ElevenLabs API"), "whisper.elevenlabs_api_key")

        with c2:
            target_language = st.text_input(
                t("Target Lang"),
                value=load_key("target_language"),
                help=t(
                    "Input any language in natural language, as long as llm can understand"
                ),
            )
            if target_language != load_key("target_language"):
                update_key("target_language", target_language)
                st.rerun()

        demucs = st.toggle(
            t("Vocal separation enhance"),
            value=load_key("demucs"),
            help=t(
                "Recommended for videos with loud background noise, but will increase processing time"
            ),
        )
        if demucs != load_key("demucs"):
            update_key("demucs", demucs)
            st.rerun()

        burn_subtitles = st.toggle(
            t("Burn-in Subtitles"),
            value=load_key("burn_subtitles"),
            help=t(
                "Whether to burn subtitles into the video, will increase processing time"
            ),
        )
        if burn_subtitles != load_key("burn_subtitles"):
            update_key("burn_subtitles", burn_subtitles)
            st.rerun()
    with st.expander(t("Dubbing Settings"), expanded=True):
        tts_methods = [
            "azure_tts",
            "openai_tts",
            "doubao_tts",
            "fish_tts",
            "sf_fish_tts",
            "edge_tts",
            "gpt_sovits",
            "custom_tts",
            "sf_cosyvoice2",
            "f5tts",
        ]
        select_tts = st.selectbox(
            t("TTS Method"),
            options=tts_methods,
            index=tts_methods.index(load_key("tts_method")),
        )
        if select_tts != load_key("tts_method"):
            update_key("tts_method", select_tts)
            st.rerun()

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

        elif select_tts == "doubao_tts":
            config_input(t("Doubao API Key"), "doubao_tts.api_key")
            config_input(
                t("Doubao Resource ID"),
                "doubao_tts.resource_id",
                help=t("Usually use seed-tts-2.0 or volc.service_type.10029 from Doubao Speech console"),
            )
            config_input(
                t("Doubao Voice"),
                "doubao_tts.voice",
                help=t("Enter the Doubao voice_type, for example zh_female_kailangjiejie_moon_bigtts"),
            )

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
