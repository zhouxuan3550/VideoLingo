import html
import os
import re
from dataclasses import dataclass

import pandas as pd
from rich import print as rprint

from core.asr_backend.audio_preprocess import save_results
from core.utils.models import _3_1_SPLIT_BY_NLP, _3_2_SPLIT_BY_MEANING


@dataclass
class SubtitleCue:
    start: float
    end: float
    text: str


SRT_TIME_RE = re.compile(
    r"(?P<start>\d{1,2}:\d{2}:\d{2}[,.]\d{1,3})\s*-->\s*"
    r"(?P<end>\d{1,2}:\d{2}:\d{2}[,.]\d{1,3})"
)
TOKEN_RE = re.compile(
    r"[\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7a3]"
    r"|[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*"
    r"|[^\s]",
    re.UNICODE,
)


def _parse_srt_time(value: str) -> float:
    hours, minutes, seconds = value.replace(",", ".").split(":")
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)


def _clean_subtitle_text(lines: list[str]) -> str:
    text = " ".join(line.strip() for line in lines if line.strip())
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def parse_srt(content: str) -> list[SubtitleCue]:
    text = content.replace("\r\n", "\n").replace("\r", "\n").lstrip("\ufeff")
    cues: list[SubtitleCue] = []

    for block in re.split(r"\n\s*\n", text):
        lines = [line.strip() for line in block.split("\n") if line.strip()]
        if not lines:
            continue
        if lines[0].isdigit():
            lines = lines[1:]
        if not lines:
            continue

        time_index = next((i for i, line in enumerate(lines) if SRT_TIME_RE.search(line)), None)
        if time_index is None:
            continue

        match = SRT_TIME_RE.search(lines[time_index])
        if match is None:
            continue

        start = _parse_srt_time(match.group("start"))
        end = _parse_srt_time(match.group("end"))
        text_value = _clean_subtitle_text(lines[time_index + 1 :])
        if text_value and end > start:
            cues.append(SubtitleCue(start=start, end=end, text=text_value))

    return cues


def _meaningful_tokens(text: str) -> list[str]:
    tokens = TOKEN_RE.findall(text)
    return [token for token in tokens if re.search(r"\w|[\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7a3]", token)]


def _token_weight(token: str) -> int:
    cleaned = re.sub(r"[^\w\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7a3]", "", token)
    return max(len(cleaned), 1)


def _cues_to_word_rows(cues: list[SubtitleCue]) -> list[dict]:
    rows: list[dict] = []
    for cue in cues:
        tokens = _meaningful_tokens(cue.text)
        if not tokens:
            continue

        weights = [_token_weight(token) for token in tokens]
        total_weight = sum(weights)
        duration = cue.end - cue.start
        cursor = cue.start
        elapsed_weight = 0

        for token, weight in zip(tokens, weights):
            elapsed_weight += weight
            token_end = cue.start + duration * elapsed_weight / total_weight
            rows.append(
                {
                    "text": token,
                    "start": cursor,
                    "end": max(cursor, token_end),
                    "speaker_id": None,
                }
            )
            cursor = token_end

    return rows


def import_srt_as_transcript(srt_path: str) -> int:
    with open(srt_path, "r", encoding="utf-8-sig") as file:
        cues = parse_srt(file.read())

    if not cues:
        raise ValueError("No valid subtitle cues found in uploaded SRT file.")

    rows = _cues_to_word_rows(cues)
    if not rows:
        raise ValueError("No readable subtitle text found in uploaded SRT file.")

    os.makedirs("output/log", exist_ok=True)
    save_results(pd.DataFrame(rows))

    subtitle_lines = [cue.text for cue in cues]
    for path in (_3_1_SPLIT_BY_NLP, _3_2_SPLIT_BY_MEANING):
        with open(path, "w", encoding="utf-8") as file:
            file.write("\n".join(subtitle_lines))

    rprint(f"[green]✅ Imported {len(cues)} subtitle lines from uploaded SRT.[/green]")
    return len(cues)
