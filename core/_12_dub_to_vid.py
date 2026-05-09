import os
import platform
import shutil
import subprocess

import cv2
import numpy as np
from rich.console import Console

from core._1_ytdlp import find_video_files
from core.asr_backend.audio_preprocess import (
    convert_video_to_audio,
    normalize_audio_volume,
    print_ffmpeg_subtitles_filter_help,
    resolve_ffmpeg_for_subtitle_burn,
)
from core.utils import *
from core.utils.models import *

console = Console()

DUB_VIDEO = "output/output_dub.mp4"
DUB_SUB_FILE = 'output/dub.srt'
DUB_SUB_BILINGUAL_FILE = 'output/dub_bilingual.srt'
DUB_SUB_BILINGUAL_ASS_FILE = "output/dub_bilingual.ass"
DUB_AUDIO = 'output/dub.mp3'

# ------------
# Same as core/_7_sub_into_vid._subtitles_filter.
# ------------
def _subtitles_filter(sub_path, force_style=None):
    path = os.path.abspath(sub_path).replace("\\", "/")
    if os.name == "nt" and len(path) >= 2 and path[1] == ":":
        path = path[0] + "\\:" + path[2:]
    if force_style:
        inner = force_style.replace("'", "''")
        return f"subtitles=filename={path}:force_style='{inner}'"
    return f"subtitles=filename={path}"


TRANS_FONT_SIZE = 17
TRANS_FONT_NAME = 'Arial'
if platform.system() == 'Linux':
    TRANS_FONT_NAME = 'NotoSansCJK-Regular'
if platform.system() == 'Darwin':
    TRANS_FONT_NAME = 'Arial Unicode MS'

TRANS_FONT_COLOR = '&H00FFFF'
TRANS_OUTLINE_COLOR = '&H000000'
TRANS_OUTLINE_WIDTH = 1 
TRANS_BACK_COLOR = '&H33000000'
DUB_BI_ZH_MARGIN_V = 28
DUB_BI_EN_MARGIN_V = 14


def _ffprobe_executable(ffmpeg_exe: str) -> str:
    ffprobe = os.path.join(os.path.dirname(ffmpeg_exe), "ffprobe")
    if os.path.isfile(ffprobe) and os.access(ffprobe, os.X_OK):
        return ffprobe
    return "ffprobe"


def _video_has_audio_stream(video_file: str, ffmpeg_exe: str) -> bool:
    ffprobe = _ffprobe_executable(ffmpeg_exe)
    cmd = [
        ffprobe,
        "-v",
        "error",
        "-select_streams",
        "a:0",
        "-show_entries",
        "stream=index",
        "-of",
        "csv=p=0",
        video_file,
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True)
        return result.returncode == 0 and bool(result.stdout.strip())
    except Exception:
        return False


def _get_dub_subtitle_mode() -> str:
    try:
        mode = str(load_key("dub.subtitle_mode")).strip().lower()
    except Exception:
        mode = "zh_only"
    return mode if mode in {"zh_only", "bilingual"} else "zh_only"


def _resolve_dub_subtitle_file() -> str:
    mode = _get_dub_subtitle_mode()
    if mode == "bilingual":
        if os.path.exists(DUB_SUB_BILINGUAL_FILE):
            return DUB_SUB_BILINGUAL_FILE
        rprint(
            f"[yellow]⚠️ Dub subtitle mode is bilingual, but file missing: "
            f"{DUB_SUB_BILINGUAL_FILE}. Fallback to Chinese-only subtitle.[/yellow]"
        )
    return DUB_SUB_FILE


def _srt_time_to_ass(ts: str) -> str:
    # SRT: HH:MM:SS,mmm  -> ASS: H:MM:SS.cc
    h, m, rest = ts.split(":")
    s, ms = rest.split(",")
    cs = int(round(int(ms) / 10.0))
    if cs >= 100:
        cs = 99
    return f"{int(h)}:{int(m):02d}:{int(s):02d}.{cs:02d}"


def _ass_escape(text: str) -> str:
    return (
        text.replace("\\", r"\\")
        .replace("{", r"\{")
        .replace("}", r"\}")
    )


def _srt_to_bilingual_ass(srt_path: str, ass_path: str):
    with open(srt_path, "r", encoding="utf-8") as f:
        content = f.read().strip()

    blocks = [b for b in content.split("\n\n") if b.strip()]
    events = []

    for block in blocks:
        lines = [ln.rstrip("\r") for ln in block.splitlines() if ln.strip()]
        if len(lines) < 3 or "-->" not in lines[1]:
            continue
        time_line = lines[1]
        text_lines = lines[2:]

        start_raw, end_raw = [x.strip() for x in time_line.split("-->", 1)]
        start_ass = _srt_time_to_ass(start_raw)
        end_ass = _srt_time_to_ass(end_raw)

        zh = _ass_escape(text_lines[0])
        en = _ass_escape(" ".join(text_lines[1:]).strip()) if len(text_lines) > 1 else ""

        if en:
            events.append(
                f"Dialogue: 0,{start_ass},{end_ass},EN,,0,0,0,,{en}"
            )
        events.append(
            f"Dialogue: 0,{start_ass},{end_ass},ZH,,0,0,0,,{zh}"
        )

    ass_text = (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        "WrapStyle: 0\n"
        "ScaledBorderAndShadow: yes\n"
        "YCbCr Matrix: TV.709\n\n"
        "[V4+ Styles]\n"
        "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,"
        "Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,"
        "Alignment,MarginL,MarginR,MarginV,Encoding\n"
        f"Style: ZH,{TRANS_FONT_NAME},17,&H0000FFFF,&H0000FFFF,&H00000000,&H33000000,"
        f"0,0,0,0,100,100,0,0,4,1,0,2,10,10,{DUB_BI_ZH_MARGIN_V},1\n"
        f"Style: EN,{TRANS_FONT_NAME},14,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,"
        f"0,0,0,0,100,100,0,0,1,1,0,2,10,10,{DUB_BI_EN_MARGIN_V},1\n\n"
        "[Events]\n"
        "Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n"
        + "\n".join(events)
        + ("\n" if events else "")
    )

    with open(ass_path, "w", encoding="utf-8") as f:
        f.write(ass_text)


def _resolve_subtitle_filter_for_dub():
    subtitle_file = _resolve_dub_subtitle_file()
    if not os.path.exists(subtitle_file):
        raise FileNotFoundError(f"Dub subtitle file not found: {subtitle_file}")

    mode = _get_dub_subtitle_mode()
    if mode == "bilingual":
        _srt_to_bilingual_ass(subtitle_file, DUB_SUB_BILINGUAL_ASS_FILE)
        return _subtitles_filter(DUB_SUB_BILINGUAL_ASS_FILE, force_style=None)

    dub_style = (
        f"FontSize={TRANS_FONT_SIZE},FontName={TRANS_FONT_NAME},"
        f"PrimaryColour={TRANS_FONT_COLOR},OutlineColour={TRANS_OUTLINE_COLOR},"
        f"OutlineWidth={TRANS_OUTLINE_WIDTH},BackColour={TRANS_BACK_COLOR},"
        f"Alignment=2,MarginV=27,BorderStyle=4"
    )
    return _subtitles_filter(subtitle_file, dub_style)


def merge_video_audio():
    """Merge video and audio, and reduce video volume"""
    VIDEO_FILE = find_video_files()
    background_file = _BACKGROUND_AUDIO_FILE

    # If Demucs is enabled but background track is missing, try to generate it here.
    if load_key("demucs") and not os.path.exists(background_file):
        rprint(
            f"[yellow]⚠️ Background track missing ({background_file}). "
            "Trying to generate with Demucs...[/yellow]"
        )
        try:
            if not os.path.exists(_RAW_AUDIO_FILE):
                convert_video_to_audio(VIDEO_FILE)
            from core.asr_backend.demucs_vl import demucs_audio

            demucs_audio()
        except ImportError as exc:
            rprint(
                f"[yellow]Demucs unavailable during final merge: {exc}. "
                "Will fallback without separated background.[/yellow]"
            )
        except Exception as exc:
            rprint(
                f"[yellow]Demucs failed during final merge: {exc}. "
                "Will fallback without separated background.[/yellow]"
            )
    
    if not load_key("burn_subtitles"):
        rprint("[bold yellow]Warning: A 0-second black video will be generated as a placeholder as subtitles are not burned in.[/bold yellow]")

        # Create a black frame
        frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(DUB_VIDEO, fourcc, 1, (1920, 1080))
        out.write(frame)
        out.release()

        rprint("[bold green]Placeholder video has been generated.[/bold green]")
        return

    ffmpeg_exe = resolve_ffmpeg_for_subtitle_burn()
    if not ffmpeg_exe:
        print_ffmpeg_subtitles_filter_help()
        exit(1)
    path_ffmpeg = shutil.which('ffmpeg')
    if path_ffmpeg and os.path.realpath(ffmpeg_exe) != os.path.realpath(path_ffmpeg):
        rprint(f"[cyan]Using FFmpeg with subtitles (not default PATH):[/cyan] {ffmpeg_exe}")

    # Normalize dub audio
    normalized_dub_audio = 'output/normalized_dub.wav'
    if not os.path.exists(DUB_AUDIO):
        raise FileNotFoundError(f"Dub audio not found: {DUB_AUDIO}")
    normalize_audio_volume(DUB_AUDIO, normalized_dub_audio)
    
    # Merge video and audio with translated subtitles
    video = cv2.VideoCapture(VIDEO_FILE)
    TARGET_WIDTH = int(video.get(cv2.CAP_PROP_FRAME_WIDTH))
    TARGET_HEIGHT = int(video.get(cv2.CAP_PROP_FRAME_HEIGHT))
    video.release()
    rprint(f"[bold green]Video resolution: {TARGET_WIDTH}x{TARGET_HEIGHT}[/bold green]")
    
    subtitle_filter = _resolve_subtitle_filter_for_dub()
    
    has_background = os.path.exists(background_file)
    if has_background:
        cmd = [
            ffmpeg_exe, '-y', '-i', VIDEO_FILE, '-i', background_file, '-i', normalized_dub_audio,
            '-filter_complex',
            f'[0:v]scale={TARGET_WIDTH}:{TARGET_HEIGHT}:force_original_aspect_ratio=decrease,'
            f'pad={TARGET_WIDTH}:{TARGET_HEIGHT}:(ow-iw)/2:(oh-ih)/2,'
            f'{subtitle_filter}[v];'
            f'[1:a][2:a]amix=inputs=2:duration=first:dropout_transition=3[a]'
        ]
    else:
        if _video_has_audio_stream(VIDEO_FILE, ffmpeg_exe):
            rprint(
                f"[yellow]⚠️ Background audio not found: {background_file}. "
                "Using original video audio as background (lowered volume).[/yellow]"
            )
            cmd = [
                ffmpeg_exe, '-y', '-i', VIDEO_FILE, '-i', normalized_dub_audio,
                '-filter_complex',
                f'[0:v]scale={TARGET_WIDTH}:{TARGET_HEIGHT}:force_original_aspect_ratio=decrease,'
                f'pad={TARGET_WIDTH}:{TARGET_HEIGHT}:(ow-iw)/2:(oh-ih)/2,'
                f'{subtitle_filter}[v];'
                f'[0:a]volume=0.22[bg];'
                f'[bg][1:a]amix=inputs=2:duration=first:dropout_transition=3[a]'
            ]
        else:
            rprint(
                f"[yellow]⚠️ Background audio not found: {background_file}. "
                "No original audio stream detected; using dubbing track only.[/yellow]"
            )
            cmd = [
                ffmpeg_exe, '-y', '-i', VIDEO_FILE, '-i', normalized_dub_audio,
                '-filter_complex',
                f'[0:v]scale={TARGET_WIDTH}:{TARGET_HEIGHT}:force_original_aspect_ratio=decrease,'
                f'pad={TARGET_WIDTH}:{TARGET_HEIGHT}:(ow-iw)/2:(oh-ih)/2,'
                f'{subtitle_filter}[v];'
                f'[1:a]anull[a]'
            ]

    if load_key("ffmpeg_gpu"):
        rprint("[bold green]Using GPU acceleration...[/bold green]")
        cmd.extend(['-map', '[v]', '-map', '[a]', '-c:v', 'h264_nvenc'])
    else:
        cmd.extend(['-map', '[v]', '-map', '[a]'])
    
    cmd.extend(['-c:a', 'aac', '-b:a', '96k', DUB_VIDEO])
    
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as e:
        stderr_text = (e.stderr or "").strip()
        stdout_text = (e.stdout or "").strip()
        if stderr_text:
            rprint(f"[bold red]FFmpeg failed:[/bold red]\n{stderr_text}")
        elif stdout_text:
            rprint(f"[bold red]FFmpeg failed:[/bold red]\n{stdout_text}")
        raise RuntimeError("Failed to merge dubbed video with FFmpeg") from e

    if not os.path.exists(DUB_VIDEO) or os.path.getsize(DUB_VIDEO) == 0:
        raise RuntimeError(f"FFmpeg finished but output video is missing or empty: {DUB_VIDEO}")
    rprint(f"[bold green]Video and audio successfully merged into {DUB_VIDEO}[/bold green]")

if __name__ == '__main__':
    merge_video_audio()
