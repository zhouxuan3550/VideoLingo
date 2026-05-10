import os
import re
import subprocess
from time import sleep

import streamlit as st
from core._1_ytdlp import download_video_ytdlp, find_video_files
from core.utils import *
from core.utils.safe_file_ops import safe_remove_file, safe_rmtree
from translations.translations import translate as t

OUTPUT_DIR = "output"
COOKIE_BROWSER_OPTIONS = ["none", "chrome", "safari", "firefox", "edge", "brave", "chromium"]
COOKIES_UPLOAD_PATH = ".streamlit/youtube_cookies.txt"


def _load_optional_key(key, default):
    try:
        return load_key(key)
    except Exception:
        return default


def _update_optional_key(key, value):
    try:
        update_key(key, value)
    except Exception:
        pass


def _is_netscape_cookies_file(path):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as file:
            lines = [line.strip("\n") for line in file.readlines()[:30]]
    except Exception:
        return False
    if any("Netscape HTTP Cookie File" in line for line in lines[:5]):
        return True
    for line in lines:
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) >= 7 and parts[1].upper() in {"TRUE", "FALSE"}:
            return True
    return False


def _is_netscape_cookies_bytes(data):
    text = data[:8192].decode("utf-8", errors="replace")
    lines = text.splitlines()[:30]
    if any("Netscape HTTP Cookie File" in line for line in lines[:5]):
        return True
    for line in lines:
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) >= 7 and parts[1].upper() in {"TRUE", "FALSE"}:
            return True
    return False


def _detect_browser_profiles(browser):
    if browser != "chrome":
        return [""]
    chrome_root = os.path.expanduser("~/Library/Application Support/Google/Chrome")
    candidates = [""]
    for profile in ("Default", "Profile 1", "Profile 2", "Profile 3", "Profile 4"):
        cookies_db = os.path.join(chrome_root, profile, "Cookies")
        network_cookies_db = os.path.join(chrome_root, profile, "Network", "Cookies")
        if os.path.exists(cookies_db) or os.path.exists(network_cookies_db):
            candidates.append(profile)
    return candidates


def download_video_section():
    with st.container(border=True):
        try:
            video_file = find_video_files()
        except Exception:
            video_file = None
        status_label = t("Ready") if video_file else t("Pending")
        status_state = "ready" if video_file else "pending"
        st.markdown(
            f"""
            <div class="vl-step-head">
                <div>
                    <div class="vl-section-kicker">{t("Step 1")}</div>
                    <h2>{t("Download or Upload Video")}</h2>
                </div>
                <div class="vl-step-badge {status_state}">{status_label}</div>
            </div>
            <div class="vl-step-list">
                <div><strong>1.</strong> {t("Paste a YouTube link or upload a local file.")}</div>
                <div><strong>2.</strong> {t("VideoLingo will prepare it for transcription and dubbing.")}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if video_file:
            st.video(video_file)
            can_delete_video = st.checkbox(
                t("Confirm: {action}").replace("{action}", t("Delete and Reselect")),
                key="delete_video_button_confirm",
            )
            if st.button(
                t("Delete and Reselect"),
                key="delete_video_button",
                use_container_width=True,
                disabled=not can_delete_video,
            ):
                safe_remove_file(video_file)
                safe_rmtree(OUTPUT_DIR)
                sleep(1)
                st.rerun()
            return True
        else:
            col1, col2 = st.columns([3, 1])
            with col1:
                url = st.text_input(t("Enter YouTube link:"))
            with col2:
                res_dict = {
                    "360p": "360",
                    "1080p": "1080",
                    t("Best"): "best"
                }
                target_res = load_key("ytb_resolution")
                res_options = list(res_dict.keys())
                default_idx = list(res_dict.values()).index(target_res) if target_res in res_dict.values() else 0
                res_display = st.selectbox(t("Resolution"), options=res_options, index=default_idx)
                res = res_dict[res_display]
            with st.expander(t("YouTube authentication (optional)"), expanded=False):
                st.caption(t("Use one authentication method: cookies.txt is most reliable; browser cookies are convenient if your browser is logged in."))
                current_cookies = _load_optional_key("youtube.cookies_path", "")
                cookies_path = st.text_input(
                    t("cookies.txt path"),
                    value=current_cookies,
                    help=t("If YouTube asks for bot verification, provide exported cookies.txt from a logged-in browser."),
                )
                if cookies_path != current_cookies:
                    _update_optional_key("youtube.cookies_path", cookies_path)
                cookies_path_valid = False
                if cookies_path and os.path.exists(cookies_path):
                    cookies_path_valid = _is_netscape_cookies_file(cookies_path)
                    if cookies_path_valid:
                        st.success(t("cookies.txt found."))
                    else:
                        st.error(t("cookies.txt exists but is not Netscape format. Please export cookies, not save the robots.txt page."))
                elif cookies_path:
                    st.warning(t("cookies.txt path does not exist."))

                uploaded_cookies = st.file_uploader(
                    t("Upload cookies.txt"),
                    type=["txt"],
                    key="youtube_cookies_upload",
                    help=t("Upload a Netscape-format cookies.txt exported from a logged-in YouTube browser session."),
                )
                if uploaded_cookies is not None:
                    cookie_bytes = uploaded_cookies.getvalue()
                    if not _is_netscape_cookies_bytes(cookie_bytes):
                        st.error(t("Uploaded cookies.txt is not Netscape format. Please export cookies, not save the robots.txt page."))
                        return False
                    os.makedirs(os.path.dirname(COOKIES_UPLOAD_PATH), exist_ok=True)
                    with open(COOKIES_UPLOAD_PATH, "wb") as file:
                        file.write(cookie_bytes)
                    _update_optional_key("youtube.cookies_path", COOKIES_UPLOAD_PATH)
                    st.success(
                        t("cookies.txt saved to {path}").replace(
                            "{path}", COOKIES_UPLOAD_PATH
                        )
                    )
                    st.rerun()

                current_browser = str(
                    _load_optional_key("youtube.cookies_from_browser", "none") or "none"
                ).strip().lower()
                if current_browser not in COOKIE_BROWSER_OPTIONS:
                    current_browser = "none"
                browser = st.selectbox(
                    t("Read cookies from browser"),
                    options=COOKIE_BROWSER_OPTIONS,
                    index=COOKIE_BROWSER_OPTIONS.index(current_browser),
                    format_func=lambda value: t("None") if value == "none" else value,
                    help=t("Use this only if the selected browser is logged into YouTube."),
                )
                if browser != current_browser:
                    _update_optional_key("youtube.cookies_from_browser", browser)
                if browser != "none":
                    profile_options = _detect_browser_profiles(browser)
                    current_profile = str(
                        _load_optional_key("youtube.cookies_browser_profile", "") or ""
                    ).strip()
                    if current_profile not in profile_options:
                        current_profile = ""
                    selected_profile = st.selectbox(
                        t("Browser profile"),
                        options=profile_options,
                        index=profile_options.index(current_profile),
                        format_func=lambda value: t("Auto") if value == "" else value,
                        help=t("Choose the browser profile that is logged into YouTube."),
                    )
                    if selected_profile != current_profile:
                        _update_optional_key("youtube.cookies_browser_profile", selected_profile)
                    st.info(t("If browser cookies still fail, use a freshly exported cookies.txt instead."))
                st.caption(t("If bot verification continues, export a fresh cookies.txt after opening youtube.com/robots.txt in the same logged-in browser tab."))

            if st.button(
                t("Download Video"),
                key="download_button",
                type="primary",
                use_container_width=True,
            ):
                if not url:
                    st.warning(t("Paste a YouTube link before downloading."))
                    return False
                with st.spinner(t("Downloading video...")):
                    try:
                        download_video_ytdlp(url, resolution=res)
                    except Exception as e:
                        st.error(
                            t("Download failed. If this is YouTube bot verification, set cookies.txt above or log into YouTube in a local browser and retry.")
                        )
                        if "Sign in to confirm" in str(e) or "YouTube authentication still failed" in str(e):
                            st.info(t("For this video, upload a fresh cookies.txt in the YouTube authentication panel, then retry."))
                        st.code(str(e))
                    else:
                        st.rerun()

            uploaded_file = st.file_uploader(t("Or upload video"), type=load_key("allowed_video_formats") + load_key("allowed_audio_formats"))
            if uploaded_file:
                safe_rmtree(OUTPUT_DIR)
                os.makedirs(OUTPUT_DIR, exist_ok=True)
                
                raw_name = uploaded_file.name.replace(' ', '_')
                name, ext = os.path.splitext(raw_name)
                clean_name = re.sub(r'[^\w\-_\.]', '', name) + ext.lower()
                    
                with open(os.path.join(OUTPUT_DIR, clean_name), "wb") as f:
                    f.write(uploaded_file.getbuffer())

                if ext.lower() in load_key("allowed_audio_formats"):
                    convert_audio_to_video(os.path.join(OUTPUT_DIR, clean_name))
                st.rerun()
            else:
                return False

def convert_audio_to_video(audio_file: str) -> str:
    output_video = os.path.join(OUTPUT_DIR, 'black_screen.mp4')
    if not os.path.exists(output_video):
        print(f"🎵➡️🎬 Converting audio to video with FFmpeg ......")
        ffmpeg_cmd = [get_ffmpeg_executable(), '-y', '-f', 'lavfi', '-i', 'color=c=black:s=640x360', '-i', audio_file, '-shortest', '-c:v', 'libx264', '-c:a', 'aac', '-pix_fmt', 'yuv420p', output_video]
        subprocess.run(ffmpeg_cmd, check=True, capture_output=True, text=True, encoding='utf-8')
        print(f"🎵➡️🎬 Converted <{audio_file}> to <{output_video}> with FFmpeg\n")
        # delete audio file
        safe_remove_file(audio_file)
    return output_video
