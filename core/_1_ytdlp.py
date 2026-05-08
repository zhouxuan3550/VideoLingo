import copy
import os,sys
import glob
import re
import sqlite3
import subprocess
import shutil
from core.utils import *


class VideoDownloadError(RuntimeError):
    pass

def sanitize_filename(filename):
    # Remove or replace illegal characters
    filename = re.sub(r'[<>:"/\\|?*]', '', filename)
    # Ensure filename doesn't start or end with a dot or space
    filename = filename.strip('. ')
    # Use default name if filename is empty
    return filename if filename else 'video'

def update_ytdlp():
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "--upgrade", "yt-dlp"])
        if 'yt_dlp' in sys.modules:
            del sys.modules['yt_dlp']
        rprint("[green]yt-dlp updated[/green]")
    except subprocess.CalledProcessError as e:
        rprint("[yellow]Warning: Failed to update yt-dlp: {e}[/yellow]")
    from yt_dlp import YoutubeDL
    return YoutubeDL


def _build_ydl_opts(save_path, resolution):
    ydl_opts = {
        'format': 'bestvideo+bestaudio/best' if resolution == 'best' else f'bestvideo[height<={resolution}]+bestaudio/best[height<={resolution}]',
        'outtmpl': f'{save_path}/%(title)s.%(ext)s',
        'noplaylist': True,
        'writethumbnail': True,
        'postprocessors': [{'key': 'FFmpegThumbnailsConvertor', 'format': 'jpg'}],
    }
    node_path = _find_node_runtime()
    if node_path:
        ydl_opts["js_runtimes"] = {"node": {"path": node_path}}
    return ydl_opts


def _find_node_runtime():
    node_path = shutil.which("node")
    if node_path:
        return node_path

    nvm_candidates = sorted(
        glob.glob(os.path.expanduser("~/.nvm/versions/node/*/bin/node"))
    )
    if nvm_candidates:
        return nvm_candidates[-1]

    for candidate in (
        "/opt/homebrew/bin/node",
        "/usr/local/bin/node",
    ):
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return None


def _get_cookiefile_path():
    try:
        cookies_path = load_key("youtube.cookies_path")
    except KeyError:
        return None

    if isinstance(cookies_path, str):
        cookies_path = cookies_path.strip()
    return cookies_path or None


def _get_browser_cookie_candidates():
    try:
        browser_choice = load_key("youtube.cookies_from_browser")
    except KeyError:
        browser_choice = "auto"

    if not isinstance(browser_choice, str):
        return []

    browser_choice = browser_choice.strip().lower()
    if browser_choice in {"", "none"}:
        return []
    if browser_choice != "auto":
        return [browser_choice]

    if sys.platform == "darwin":
        return ["safari", "chrome", "edge", "brave", "firefox", "chromium"]
    if sys.platform.startswith("win"):
        return ["chrome", "edge", "firefox", "brave", "chromium"]
    return ["chrome", "chromium", "firefox", "edge", "brave"]


def _get_browser_profile(browser):
    try:
        profile = load_key("youtube.cookies_browser_profile")
    except KeyError:
        return None
    if not isinstance(profile, str):
        return None
    profile = profile.strip()
    if not profile:
        return None
    if browser == "safari":
        return None
    return profile


def _should_retry_with_browser_cookies(error):
    message = str(error)
    return (
        "Sign in to confirm you’re not a bot" in message
        or "Sign in to confirm you're not a bot" in message
        or "--cookies-from-browser" in message
    )


def _chrome_cookie_db_summary(browser, profile=None):
    from yt_dlp.cookies import _find_files, _get_chromium_based_browser_settings, _newest

    config = _get_chromium_based_browser_settings(browser)
    if profile:
        search_root = os.path.join(config["browser_dir"], profile)
    else:
        search_root = config["browser_dir"]

    cookie_database_path = _newest(_find_files(search_root, "Cookies", logger=None))
    if cookie_database_path is None:
        return None

    conn = sqlite3.connect(f"file:{cookie_database_path}?mode=ro", uri=True)
    try:
        cursor = conn.cursor()
        total = cursor.execute("SELECT COUNT(*) FROM cookies").fetchone()[0]
        yt_related = cursor.execute(
            "SELECT COUNT(*) FROM cookies WHERE host_key LIKE '%youtube%' OR host_key LIKE '%google%'"
        ).fetchone()[0]
        return {
            "path": cookie_database_path,
            "total": total,
            "yt_related": yt_related,
        }
    finally:
        conn.close()


def _diagnose_browser_cookie_source(browser):
    from yt_dlp.cookies import extract_cookies_from_browser

    profile = _get_browser_profile(browser)
    profile_suffix = f" (profile: {profile})" if profile else ""

    try:
        jar = extract_cookies_from_browser(browser, profile=profile)
        cookies = list(jar)
        yt_related = [
            cookie for cookie in cookies
            if "youtube" in cookie.domain or "google" in cookie.domain
        ]
        if yt_related:
            return f"{browser}{profile_suffix}: loaded {len(yt_related)} YouTube/Google cookies"

        if browser in {"chrome", "edge", "brave", "chromium"}:
            summary = _chrome_cookie_db_summary(browser, profile=profile)
            if summary and summary["yt_related"] > 0:
                return (
                    f"{browser}{profile_suffix}: found {summary['yt_related']} encrypted YouTube/Google cookies "
                    f"in {summary['path']}, but yt-dlp could not decrypt them. "
                    "This usually means macOS blocked access to the browser's Safe Storage key."
                )
        return f"{browser}{profile_suffix}: no usable YouTube cookies were found"
    except PermissionError as error:
        return f"{browser}{profile_suffix}: permission denied while reading browser cookies ({error})"
    except FileNotFoundError as error:
        return f"{browser}{profile_suffix}: {error}"
    except Exception as error:
        message = str(error)
        if "find-generic-password failed" in message:
            return (
                f"{browser}{profile_suffix}: browser cookies were found, but macOS Keychain access failed "
                "while reading the Safe Storage key"
            )
        return f"{browser}{profile_suffix}: {type(error).__name__}: {message}"


def _format_auth_error(url, attempted_browsers, original_error, diagnostics):
    browser_text = ", ".join(attempted_browsers) if attempted_browsers else "none"
    diagnostic_text = "\n".join(f"- {line}" for line in diagnostics) if diagnostics else "- no extra diagnostics"
    return (
        "Video download failed because YouTube requested sign-in verification.\n\n"
        f"URL: {url}\n"
        f"Browsers tried for cookies: {browser_text}\n\n"
        "Browser diagnostics:\n"
        f"{diagnostic_text}\n\n"
        "Open the app sidebar > Youtube Settings and either:\n"
        "1. Set `Cookies Path` to an exported YouTube cookies file, or\n"
        "2. Choose the browser where you are already signed into YouTube, and if needed set `Cookies Browser Profile`.\n\n"
        f"Original yt-dlp error: {original_error}"
    )


def _download_with_opts(YoutubeDL, url, ydl_opts):
    with YoutubeDL(ydl_opts) as ydl:
        ydl.download([url])


def download_video_ytdlp(url, save_path='output', resolution='1080'):
    from yt_dlp.utils import DownloadError

    os.makedirs(save_path, exist_ok=True)
    ydl_opts = _build_ydl_opts(save_path, resolution)

    cookies_path = _get_cookiefile_path()
    if cookies_path and os.path.exists(cookies_path):
        ydl_opts["cookiefile"] = str(cookies_path)

    YoutubeDL = update_ytdlp()
    try:
        _download_with_opts(YoutubeDL, url, ydl_opts)
    except DownloadError as first_error:
        if not _should_retry_with_browser_cookies(first_error):
            raise

        attempted_browsers = []
        diagnostics = []
        for browser in _get_browser_cookie_candidates():
            attempted_browsers.append(browser)
            retry_opts = copy.deepcopy(ydl_opts)
            retry_opts["cookiesfrombrowser"] = (
                browser,
                _get_browser_profile(browser),
                None,
                None,
            )
            try:
                _download_with_opts(YoutubeDL, url, retry_opts)
                break
            except Exception:
                diagnostics.append(_diagnose_browser_cookie_source(browser))
                continue
        else:
            raise VideoDownloadError(
                _format_auth_error(url, attempted_browsers, first_error, diagnostics)
            ) from first_error
    
    # Check and rename files after download
    for file in os.listdir(save_path):
        if os.path.isfile(os.path.join(save_path, file)):
            filename, ext = os.path.splitext(file)
            new_filename = sanitize_filename(filename)
            if new_filename != filename:
                os.rename(os.path.join(save_path, file), os.path.join(save_path, new_filename + ext))

def find_video_files(save_path='output'):
    video_files = [file for file in glob.glob(save_path + "/*") if os.path.splitext(file)[1][1:].lower() in load_key("allowed_video_formats")]
    # change \\ to /, this happen on windows
    if sys.platform.startswith('win'):
        video_files = [file.replace("\\", "/") for file in video_files]
    video_files = [file for file in video_files if not file.startswith("output/output")]
    if len(video_files) != 1:
        raise ValueError(f"Number of videos found {len(video_files)} is not unique. Please check.")
    return video_files[0]

if __name__ == '__main__':
    # Example usage
    url = input('Please enter the URL of the video you want to download: ')
    resolution = input('Please enter the desired resolution (360/480/720/1080, default 1080): ')
    resolution = int(resolution) if resolution.isdigit() else 1080
    download_video_ytdlp(url, resolution=resolution)
    print(f"🎥 Video has been downloaded to {find_video_files()}")
