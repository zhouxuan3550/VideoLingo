from __future__ import annotations

import importlib.util
from pathlib import Path


REPLACEMENTS = {
    "Connection error": "连接错误",
    "\nIs Streamlit still running? If you accidentally stopped Streamlit, just restart it in your terminal:\n\n```bash\nstreamlit run yourscript.py\n```\n      ": "\nStreamlit 服务似乎没有运行。如果你不小心关闭了 VideoLingo，请在终端重新启动：\n\n```bash\nstreamlit run st.py\n```\n      ",
    "\\nIs Streamlit still running? If you accidentally stopped Streamlit, just restart it in your terminal:\\n\\n```bash\\nstreamlit run yourscript.py\\n```\\n      ": "\\nStreamlit 服务似乎没有运行。如果你不小心关闭了 VideoLingo，请在终端重新启动：\\n\\n```bash\\nstreamlit run st.py\\n```\\n      ",
    "Streamlit server is not responding. Are you connected to the internet?": "Streamlit 服务没有响应，请检查网络连接或重新启动 VideoLingo。",
}


def patch_streamlit_connection_error_text() -> None:
    """Localize Streamlit's built-in connection error screen."""
    spec = importlib.util.find_spec("streamlit")
    if spec is None or spec.origin is None:
        return

    streamlit_dir = Path(spec.origin).resolve().parent
    static_dir = streamlit_dir / "static" / "static" / "js"
    if not static_dir.exists():
        return

    for js_file in static_dir.glob("*.js"):
        try:
            text = js_file.read_text(encoding="utf-8")
        except OSError:
            continue

        updated = text
        for source, target in REPLACEMENTS.items():
            updated = updated.replace(source, target)

        if updated != text:
            js_file.write_text(updated, encoding="utf-8")
