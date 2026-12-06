import hashlib
import hmac
import json
import re
from typing import Dict, List

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from pipeline.translator import translator

router = APIRouter(prefix="/api/translations", tags=["Translations"])

UI_TEXTS_SHA256 = "035ec9efba88949607a66a71540317c6aed280e462304c434f62de7518329069"
_interface_cache: Dict[str, Dict[str, str]] = {}
_interface_warning_cache: Dict[str, List[str]] = {}


class InterfaceTranslationRequest(BaseModel):
    language: str
    texts: Dict[str, str] = Field(max_length=256)


def _validate_interface_texts(texts: Dict[str, str]) -> None:
    canonical = json.dumps(
        texts,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    if not hmac.compare_digest(digest, UI_TEXTS_SHA256):
        raise HTTPException(status_code=400, detail="Unsupported interface text set.")


@router.post("/interface")
def translate_interface(request: InterfaceTranslationRequest):
    language = request.language
    if language not in translator.SUPPORTED_LANGUAGES:
        raise HTTPException(status_code=422, detail="Unsupported language.")

    _validate_interface_texts(request.texts)
    if language == "en":
        return {"translations": request.texts, "translation_warnings": []}

    if language in _interface_cache:
        return {
            "translations": _interface_cache[language],
            "translation_warnings": _interface_warning_cache[language],
        }

    markers = {
        f"__UI_TEXT_{index:03d}__": (key, text)
        for index, (key, text) in enumerate(request.texts.items())
    }
    combined_text = "\n".join(
        f"{marker}\n{text}" for marker, (_, text) in markers.items()
    )
    outcome = translator.translate_from_english_with_status(combined_text, language)

    marker_pattern = re.compile(r"__UI_TEXT_\d{3}__")
    translated_blocks = {}
    found_markers = list(marker_pattern.finditer(outcome.text))
    for index, match in enumerate(found_markers):
        next_start = (
            found_markers[index + 1].start()
            if index + 1 < len(found_markers)
            else len(outcome.text)
        )
        translated_blocks[match.group(0)] = outcome.text[match.end():next_start].strip()

    translations = {}
    warnings: List[str] = []
    for marker, (key, original_text) in markers.items():
        translated_text = translated_blocks.get(marker, "")
        if translator.translation_appears_complete(original_text, translated_text, language):
            translations[key] = translated_text
        else:
            translations[key] = original_text
            translator.add_translation_warning(warnings, language)

    if not warnings:
        _interface_cache[language] = translations
        _interface_warning_cache[language] = warnings
    return {"translations": translations, "translation_warnings": warnings}
