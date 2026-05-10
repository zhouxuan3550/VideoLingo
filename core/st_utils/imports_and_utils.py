import io, zipfile
import os

import streamlit as st
from translations.translations import translate as t

def download_subtitle_zip_button(
    text: str,
    key: str = "download_subtitles_zip",
    use_container_width: bool = False,
    file_name: str = "subtitles.zip",
):
    zip_buffer = io.BytesIO()
    output_dir = "output"
    
    with zipfile.ZipFile(zip_buffer, "w") as zip_file:
        if os.path.isdir(output_dir):
            for file_name in os.listdir(output_dir):
                if file_name.endswith(".srt"):
                    file_path = os.path.join(output_dir, file_name)
                    with open(file_path, "rb") as file:
                        zip_file.writestr(file_name, file.read())
    
    zip_buffer.seek(0)
    
    st.download_button(
        label=text,
        data=zip_buffer,
        file_name=file_name,
        mime="application/zip",
        key=key,
        use_container_width=use_container_width,
    )

# st.markdown
give_star_button = """
<style>
    .github-button {
        display: block;
        width: 100%;
        padding: 0.68rem 0.9rem;
        color: #12322f;
        background: linear-gradient(135deg, #eef8f3 0%, #d7eee7 100%);
        border: 1px solid rgba(25, 90, 82, 0.18);
        border-radius: 10px;
        text-decoration: none;
        font-weight: 700;
        text-align: center;
        transition: transform 0.2s ease, border-color 0.2s ease;
        box-sizing: border-box;
    }
    .github-button:hover {
        transform: translateY(-1px);
        border-color: rgba(25, 90, 82, 0.42);
        color: #12322f;
    }
</style>
<a href="https://github.com/Huanshere/VideoLingo" target="_blank" style="text-decoration: none;">
    <div class="github-button">
        Star on GitHub 🌟
    </div>
</a>
"""

button_style = """
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&family=Libre+Baskerville:wght@700&display=swap');

:root {
    --vl-ink: #15201d;
    --vl-muted: #61706b;
    --vl-control: #1f6f63;
    --vl-control-hover: #18584f;
    --vl-paper: #fbfaf5;
    --vl-surface: #ffffff;
    --vl-line: rgba(34, 61, 55, 0.14);
    --vl-green: #1f6f63;
    --vl-green-soft: #dff2ea;
    --vl-amber: #c17f24;
    --vl-red: #b5473f;
}

.stApp {
    color: var(--vl-ink);
    background:
        radial-gradient(circle at top left, rgba(31, 111, 99, 0.14), transparent 32rem),
        linear-gradient(180deg, #fbfaf5 0%, #f4f0e7 100%);
    font-family: "IBM Plex Sans", sans-serif;
}

div[data-testid="stAppViewContainer"] > .main {
    background: transparent;
    padding-top: 0 !important;
}

div[data-testid="stHeader"] {
    display: none !important;
    height: 0 !important;
    min-height: 0 !important;
    background: transparent !important;
}

div[data-testid="stToolbar"],
div[data-testid="stDecoration"],
div[data-testid="stStatusWidget"] {
    display: none !important;
    height: 0 !important;
    min-height: 0 !important;
}

header {
    display: none !important;
    height: 0 !important;
    min-height: 0 !important;
}

section[data-testid="stSidebar"] {
    background: #f5f1e8;
    border-right: 1px solid var(--vl-line);
}

section[data-testid="stSidebar"] h1,
section[data-testid="stSidebar"] h2,
section[data-testid="stSidebar"] h3 {
    color: var(--vl-ink);
}

.block-container {
    max-width: 1180px;
    padding-top: 0.9rem;
    padding-bottom: 4rem;
}

h1, h2, h3 {
    letter-spacing: 0;
}

h1 {
    font-family: "Libre Baskerville", serif;
    font-size: 2.55rem;
    line-height: 1.08;
    color: var(--vl-ink);
}

h2 {
    font-size: 1.35rem;
    font-weight: 700;
    color: var(--vl-ink);
}

p {
    color: var(--vl-muted);
}

div[data-testid="stVerticalBlockBorderWrapper"] {
    border-color: var(--vl-line) !important;
    border-radius: 14px !important;
    background: rgba(255, 255, 255, 0.68);
    box-shadow: 0 18px 46px rgba(47, 42, 31, 0.07);
}

div[data-testid="stAlert"] {
    border-radius: 12px;
    border: 1px solid var(--vl-line);
}

div.stButton > button,
div.stDownloadButton > button {
    min-height: 2.7rem;
    color: var(--vl-ink);
    background: #ffffff;
    border: 1px solid rgba(31, 111, 99, 0.24);
    border-radius: 10px;
    font-weight: 700;
    transition: transform 0.16s ease, box-shadow 0.16s ease, border-color 0.16s ease;
    box-shadow: 0 6px 18px rgba(31, 111, 99, 0.08);
}

div.stDownloadButton > button {
    color: #14594f;
    background: linear-gradient(135deg, rgba(223, 242, 234, 0.82), rgba(255, 255, 255, 0.82));
    border-color: rgba(31, 111, 99, 0.32);
}

div[data-baseweb="select"] > div,
div[data-baseweb="input"] > div,
div[data-baseweb="textarea"] > div {
    background-color: var(--vl-control) !important;
    border-color: rgba(255, 255, 255, 0.16) !important;
    color: #f7f3ea !important;
}

div[data-baseweb="select"] > div:hover,
div[data-baseweb="input"] > div:hover,
div[data-baseweb="textarea"] > div:hover {
    background-color: var(--vl-control-hover) !important;
    border-color: rgba(255, 255, 255, 0.26) !important;
}

div[data-baseweb="select"] span,
div[data-baseweb="input"] input,
div[data-baseweb="textarea"] textarea {
    color: #f7f3ea !important;
}

div[data-baseweb="select"] svg {
    color: #f7f3ea !important;
}

div[data-testid="stExpander"] summary {
    background-color: var(--vl-control) !important;
    color: #f7f3ea !important;
    border-radius: 12px 12px 0 0 !important;
}

div[data-testid="stExpander"] summary *,
div[data-testid="stExpander"] summary p,
div[data-testid="stExpander"] summary span,
div[data-testid="stExpander"] summary svg {
    color: #f7f3ea !important;
    fill: #f7f3ea !important;
}

div[data-testid="stExpander"] summary:hover {
    background-color: var(--vl-control-hover) !important;
}

div.stButton > button:hover,
div.stDownloadButton > button:hover {
    color: #12322f;
    border-color: rgba(31, 111, 99, 0.6);
    transform: translateY(-1px);
    box-shadow: 0 10px 26px rgba(31, 111, 99, 0.14);
}

div.stButton > button[kind="primary"] {
    color: #fff;
    background: linear-gradient(135deg, #1f6f63, #18584f);
    border-color: #1f6f63;
    box-shadow: 0 14px 30px rgba(31, 111, 99, 0.24);
}

div.stButton > button[kind="primary"]:hover {
    color: #fff;
    border-color: #18584f;
    box-shadow: 0 18px 38px rgba(31, 111, 99, 0.30);
}

div.stButton > button:active,
div.stButton > button:focus,
div.stDownloadButton > button:active,
div.stDownloadButton > button:focus {
    box-shadow: 0 0 0 3px rgba(31, 111, 99, 0.16) !important;
    border-color: rgba(31, 111, 99, 0.72) !important;
}

div[data-baseweb="popover"] {
    background: transparent !important;
}

div[data-baseweb="popover"] ul,
div[data-baseweb="popover"] [role="listbox"],
div[data-baseweb="menu"] {
    background: #ebe7dd !important;
    border: 1px solid rgba(34, 61, 55, 0.22) !important;
    border-radius: 12px !important;
    box-shadow: 0 18px 42px rgba(47, 42, 31, 0.20) !important;
    overflow: hidden !important;
}

div[data-baseweb="popover"] li,
div[data-baseweb="popover"] [role="option"] {
    color: var(--vl-ink) !important;
    background: #ebe7dd !important;
}

div[data-baseweb="popover"] li:hover,
div[data-baseweb="popover"] [role="option"]:hover {
    color: #12322f !important;
    background: #d8e5dd !important;
}

div[data-baseweb="popover"] [aria-selected="true"],
div[data-baseweb="popover"] [role="option"][aria-selected="true"] {
    color: #12322f !important;
    background: #c7dbd3 !important;
}

.vl-hero {
    padding: 1.45rem 0 1.1rem;
    border-bottom: 1px solid var(--vl-line);
    margin-bottom: 1.1rem;
}

.vl-eyebrow {
    color: var(--vl-green);
    font-size: 0.78rem;
    font-weight: 800;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    margin-bottom: 0.42rem;
}

.vl-title {
    color: var(--vl-ink);
    font-family: "Libre Baskerville", serif;
    font-size: 2.4rem;
    line-height: 1.08;
    margin: 0 0 0.6rem;
}

.vl-subtitle {
    max-width: 780px;
    color: var(--vl-muted);
    font-size: 1rem;
    line-height: 1.62;
    margin: 0;
}

.vl-status-card {
    min-height: 96px;
    padding: 1rem;
    border: 1px solid var(--vl-line);
    border-radius: 14px;
    background: rgba(255, 255, 255, 0.72);
    box-shadow: 0 14px 34px rgba(47, 42, 31, 0.06);
}

.vl-status-card.ready {
    border-color: rgba(31, 111, 99, 0.28);
    background: linear-gradient(180deg, rgba(255,255,255,0.88), rgba(231,246,239,0.76));
}

.vl-status-card.pending {
    border-color: rgba(193, 127, 36, 0.26);
}

.vl-status-label {
    color: var(--vl-muted);
    font-size: 0.78rem;
    font-weight: 700;
    text-transform: uppercase;
    margin-bottom: 0.42rem;
}

.vl-status-value {
    color: var(--vl-ink);
    font-size: 1.08rem;
    font-weight: 800;
}

.vl-config-heading {
    display: grid;
    grid-template-columns: minmax(180px, 0.42fr) minmax(240px, 0.58fr);
    gap: 1rem;
    align-items: end;
    margin: 1.15rem 0 0.7rem;
}

.vl-config-title {
    color: var(--vl-ink);
    font-size: 1.22rem;
    font-weight: 850;
    line-height: 1.2;
}

.vl-config-copy {
    color: var(--vl-muted);
    font-size: 0.94rem;
    line-height: 1.55;
    text-align: right;
}

.vl-section-kicker {
    color: var(--vl-green);
    font-size: 0.92rem;
    font-weight: 800;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    margin-bottom: 0.35rem;
}

.vl-step-head {
    display: flex;
    justify-content: space-between;
    gap: 1rem;
    align-items: flex-start;
    margin-bottom: 0.35rem;
}

.vl-step-head h2 {
    margin: 0;
}

.vl-step-badge {
    flex: 0 0 auto;
    min-width: 5.2rem;
    padding: 0.34rem 0.72rem;
    border-radius: 999px;
    font-size: 0.78rem;
    font-weight: 850;
    text-align: center;
    letter-spacing: 0.02em;
    border: 1px solid transparent;
}

.vl-step-badge.ready {
    color: #0f4f45;
    background: #dff2ea;
    border-color: rgba(31, 111, 99, 0.22);
}

.vl-step-badge.active {
    color: #6d430b;
    background: #f8e6bf;
    border-color: rgba(193, 127, 36, 0.28);
}

.vl-step-badge.pending {
    color: #61706b;
    background: rgba(255, 255, 255, 0.72);
    border-color: var(--vl-line);
}

.vl-step-list {
    color: var(--vl-muted);
    line-height: 1.74;
    margin: 0.4rem 0 1rem;
}

.vl-step-list strong {
    color: var(--vl-ink);
}

.vl-divider {
    height: 1px;
    background: var(--vl-line);
    margin: 1rem 0;
}

.vl-run-panel {
    padding: 1rem;
    border: 1px solid var(--vl-line);
    border-radius: 14px;
    background: rgba(255, 255, 255, 0.72);
    margin: 0.75rem 0 1rem;
}

.vl-run-panel.running {
    border-color: rgba(31, 111, 99, 0.36);
    background: linear-gradient(135deg, rgba(255,255,255,0.86), rgba(223,242,234,0.68));
}

.vl-run-panel.paused,
.vl-run-panel.stopped {
    border-color: rgba(193, 127, 36, 0.34);
    background: linear-gradient(135deg, rgba(255,255,255,0.86), rgba(252,238,211,0.66));
}

.vl-run-panel.error {
    border-color: rgba(181, 71, 63, 0.34);
    background: linear-gradient(135deg, rgba(255,255,255,0.88), rgba(252,226,223,0.66));
}

.vl-run-title {
    color: var(--vl-ink);
    font-size: 1rem;
    font-weight: 800;
    margin-bottom: 0.25rem;
}

.vl-run-detail {
    color: var(--vl-muted);
    font-size: 0.92rem;
}

.vl-result-header {
    color: var(--vl-ink);
    font-size: 1rem;
    font-weight: 800;
    margin: 0.8rem 0 0.55rem;
}

.vl-muted-note {
    color: var(--vl-muted);
    font-size: 0.92rem;
    line-height: 1.55;
}

@media (max-width: 700px) {
    .vl-title {
        font-size: 2rem;
    }
    .vl-config-heading {
        grid-template-columns: 1fr;
    }
    .vl-config-copy {
        text-align: left;
    }
    .vl-step-head {
        align-items: flex-start;
        flex-direction: column;
    }
    .block-container {
        padding-left: 1rem;
        padding-right: 1rem;
    }
}
</style>
"""
