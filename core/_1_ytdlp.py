import os,sys
import glob
import re
import subprocess
from pathlib import Path
from core.utils import *


BOT_CHECK_HINTS = (
    "Sign in to confirm you’re not a bot",
    "Sign in to confirm you're not a bot",
    "Use --cookies-from-browser or --cookies",
)
FORMAT_UNAVAILABLE_HINTS = (
    "Requested format is not available",
    "Only images are available for download",
)


def _get_cookies_path():
    try:
        return str(load_key("youtube.cookies_path") or "").strip()
    except Exception:
        return ""


def _get_cookies_browser():
    try:
        browser = str(load_key("youtube.cookies_from_browser") or "").strip().lower()
    except Exception:
        return ""
    return "" if browser in {"", "none", "off", "false"} else browser


def _get_cookies_browser_profile():
    try:
        profile = str(load_key("youtube.cookies_browser_profile") or "").strip()
    except Exception:
        return ""
    if profile.lower() in {"", "none", "auto"}:
        return ""
    if profile.lower() == "default":
        return "Default"
    return profile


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


def _apply_cookie_opts(ydl_opts, cookiefile=None, browser=None, profile=None):
    opts = dict(ydl_opts)
    opts.pop("cookiefile", None)
    opts.pop("cookiesfrombrowser", None)
    if cookiefile:
        opts["cookiefile"] = cookiefile
    if browser:
        # yt-dlp Python API format equals: --cookies-from-browser <browser>
        opts["cookiesfrombrowser"] = (browser, profile) if profile else (browser,)
    return opts


def _unique(items):
    seen = set()
    result = []
    for item in items:
        marker = item if item is not None else ""
        if marker in seen:
            continue
        seen.add(marker)
        result.append(item)
    return result


def _detect_browser_profiles(browser):
    if browser != "chrome" or sys.platform != "darwin":
        return [None]

    chrome_root = Path.home() / "Library/Application Support/Google/Chrome"
    profiles = [None]
    if not chrome_root.exists():
        return profiles

    for profile_dir in sorted(chrome_root.iterdir()):
        if not profile_dir.is_dir():
            continue
        if profile_dir.name != "Default" and not profile_dir.name.startswith("Profile "):
            continue
        if (
            (profile_dir / "Cookies").exists()
            or (profile_dir / "Network" / "Cookies").exists()
        ):
            profiles.append(profile_dir.name)
    return profiles


def _browser_attempts(configured_browser, configured_profile):
    preferred = [configured_browser] if configured_browser else []
    fallback = ["chrome", "chromium", "edge", "brave", "firefox", "safari"]
    browsers = _unique([browser for browser in preferred + fallback if browser])

    for browser in browsers:
        if configured_profile and browser == configured_browser:
            profiles = [configured_profile]
        else:
            profiles = _detect_browser_profiles(browser)
        for profile in _unique(profiles):
            yield browser, profile


def _is_bot_check_error(error):
    msg = str(error)
    return any(hint in msg for hint in BOT_CHECK_HINTS)


def _is_format_unavailable_error(error):
    msg = str(error)
    return any(hint in msg for hint in FORMAT_UNAVAILABLE_HINTS)


def _try_download_with_opts(YoutubeDL, url, ydl_opts):
    with YoutubeDL(ydl_opts) as ydl:
        ydl.download([url])


def _with_skip_webpage_args(ydl_opts):
    opts = dict(ydl_opts)
    extractor_args = dict(opts.get("extractor_args", {}))
    # yt-dlp wiki suggests skipping webpage/configs in some anti-bot cases.
    extractor_args["youtubetab"] = {"skip": ["webpage"]}
    youtube_args = dict(extractor_args.get("youtube", {}))
    youtube_args["player_skip"] = ["webpage", "configs"]
    # Prefer cookie-capable web clients.
    youtube_args["player_client"] = ["web_safari", "web"]
    extractor_args["youtube"] = youtube_args
    opts["extractor_args"] = extractor_args
    return opts


def _with_missing_pot_fallback(ydl_opts):
    opts = dict(ydl_opts)
    extractor_args = dict(opts.get("extractor_args", {}))
    youtube_args = dict(extractor_args.get("youtube", {}))
    # Allow returning formats that may work even when PO token cannot be fetched.
    youtube_args["formats"] = ["missing_pot"]
    extractor_args["youtube"] = youtube_args
    opts["extractor_args"] = extractor_args
    return opts


def _with_relaxed_format(ydl_opts):
    opts = dict(ydl_opts)
    # Relax format constraints when the requested resolution/combination is unavailable.
    opts["format"] = "bv*+ba/b"
    return opts

def sanitize_filename(filename):
    # Remove or replace illegal characters
    filename = re.sub(r'[<>:"/\\|?*]', '', filename)
    # Ensure filename doesn't start or end with a dot or space
    filename = filename.strip('. ')
    # Use default name if filename is empty
    return filename if filename else 'video'

def update_ytdlp():
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "--upgrade", "yt-dlp[default]"])
        if 'yt_dlp' in sys.modules:
            del sys.modules['yt_dlp']
        # Optional but useful for YouTube JS challenge solving.
        try:
            import yt_dlp_ejs  # noqa: F401
        except Exception:
            try:
                subprocess.check_call([sys.executable, "-m", "pip", "install", "--upgrade", "yt-dlp-ejs"])
                rprint("[green]yt-dlp-ejs installed[/green]")
            except subprocess.CalledProcessError:
                rprint("[yellow]Warning: Failed to install yt-dlp-ejs, will rely on remote components.[/yellow]")
        rprint("[green]yt-dlp updated[/green]")
    except subprocess.CalledProcessError as e:
        rprint(f"[yellow]Warning: Failed to update yt-dlp: {e}[/yellow]")
    from yt_dlp import YoutubeDL
    return YoutubeDL


def get_youtubedl():
    if os.environ.get("VIDEOLINGO_AUTO_UPDATE_YTDLP") == "1":
        return update_ytdlp()

    try:
        from yt_dlp import YoutubeDL
    except ImportError as exc:
        raise ImportError(
            "yt-dlp is not installed. Run `python install.py`, or set "
            "VIDEOLINGO_AUTO_UPDATE_YTDLP=1 to allow VideoLingo to install/update it."
        ) from exc
    return YoutubeDL


def download_video_ytdlp(url, save_path='output', resolution='1080'):
    from yt_dlp.utils import DownloadError

    os.makedirs(save_path, exist_ok=True)
    base_opts = {
        'format': 'bestvideo+bestaudio/best' if resolution == 'best' else f'bestvideo[height<={resolution}]+bestaudio/best[height<={resolution}]',
        'outtmpl': f'{save_path}/%(title)s.%(ext)s',
        'noplaylist': True,
        'writethumbnail': True,
        'postprocessors': [{'key': 'FFmpegThumbnailsConvertor', 'format': 'jpg'}],
        # avoid long noisy logs inside Streamlit
        'noprogress': True,
        # be gentler to reduce temporary bot/rate-limit triggers
        'sleep_interval_requests': 0.8,
        # Enable downloading EJS challenge components when needed.
        'remote_components': ['ejs:github'],
    }

    cookies_path = _get_cookies_path()
    configured_browser = _get_cookies_browser()
    configured_profile = _get_cookies_browser_profile()
    YoutubeDL = get_youtubedl()

    errors = []
    auth_succeeded = False

    def _attempt(name, opts):
        try:
            _try_download_with_opts(YoutubeDL, url, opts)
            rprint(f"[green]Download succeeded with strategy: {name}[/green]")
            return True
        except DownloadError as e:
            errors.append((name, e))
            rprint(f"[yellow]Strategy failed [{name}]: {e}[/yellow]")
            return False

    # 1) Try explicit authentication choices first if set.
    if cookies_path and os.path.exists(cookies_path):
        if not _is_netscape_cookies_file(cookies_path):
            errors.append(
                (
                    "invalid_cookiefile",
                    DownloadError(
                        f"{cookies_path!r} exists but is not a Netscape cookies file. "
                        "Use a cookies export extension or yt-dlp's cookies-from-browser option; "
                        "do not save the youtube.com/robots.txt page as cookies.txt."
                    ),
                )
            )
            rprint(f"[yellow]Configured cookies_path is not a Netscape cookies file: {cookies_path}[/yellow]")
        elif _attempt("cookiefile", _apply_cookie_opts(base_opts, cookiefile=cookies_path)):
            errors = []
            auth_succeeded = True
    elif cookies_path:
        rprint(f"[yellow]Configured cookies_path does not exist: {cookies_path}[/yellow]")

    if configured_browser and not auth_succeeded:
        for browser, profile in _browser_attempts(configured_browser, configured_profile):
            if browser != configured_browser:
                continue
            if _attempt(
                f"configured_browser:{browser}{':' + profile if profile else ''}",
                _apply_cookie_opts(base_opts, browser=browser, profile=profile),
            ):
                errors = []
                auth_succeeded = True
                break

    # 2) Try plain download if no explicit auth succeeded or was provided.
    if not auth_succeeded and (errors != [] or not (cookies_path and os.path.exists(cookies_path))):
        if _attempt("default", base_opts):
            errors = []

    # 3) If still failed with bot checks, try browser cookies & anti-bot extractor args.
    if errors:
        bot_related = any(_is_bot_check_error(err) for _, err in errors)
        if bot_related:
            browser_attempts = list(_browser_attempts(configured_browser, configured_profile))
            for browser, profile in browser_attempts:
                if _attempt(
                    f"browser:{browser}{':' + profile if profile else ''}",
                    _apply_cookie_opts(base_opts, browser=browser, profile=profile),
                ):
                    errors = []
                    break
            if errors:
                for browser, profile in browser_attempts:
                    opts = _with_skip_webpage_args(
                        _apply_cookie_opts(base_opts, browser=browser, profile=profile)
                    )
                    if _attempt(f"browser+skip_webpage:{browser}{':' + profile if profile else ''}", opts):
                        errors = []
                        break
            if errors and cookies_path and os.path.exists(cookies_path):
                opts = _with_skip_webpage_args(_apply_cookie_opts(base_opts, cookiefile=cookies_path))
                if _attempt("cookiefile+skip_webpage", opts):
                    errors = []

    # 4) If format is unavailable, retry with relaxed format + missing_pot fallback.
    if errors and any(_is_format_unavailable_error(err) for _, err in errors):
        relaxed = _with_missing_pot_fallback(_with_relaxed_format(base_opts))
        if _attempt("relaxed_format+missing_pot", relaxed):
            errors = []
        elif cookies_path and os.path.exists(cookies_path):
            if _attempt(
                "cookiefile+relaxed_format+missing_pot",
                _with_missing_pot_fallback(
                    _with_relaxed_format(
                        _apply_cookie_opts(base_opts, cookiefile=cookies_path)
                    )
                ),
            ):
                errors = []
        else:
            for browser in ("chrome", "safari"):
                if _attempt(
                    f"browser+relaxed_format+missing_pot:{browser}",
                    _with_missing_pot_fallback(
                        _with_relaxed_format(
                            _apply_cookie_opts(base_opts, browser=browser)
                        )
                    ),
                ):
                    errors = []
                    break

    if errors:
        last_name, last_error = errors[-1]
        help_msg = (
            "YouTube authentication still failed.\n"
            "Suggestions:\n"
            "1) Make sure the selected Chrome profile is logged into YouTube, then open https://www.youtube.com/robots.txt once in that same profile.\n"
            "2) If browser cookies still fail, export a fresh Netscape-format `youtube.com` cookies.txt from that logged-in profile.\n"
            "3) Set the cookies.txt path in the VideoLingo YouTube authentication panel.\n"
            "4) Close all YouTube tabs after export to avoid cookie rotation.\n"
            "5) If logs mention EJS/PO Token, ensure network can access GitHub for `remote_components=ejs:github`,\n"
            "   or install `yt-dlp-ejs` locally.\n"
            f"Configured browser: {configured_browser or 'none'}\n"
            f"Configured browser profile: {configured_profile or 'auto'}\n"
            f"Configured cookies.txt: {cookies_path or 'none'}\n"
            f"Last strategy: {last_name}"
        )
        raise DownloadError(f"{last_error}\n{help_msg}") from last_error
    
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
