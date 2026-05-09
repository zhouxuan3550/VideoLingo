from core.tts_backend.custom_tts import _volcengine_tts_with_prefix
from core.utils import except_handler


@except_handler("Failed to generate audio using Doubao TTS", retry=3, delay=1)
def doubao_tts(text: str, save_path: str) -> None:
    """
    Doubao TTS backend based on Volcengine OpenSpeech API v1.
    Reads config from `doubao_tts.*` and falls back to `custom_tts.*` for compatibility.
    """
    _volcengine_tts_with_prefix(
        text=text,
        save_path=save_path,
        key_prefix="doubao_tts",
        fallback_prefix="custom_tts",
    )

