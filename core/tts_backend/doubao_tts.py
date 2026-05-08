import base64
import json
import re
import uuid
from pathlib import Path

import requests
from pydub import AudioSegment

from core.utils import except_handler, load_key

DOUBAO_TTS_URL = "https://openspeech.bytedance.com/api/v3/tts/unidirectional"


def _looks_like_mp3_header(data: bytes) -> bool:
    """Best-effort validation for MP3 payloads before handing them to ffmpeg."""
    if not data or len(data) < 4:
        return False
    if data.startswith(b"ID3"):
        return True
    if data[0] != 0xFF:
        return False
    # MPEG audio sync word: 11 set bits.
    return (data[1] & 0xE0) == 0xE0


def _decode_base64_audio_chunks(audio_chunks: list[str]) -> bytes:
    """Decode one or more base64 audio chunks and concatenate the bytes."""
    decoded_parts = []
    for chunk in audio_chunks:
        cleaned = re.sub(r"\s+", "", chunk)
        if not cleaned:
            continue
        decoded_parts.append(base64.b64decode(cleaned + "==="))
    return b"".join(decoded_parts)


def _extract_audio_bytes_from_response(response: requests.Response) -> bytes:
    """Doubao may return either raw audio bytes or JSON with base64-encoded audio."""
    content = response.content
    content_type = (response.headers.get("Content-Type") or "").lower()
    stripped = content.lstrip()
    decoded_text = None

    # Some Doubao responses incorrectly label JSON as audio/mpeg.
    looks_like_json = stripped.startswith(b"{") or stripped.startswith(b"[")

    try:
        decoded_text = stripped.decode("utf-8")
        payload = json.loads(decoded_text) if looks_like_json else response.json()
    except ValueError:
        payload = None

    if payload is None:
        if decoded_text is None:
            try:
                decoded_text = stripped.decode("utf-8")
            except UnicodeDecodeError:
                decoded_text = None

        if decoded_text:
            data_matches = re.findall(r'"data"\s*:\s*"([^"]+)"', decoded_text, re.DOTALL)
            code_match = re.search(r'"code"\s*:\s*(\d+)', decoded_text)
            message_match = re.search(r'"message"\s*:\s*"([^"]*)"', decoded_text, re.DOTALL)
            if data_matches:
                if code_match and code_match.group(1) != "0":
                    raise ValueError(
                        f"Doubao TTS returned error code {code_match.group(1)}: {message_match.group(1) if message_match else decoded_text[:300]}"
                    )
                try:
                    return _decode_base64_audio_chunks(data_matches)
                except Exception as exc:
                    raise ValueError("Doubao TTS JSON-like audio data is not valid base64") from exc

    if payload is None:
        if "audio" in content_type or "mpeg" in content_type:
            return content
        return content

    if payload.get("code") != 0:
        raise ValueError(
            f"Doubao TTS returned error code {payload.get('code')}: {payload.get('message') or payload}"
        )

    audio_field = payload.get("data")
    if isinstance(audio_field, str):
        audio_chunks = [audio_field]
    elif isinstance(audio_field, list):
        audio_chunks = [chunk for chunk in audio_field if isinstance(chunk, str)]
    else:
        raise ValueError(f"Doubao TTS JSON response missing audio data: {payload}")

    if not audio_chunks:
        raise ValueError(f"Doubao TTS JSON response missing audio data: {payload}")

    try:
        return _decode_base64_audio_chunks(audio_chunks)
    except Exception as exc:
        raise ValueError("Doubao TTS JSON audio data is not valid base64") from exc


@except_handler("Failed to generate audio using Doubao TTS", retry=3, delay=1)
def doubao_tts(text: str, save_path: str) -> None:
    api_key = load_key("doubao_tts.api_key")
    resource_id = load_key("doubao_tts.resource_id")
    voice = load_key("doubao_tts.voice")

    if not api_key:
        raise ValueError("Doubao API Key is not set")
    if not resource_id:
        raise ValueError("Doubao resource id is not set")
    if not voice:
        raise ValueError("Doubao voice is not set")

    request_id = str(uuid.uuid4())
    payload = {
        "user": {"uid": "videolingo"},
        "req_params": {
            "text": text,
            "speaker": voice,
            "audio_params": {
                "format": "mp3",
                "sample_rate": 24000,
            },
        },
    }
    headers = {
        "X-Api-Key": api_key,
        "X-Api-Resource-Id": resource_id,
        "X-Api-Request-Id": request_id,
        "Content-Type": "application/json",
        "Accept": "audio/mpeg",
    }

    speech_file_path = Path(save_path)
    speech_file_path.parent.mkdir(parents=True, exist_ok=True)
    temp_mp3_path = speech_file_path.with_suffix(".mp3")

    response = requests.post(
        DOUBAO_TTS_URL,
        headers=headers,
        data=json.dumps(payload),
        stream=True,
        timeout=120,
    )
    response.raise_for_status()

    audio_bytes = _extract_audio_bytes_from_response(response)
    header_bytes = audio_bytes[:16]

    try:
        if not audio_bytes:
            raise ValueError("Doubao TTS returned empty audio content")

        if not _looks_like_mp3_header(header_bytes):
            error_preview = audio_bytes[:300].decode("utf-8", errors="ignore").strip()
            raise ValueError(f"Doubao TTS response is not a valid MP3 file: {error_preview or '<binary>'}")

        with open(temp_mp3_path, "wb") as temp_file:
            temp_file.write(audio_bytes)

        audio_segment = AudioSegment.from_file(temp_mp3_path, format="mp3")
        duration_seconds = len(audio_segment) / 1000
        if duration_seconds < 0.3 or audio_segment.dBFS < -55:
            raise ValueError(
                "Doubao TTS returned near-silent audio. Please verify the Doubao voice/resource_id combination."
            )

        audio_segment.export(speech_file_path, format="wav")
        print(f"Audio saved to {speech_file_path}")
    except Exception as exc:
        if audio_bytes and not _looks_like_mp3_header(header_bytes):
            error_preview = audio_bytes[:300].decode("utf-8", errors="ignore").strip()
            raise ValueError(
                f"Doubao TTS response is not a valid MP3 file: {error_preview or str(exc)}"
            ) from exc
        raise
    finally:
        temp_mp3_path.unlink(missing_ok=True)


if __name__ == "__main__":
    doubao_tts("Hi! Welcome to VideoLingo!", "doubao_tts_test.wav")
