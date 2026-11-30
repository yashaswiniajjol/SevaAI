from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from database.database import get_db
from database.models import Scheme
from pipeline.translator import translator

router = APIRouter(prefix="/api/schemes", tags=["Schemes"])


def _translate_text_field(value, language: str, trans_entry: dict, translation_key: str, civic_map: dict, warnings: List[str]):
    if not isinstance(value, str) or not value.strip() or language == "en":
        return value

    field_translations = trans_entry.get(translation_key, {})
    if language in field_translations:
        return field_translations[language]
    if value in civic_map:
        return civic_map[value]

    outcome = translator.translate_from_english_with_status(value, language)
    if not outcome.complete:
        translator.add_translation_warning(warnings, language)
    return outcome.text


def _translate_scheme(scheme: Scheme, language: str) -> dict:
    translation_warnings: List[str] = []
    scheme_dict = {
        "id": scheme.id,
        "name": scheme.name,
        "department": scheme.department,
        "category": scheme.category,
        "description": scheme.description,
        "target_beneficiaries": scheme.target_beneficiaries,
        "eligibility": scheme.eligibility,
        "eligibility_rules": scheme.eligibility_rules,
        "benefits": scheme.benefits,
        "documents": scheme.documents,
        "application_steps": scheme.application_steps,
        "application_mode": scheme.application_mode,
        "application_location": scheme.application_location,
        "official_source_url": scheme.official_source_url,
        "source_domain": scheme.source_domain,
        "last_fetched_at": scheme.last_fetched_at.strftime("%Y-%m-%d %H:%M:%S") if scheme.last_fetched_at else "N/A",
        "last_verified_at": scheme.last_verified_at.strftime("%Y-%m-%d %H:%M:%S") if scheme.last_verified_at else "N/A",
        "content_hash": scheme.content_hash or "N/A",
        "verification_status": scheme.verification_status,
        "is_demo_data": getattr(scheme, "is_demo_data", False),
        "eligibility_option_labels": {}
    }

    if language and language != "en" and language in translator.SUPPORTED_LANGUAGES:
        try:
            trans_entry = None
            for k, val in translator.SCHEME_TRANSLATIONS.items():
                if k.lower() in scheme.name.lower():
                    trans_entry = val
                    break

            civic_map = translator.COMMON_CIVIC_TERMS.get(language, {})
            text_fields = {
                "name": "title",
                "description": "what_is_it",
                "target_beneficiaries": "target_beneficiaries",
                "eligibility": "who_can_apply",
                "benefits": "benefits",
                "department": "department",
                "category": "category",
                "application_steps": "how_to_apply",
                "application_mode": "application_mode",
                "application_location": "application_location"
            }
            for field, translation_key in text_fields.items():
                scheme_dict[field] = _translate_text_field(
                    scheme_dict[field],
                    language,
                    trans_entry or {},
                    translation_key,
                    civic_map,
                    translation_warnings
                )

            if isinstance(scheme.documents, list):
                translated_docs = []
                for doc in scheme.documents:
                    translated_docs.append(
                        _translate_text_field(
                            doc,
                            language,
                            {},
                            "documents",
                            civic_map,
                            translation_warnings
                        ) if isinstance(doc, str) else doc
                    )
                scheme_dict["documents"] = translated_docs
            elif isinstance(scheme.documents, str):
                scheme_dict["documents"] = _translate_text_field(
                    scheme.documents,
                    language,
                    {},
                    "documents",
                    civic_map,
                    translation_warnings
                )

            eligibility_rules = scheme_dict.get("eligibility_rules")
            if isinstance(eligibility_rules, dict):
                education_statuses = eligibility_rules.get("education_status")
                if not isinstance(education_statuses, list):
                    education_statuses = [education_statuses]
                for option in education_statuses:
                    if not isinstance(option, str) or not option.strip():
                        continue
                    if option in {"higher_education", "college"} and language in {"kn", "hi", "ta"}:
                        continue
                    outcome = translator.translate_from_english_with_status(
                        option.replace("_", " "),
                        language,
                    )
                    if outcome.complete:
                        scheme_dict["eligibility_option_labels"][option] = outcome.text
                    else:
                        translator.add_translation_warning(translation_warnings, language)
        except Exception as e:
            print(f"[SchemesRouter] Translation failed for lang={language} ({type(e).__name__})")
            translator.add_translation_warning(translation_warnings, language)

    scheme_dict["translation_warnings"] = translation_warnings
    return scheme_dict

@router.get("")
def list_schemes(
    category: Optional[str] = None,
    search: Optional[str] = None,
    status: Optional[str] = "approved",
    language: Optional[str] = "en",
    db: Session = Depends(get_db)
):
    query = db.query(Scheme).filter(Scheme.active_status.is_(True))

    if status:
        query = query.filter(Scheme.verification_status == status)

    if category and category.lower() != "all":
        query = query.filter(Scheme.category.ilike(f"%{category}%"))

    if search:
        s_term = f"%{search.strip()}%"
        query = query.filter(
            (Scheme.name.ilike(s_term)) |
            (Scheme.description.ilike(s_term)) |
            (Scheme.department.ilike(s_term)) |
            (Scheme.target_beneficiaries.ilike(s_term))
        )

    schemes = query.all()
    return [_translate_scheme(s, language) for s in schemes]

@router.get("/{scheme_id}")
def get_scheme_detail(
    scheme_id: int,
    language: Optional[str] = "en",
    db: Session = Depends(get_db)
):
    scheme = (
        db.query(Scheme)
        .filter(Scheme.id == scheme_id, Scheme.active_status.is_(True))
        .first()
    )
    if not scheme:
        raise HTTPException(status_code=404, detail="Scheme not found.")
    return _translate_scheme(scheme, language)
