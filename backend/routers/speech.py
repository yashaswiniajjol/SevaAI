from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from pipeline.pii_scrubber import pii_scrubber
from services.text_to_speech import tts_service

router = APIRouter(prefix="/api/speech", tags=["Speech"])

class TTSRequest(BaseModel):
    text: str
    language: str = "en"

@router.post("/tts")
def generate_tts(req: TTSRequest):
    if not req.text:
        raise HTTPException(status_code=400, detail="Text cannot be empty.")

    safe_text, _ = pii_scrubber.scrub(req.text)
    audio_b64 = tts_service.generate_audio_base64(safe_text, language=req.language)
    return {
        "text": safe_text,
        "language": req.language,
        "audio_base64": audio_b64
    }
