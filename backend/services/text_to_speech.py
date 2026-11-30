import os
import base64
from io import BytesIO
from gtts import gTTS
from pipeline.pii_scrubber import pii_scrubber

class TextToSpeechService:
    """
    Multilingual Text-to-Speech service supporting Indian languages.
    Languages: English, Kannada, Hindi, Tamil, Telugu, Malayalam, Marathi, Punjabi.
    Returns audio as base64 data URI for browser playback.
    """

    LANG_MAP = {
        "en": "en",
        "kn": "kn",
        "hi": "hi",
        "ta": "ta",
        "te": "te",
        "ml": "ml",
        "mr": "mr",
        "pa": "pa"
    }

    def __init__(self):
        self.audio_cache: dict = {}

    def generate_audio_base64(self, text: str, language: str = "en") -> str:
        """Generates MP3 audio base64 URI for text with LRU caching."""
        if not text or not text.strip():
            return ""

        safe_text, _ = pii_scrubber.scrub(text)
        cache_key = (safe_text[:120], language)
        if cache_key in self.audio_cache:
            return self.audio_cache[cache_key]

        lang_code = self.LANG_MAP.get(language, "en")

        # Clean markdown bold/italics for clear audio reading
        clean_text = safe_text.replace("**", "").replace("*", "").replace("#", "").replace("`", "")
        # Truncate text cleanly at sentence boundary if too long for audio summary
        if len(clean_text) > 500:
            truncated = clean_text[:500]
            last_delim = max(truncated.rfind("."), truncated.rfind("।"), truncated.rfind("?"), truncated.rfind("\n"))
            if last_delim > 150:
                clean_text = truncated[:last_delim + 1]
            else:
                clean_text = truncated

        try:
            tts = gTTS(text=clean_text, lang=lang_code, slow=False)
            fp = BytesIO()
            tts.write_to_fp(fp)
            fp.seek(0)
            audio_b64 = base64.b64encode(fp.read()).decode("utf-8")
            return f"data:audio/mp3;base64,{audio_b64}"
        except Exception as e:
            print(f"[TTS] Audio generation failed ({type(e).__name__})")
            return ""

tts_service = TextToSpeechService()
