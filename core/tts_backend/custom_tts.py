import base64
import uuid
from pathlib import Path

import requests

from core.utils import except_handler, load_key


def _load_tts_key(
    primary_prefix: str, field: str, default, fallback_prefix: str | None = None
):
    primary_key = f"{primary_prefix}.{field}"
    try:
        return load_key(primary_key)
    except Exception:
        if fallback_prefix:
            fallback_key = f"{fallback_prefix}.{field}"
            try:
                return load_key(fallback_key)
            except Exception:
                return default
        return default


def _decode_audio_from_response(payload: dict) -> bytes:
    # Common response shape: {"code": ..., "message": ..., "data": "<base64>"}
    audio_b64 = payload.get("data")
    if not audio_b64:
        # Defensive fallback for potential alternate field names
        audio_b64 = payload.get("audio") or payload.get("audio_data")
    if not audio_b64:
        raise ValueError(f"No audio data field found in response: {payload}")
    if isinstance(audio_b64, str) and "," in audio_b64 and "base64" in audio_b64[:40]:
        audio_b64 = audio_b64.split(",", 1)[1]
    return base64.b64decode(audio_b64)


def _volcengine_tts_with_prefix(
    text: str,
    save_path: str,
    key_prefix: str = "custom_tts",
    fallback_prefix: str | None = None,
) -> None:
    api_key = str(_load_tts_key(key_prefix, "api_key", "", fallback_prefix)).strip()
    endpoint = str(
        _load_tts_key(
            key_prefix,
            "endpoint",
            "https://openspeech.bytedance.com/api/v1/tts",
            fallback_prefix,
        )
    ).strip()
    auth_mode = str(
        _load_tts_key(key_prefix, "auth_mode", "x-api-key", fallback_prefix)
    ).strip().lower()
    cluster = str(_load_tts_key(key_prefix, "cluster", "volcano_tts", fallback_prefix)).strip()
    uid = str(_load_tts_key(key_prefix, "uid", "VideoLingo", fallback_prefix)).strip()
    voice_type = str(_load_tts_key(key_prefix, "voice_type", "BV001", fallback_prefix)).strip()
    encoding = str(_load_tts_key(key_prefix, "encoding", "wav", fallback_prefix)).strip().lower()
    speed_ratio = float(_load_tts_key(key_prefix, "speed_ratio", 1.0, fallback_prefix))
    volume_ratio = float(_load_tts_key(key_prefix, "volume_ratio", 1.0, fallback_prefix))
    pitch_ratio = float(_load_tts_key(key_prefix, "pitch_ratio", 1.0, fallback_prefix))

    if not api_key:
        raise ValueError(f"{key_prefix}.api_key is empty")
    if not endpoint:
        raise ValueError(f"{key_prefix}.endpoint is empty")
    if not cluster:
        raise ValueError(f"{key_prefix}.cluster is empty")
    if not voice_type:
        raise ValueError(f"{key_prefix}.voice_type is empty")

    headers = {"Content-Type": "application/json"}
    if auth_mode == "bearer":
        headers["Authorization"] = f"Bearer;{api_key}"
    else:
        headers["x-api-key"] = api_key

    payload = {
        "app": {"cluster": cluster},
        "user": {"uid": uid or "VideoLingo"},
        "audio": {
            "voice_type": voice_type,
            "encoding": encoding,
            "speed_ratio": speed_ratio,
            "volume_ratio": volume_ratio,
            "pitch_ratio": pitch_ratio,
        },
        "request": {
            "reqid": uuid.uuid4().hex,
            "text": text,
            "operation": "query",
        },
    }

    speech_file_path = Path(save_path)
    speech_file_path.parent.mkdir(parents=True, exist_ok=True)

    resp = requests.post(endpoint, headers=headers, json=payload, timeout=90)
    resp.raise_for_status()

    # Some gateways may return binary directly; standard API returns JSON(base64).
    content_type = (resp.headers.get("Content-Type") or "").lower()
    if content_type.startswith("audio/"):
        audio_bytes = resp.content
    else:
        resp_json = resp.json()
        code = resp_json.get("code")
        if code not in (0, 200, 3000, "0", "200", "3000", None):
            raise ValueError(f"TTS API error: code={code}, response={resp_json}")
        audio_bytes = _decode_audio_from_response(resp_json)

    with open(speech_file_path, "wb") as f:
        f.write(audio_bytes)


@except_handler("Failed to generate audio using custom TTS", retry=3, delay=1)
def custom_tts(text: str, save_path: str) -> None:
    """
    Custom TTS backend (Volcengine OpenSpeech API v1).
    Default auth mode is x-api-key (new Doubao TTS access method).
    """
    _volcengine_tts_with_prefix(text=text, save_path=save_path, key_prefix="custom_tts")


if __name__ == "__main__":
    custom_tts("This is a test.", "custom_tts_test.wav")
