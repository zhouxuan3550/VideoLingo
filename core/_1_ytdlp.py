import os,sys
import glob
import re
import subprocess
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


def _apply_cookie_opts(ydl_opts, cookiefile=None, browser=None):
    opts = dict(ydl_opts)
    opts.pop("cookiefile", None)
    opts.pop("cookiesfrombrowser", None)
    if cookiefile:
        opts["cookiefile"] = cookiefile
    if browser:
        # yt-dlp Python API format equals: --cookies-from-browser <browser>
        opts["cookiesfrombrowser"] = (browser,)
    return opts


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
    YoutubeDL = get_youtubedl()

    errors = []

    def _attempt(name, opts):
        try:
            _try_download_with_opts(YoutubeDL, url, opts)
            rprint(f"[green]Download succeeded with strategy: {name}[/green]")
            return True
        except DownloadError as e:
            errors.append((name, e))
            rprint(f"[yellow]Strategy failed [{name}]: {e}[/yellow]")
            return False

    # 1) Try cookie file first if set.
    if cookies_path and os.path.exists(cookies_path):
        if _attempt("cookiefile", _apply_cookie_opts(base_opts, cookiefile=cookies_path)):
            errors = []
    elif cookies_path:
        rprint(f"[yellow]Configured cookies_path does not exist: {cookies_path}[/yellow]")

    # 2) Try plain download.
    if errors != [] or not (cookies_path and os.path.exists(cookies_path)):
        if _attempt("default", base_opts):
            errors = []

    # 3) If still failed with bot checks, try browser cookies & anti-bot extractor args.
    if errors:
        bot_related = any(_is_bot_check_error(err) for _, err in errors)
        if bot_related:
            browsers = ["chrome", "chromium", "edge", "brave", "firefox", "safari"]
            for browser in browsers:
                if _attempt(f"browser:{browser}", _apply_cookie_opts(base_opts, browser=browser)):
                    errors = []
                    break
            if errors:
                for browser in browsers:
                    opts = _with_skip_webpage_args(_apply_cookie_opts(base_opts, browser=browser))
                    if _attempt(f"browser+skip_webpage:{browser}", opts):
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
            "1) Export a fresh `youtube.com` cookies.txt from an incognito/private window where you are logged in.\n"
            "   In same tab, open https://www.youtube.com/robots.txt before exporting cookies.\n"
            "2) Set the cookies.txt path in the VideoLingo YouTube authentication panel.\n"
            "3) Close all YouTube tabs after export to avoid cookie rotation.\n"
            "4) If logs mention EJS/PO Token, ensure network can access GitHub for `remote_components=ejs:github`,\n"
            "   or install `yt-dlp-ejs` locally.\n"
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
