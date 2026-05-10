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
                current_cookies = load_key("youtube.cookies_path")
                cookies_path = st.text_input(
                    t("cookies.txt path"),
                    value=current_cookies,
                    help=t("If YouTube asks for bot verification, provide exported cookies.txt from a logged-in browser."),
                )
                if cookies_path != current_cookies:
                    update_key("youtube.cookies_path", cookies_path)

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
