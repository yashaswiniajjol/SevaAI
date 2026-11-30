
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session

from database.database import get_db
from database.models import Scheme
from pipeline.eligibility_engine import eligibility_engine
from pipeline.translator import translator

router = APIRouter(prefix="/api/eligibility", tags=["Eligibility"])


class EligibilityCheckRequest(BaseModel):
    scheme_id: int
    user_profile: Dict[str, Any]
    language: str = "en"


SUPPORTED_LANGUAGES = set(translator.SUPPORTED_LANGUAGES)


def translate_text(
    text: str,
    language: str,
    translation_warnings: Optional[List[str]] = None
) -> str:
    if not text or language == "en":
        return text

    outcome = translator.translate_from_english_with_status(text, language)
    if not outcome.complete and translation_warnings is not None:
        translator.add_translation_warning(translation_warnings, language)
    return outcome.text


def translate_criteria(
    items,
    language: str,
    translation_warnings: Optional[List[str]] = None
):
    if not isinstance(items, list):
        return items

    return [
        translate_text(str(item), language, translation_warnings)
        for item in items
    ]


@router.post("/check")
def check_eligibility(
    req: EligibilityCheckRequest,
    db: Session = Depends(get_db),
):
    language = (
        req.language
        if req.language in SUPPORTED_LANGUAGES
        else "en"
    )

    scheme = (
        db.query(Scheme)
        .filter(Scheme.id == req.scheme_id, Scheme.active_status.is_(True))
        .first()
    )

    if not scheme:
        message = translate_text("Scheme not found.", language)
        raise HTTPException(status_code=404, detail=message)

    rules = scheme.eligibility_rules or {}

    # Keep the existing rule-based eligibility calculation unchanged.
    result = eligibility_engine.evaluate(
        req.user_profile,
        rules,
    )
    translation_warnings = []
    scheme_name = (
        scheme.name
        if language == "en"
        else translate_text(scheme.name, language, translation_warnings)
    )

    # Translate every criteria message for the selected language.
    for key in (
        "matched_criteria",
        "unmatched_criteria",
        "missing_criteria",
    ):
        result[key] = translate_criteria(
            result.get(key, []),
            language,
            translation_warnings
        )

    # Translate the overall result message.
    status_messages = {
        "MATCHED": (
            "Your details match the available eligibility criteria."
        ),
        "NOT_MATCHED": (
            "One or more eligibility conditions are not satisfied."
        ),
        "UNKNOWN": (
            "There is insufficient information to confirm eligibility."
        ),
    }

    status = result.get("status")

    if status in status_messages:
        result["message"] = translate_text(
            status_messages[status],
            language,
            translation_warnings
        )

    # Preserve the original scheme information and API response structure.
    return {
        "scheme_id": scheme.id,
        "scheme_name": scheme_name,
        "verification_status": scheme.verification_status,
        "evaluation": result,
        "translation_warnings": translation_warnings,
    }
