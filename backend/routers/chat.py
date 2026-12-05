import logging
import re

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any, Tuple
from datetime import datetime
from sqlalchemy.orm import Session

from database.database import get_db
from database.models import Scheme, SchemeChunk, CivicCenter
from pipeline.document_utils import DOCUMENT_FOLLOWUP_TEXT, normalize_document_names
from pipeline.pii_scrubber import pii_scrubber
from pipeline.translator import translator
from pipeline.rag import rag_pipeline
from pipeline.llm import llm_engine
from pipeline.eligibility_engine import eligibility_engine
from pipeline.answer_validator import answer_validator
from pipeline.intent_recognizer import intent_recognizer
from pipeline.conversational_templates import conversational_templates
from pipeline.conversation_manager import conversation_manager
from services.text_to_speech import tts_service
from services.location_service import location_service
from services.session_identity import session_client_id

logger = logging.getLogger(__name__)
CHAT_RETRIEVAL_THRESHOLD = 0.60

router = APIRouter(prefix="/api/chat", tags=["Chat"])

class ChatRequest(BaseModel):
    query: Optional[str] = None
    message: Optional[str] = None
    language: str = "en" # Supported language code
    category: Optional[str] = "all"
    user_profile: Optional[Dict[str, Any]] = None # {occupation, land_holding_hectares, income, state, age, gender, category}
    scheme_id: Optional[int] = None
    session_id: Optional[str] = None

class SourceCitation(BaseModel):
    scheme_name: str
    department: str
    source_url: str
    verification_status: str
    last_verified_at: str

class ChatResponse(BaseModel):
    answer: str
    reply: Optional[str] = None
    language: str
    original_query: str
    pii_scrubbed: bool
    detected_pii: Dict[str, int]
    sources: List[SourceCitation]
    official_sources: Optional[List[SourceCitation]] = []
    eligibility_result: Optional[Dict[str, Any]] = None
    retrieval_sufficient: bool
    grounded_scheme_used: Optional[bool] = False
    top_similarity: float
    audio_base64: Optional[str] = None
    session_id: Optional[str] = None
    followup_suggestions: List[str] = []
    detected_intent: Optional[str] = None
    intent: Optional[str] = None
    generation_mode: Optional[str] = None
    translation_warnings: List[str] = Field(default_factory=list)

class ResetSessionRequest(BaseModel):
    session_id: str


def _format_source_verified_at(value: Any) -> str:
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, str) and value.strip().lower() not in {"", "verified", "n/a"}:
        return value.strip()
    return "N/A"


def _log_retrieval_result(rag_result: Dict[str, Any], threshold: float) -> None:
    chunks = rag_result.get("chunks") or []
    chunk_ids = [chunk.get("chunk_id") for chunk in chunks if chunk.get("chunk_id") is not None]
    scheme_ids = sorted({
        chunk.get("scheme_id")
        for chunk in chunks
        if chunk.get("scheme_id") is not None
    })
    logger.info(
        "Chat retrieval mode=%s threshold=%.2f top_score=%.3f "
        "chunk_ids=%s scheme_ids=%s abstained=%s",
        "sentence_transformer" if rag_pipeline.model is not None else "fallback",
        threshold,
        float(rag_result.get("top_similarity") or 0.0),
        chunk_ids,
        scheme_ids,
        not bool(rag_result.get("is_sufficient") and chunks),
    )


def _sanitize_state_specific_chunk(
    chunk: Dict[str, Any],
    state: Optional[str],
) -> Dict[str, Any]:
    if isinstance(state, str) and state.strip().casefold() == "karnataka":
        return chunk
    sanitized = dict(chunk)
    for field in ("content", "application_steps"):
        value = sanitized.get(field)
        if isinstance(value, str) and "ssp karnataka" in value.casefold():
            sanitized[field] = re.sub(
                r"\s+or\s+State\s+Portal\s*\(e\.g\.\s*SSP\s+Karnataka\s*/\s*SSP\s+Post-Matric\)",
                "",
                value,
                flags=re.IGNORECASE,
            )
    return sanitized


def _chunk_has_karnataka_portal_guidance(chunk: Dict[str, Any]) -> bool:
    return any(
        isinstance(chunk.get(field), str)
        and "ssp karnataka" in chunk[field].casefold()
        for field in ("content", "application_steps")
    )


def _student_context_is_related(
    query: str,
    intent: str,
    pending_flow: Optional[str],
    explicit_schemes: List[str],
    current_profile: Dict[str, Any],
) -> bool:
    if intent == "GENERAL_CHAT":
        return False
    if intent == "PROFILE_UPDATE" and pending_flow in {
        "STUDENT_AWAITING_STATE",
        "STUDENT_AWAITING_GOAL",
        "STUDENT_AWAITING_COURSE",
    }:
        return True
    mentions_student_assistance = bool(re.search(
        r"\b(?:student|scholarships?|fellowships?|stipends?|education|college|"
        r"university|school|loan|financial assistance|financial aid|subsidy)\b"
        r"|vidya\s+lakshmi",
        query,
        re.IGNORECASE,
    ))
    if intent == "FOLLOW_UP_RESPONSE":
        if any(
            re.search(pattern, query, re.IGNORECASE)
            for pattern in intent_recognizer.UNSUPPORTED_PATTERNS
        ):
            return False
        if explicit_schemes and not mentions_student_assistance:
            return False
        if pending_flow == "STUDENT_AWAITING_COURSE":
            return True
        state = current_profile.get("state")
        if (
            pending_flow == "STUDENT_AWAITING_STATE"
            and isinstance(state, str)
            and state.strip()
            and state.casefold() in query.casefold()
        ):
            return True
        return bool(
            pending_flow in {
                "STUDENT_AWAITING_STATE",
                "STUDENT_AWAITING_GOAL",
                "STUDENT_AWAITING_COURSE",
            }
            and re.fullmatch(
                r"(?:yes|yeah|sure|ok|okay|tell me more|more details|continue|go ahead)"
                r"[\s!.,?]*",
                query,
                re.IGNORECASE,
            )
        )
    if intent in {"STUDENT_INTRO", "SCHOLARSHIP_ENQUIRY"}:
        return True
    if mentions_student_assistance:
        return True
    if explicit_schemes:
        return False
    return (
        pending_flow in {
            "STUDENT_AWAITING_STATE",
            "STUDENT_AWAITING_GOAL",
            "STUDENT_AWAITING_COURSE",
        }
        and intent in {
            "APPLICATION_PROCESS",
            "DOCUMENT_ENQUIRY",
            "ELIGIBILITY_ENQUIRY",
            "BENEFITS_ENQUIRY",
        }
    )


def _resolve_followup_schemes(
    query: str,
    db: Session,
) -> Tuple[List[Scheme], bool, Optional[str]]:
    explicit_schemes = intent_recognizer.detect_explicit_schemes(query)
    lower_query = query.casefold()
    reference_type = None
    if re.search(r"\binterest\s+subsid(?:y|ies)\b", lower_query):
        reference_type = "interest_subsidy"
    elif re.search(r"\bincome\b.{0,30}\bsubsid(?:y|ies)\b", lower_query):
        reference_type = "income_subsidy"
    elif re.search(r"\bsubsid(?:y|ies)\b", lower_query):
        reference_type = "subsidy"
    elif re.search(r"\bscholarships?\b", lower_query):
        reference_type = "scholarship"
    elif re.search(r"\b(?:education\s+)?loans?\b", lower_query):
        reference_type = "loan"

    if not explicit_schemes and reference_type is None:
        return [], False, None

    schemes = db.query(Scheme).filter(
        Scheme.active_status.is_(True),
        Scheme.verification_status == "approved",
    ).all()
    chunk_term = {
        "subsidy": "subsid",
        "interest_subsidy": "subsid",
        "income_subsidy": "subsid",
        "scholarship": "scholarship",
        "loan": "loan",
    }.get(reference_type)
    chunks = (
        db.query(SchemeChunk).filter(
            SchemeChunk.verification_status == "approved",
            SchemeChunk.content.ilike(f"%{chunk_term}%"),
        ).all()
        if chunk_term
        else []
    )
    chunks_by_scheme: Dict[int, List[str]] = {}
    for chunk in chunks:
        chunks_by_scheme.setdefault(chunk.scheme_id, []).append(chunk.content or "")

    matches = []
    for scheme in schemes:
        if explicit_schemes and any(
            canonical.casefold() in (scheme.name or "").casefold()
            for canonical in explicit_schemes
        ):
            matches.append(scheme)
            continue
        if explicit_schemes:
            continue

        source_text = " ".join([
            scheme.name or "",
            scheme.description or "",
            scheme.target_beneficiaries or "",
            scheme.eligibility or "",
            scheme.benefits or "",
            *chunks_by_scheme.get(scheme.id, []),
        ]).casefold()
        if reference_type == "subsidy":
            matches_reference = "subsid" in source_text
        elif reference_type == "interest_subsidy":
            reference_texts = [
                scheme.description or "",
                scheme.eligibility or "",
                scheme.benefits or "",
                *chunks_by_scheme.get(scheme.id, []),
            ]
            matches_reference = any(
                re.search(r"\binterest\b.{0,60}\bsubsid", text, re.IGNORECASE)
                or re.search(r"\bsubsid\w*\b.{0,60}\binterest\b", text, re.IGNORECASE)
                for text in reference_texts
            )
        elif reference_type == "income_subsidy":
            reference_texts = [
                scheme.description or "",
                scheme.eligibility or "",
                scheme.benefits or "",
                *chunks_by_scheme.get(scheme.id, []),
            ]
            matches_reference = any(
                "subsid" in text.casefold()
                and (
                    "income" in text.casefold()
                    or re.search(
                        r"\bfamil(?:y|ies)\b.{0,40}\b(?:below|under|less than)\b"
                        r".{0,40}(?:₹|rs\.?|inr)",
                        text,
                        re.IGNORECASE,
                    )
                )
                for text in reference_texts
            )
        elif reference_type == "scholarship":
            matches_reference = "scholarship" in source_text
        else:
            matches_reference = "loan" in source_text
        if matches_reference:
            matches.append(scheme)

    matches.sort(key=lambda scheme: scheme.id)
    return matches, True, reference_type


def _scheme_followup_context(scheme: Scheme) -> Dict[str, Any]:
    return {
        "scheme_id": scheme.id,
        "scheme_name": scheme.name,
        "department": scheme.department,
        "category": scheme.category,
        "description": scheme.description,
        "eligibility": scheme.eligibility,
        "eligibility_rules": scheme.eligibility_rules,
        "benefits": scheme.benefits,
        "documents": scheme.documents,
        "application_steps": scheme.application_steps,
        "source_url": scheme.official_source_url,
        "verification_status": scheme.verification_status,
        "last_verified_at": _format_source_verified_at(scheme.last_verified_at),
    }


def _is_personal_eligibility_question(query: str) -> bool:
    return bool(
        re.search(
            r"\b(?:am\s+i\s+eligible|do\s+i\s+qualify|can\s+i\s+apply|"
            r"would\s+i\s+qualify|do\s+i\s+meet)\b",
            query,
            re.IGNORECASE,
        )
        or re.search(r"(?:ನಾನು.{0,20}ಅರ್ಹ|मैं.{0,20}पात्र|எனக்கு.{0,20}தகுதி)", query)
    )


def _eligibility_pending_question(result: Optional[Dict[str, Any]]) -> Optional[str]:
    if not result or result.get("status") != "UNKNOWN":
        return None

    missing = " ".join(result.get("missing_criteria") or []).casefold()
    questions = (
        ("age", "ASK_AGE"),
        ("state", "ASK_STATE"),
        ("education", "ASK_EDUCATION"),
        ("category", "ASK_CATEGORY"),
        ("gender", "ASK_GENDER"),
        ("crop", "ASK_CROP"),
        ("occupation", "ASK_OCCUPATION"),
        ("land ownership", "ASK_LAND_OWNERSHIP"),
        ("land holding area", "ASK_LAND_AREA"),
        ("head of family", "ASK_HEAD_OF_FAMILY"),
        ("income tax", "ASK_TAXPAYER"),
        ("tax", "ASK_TAXPAYER"),
        ("income", "ASK_INCOME"),
    )
    return next((question for term, question in questions if term in missing), None)


def _eligibility_question_text(pending_q: str, user_lang: str) -> str:
    question_key = {
        "ASK_HEAD_OF_FAMILY": "eligibility_ask_family_head",
    }.get(
        pending_q,
        pending_q.lower().replace("ask_", "eligibility_ask_"),
    )
    return conversational_templates.get_template(question_key, user_lang)


def _eligibility_summary(
    result: Dict[str, Any],
    scheme: Dict[str, Any],
    profile: Dict[str, Any],
    user_lang: str,
) -> str:
    scheme_name = scheme.get("scheme_name") or scheme.get("name") or "this scheme"
    status = result.get("status")
    if status == "MATCHED":
        return conversational_templates.get_template(
            "eligibility_matched", user_lang
        ).format(scheme=scheme_name)
    if status == "NOT_MATCHED":
        unmatched = result.get("unmatched_criteria") or []
        rules = scheme.get("eligibility_rules") or {}
        age = profile.get("age")
        minimum_age = rules.get("min_age")
        if (
            len(unmatched) == 1
            and "age limit" in unmatched[0].casefold()
            and isinstance(age, (int, float))
            and isinstance(minimum_age, (int, float))
            and age < minimum_age
        ):
            return conversational_templates.get_template(
                "eligibility_future_age", user_lang
            ).format(age=minimum_age)
        return conversational_templates.get_template(
            "eligibility_not_matched", user_lang
        ).format(scheme=scheme_name)

    return conversational_templates.get_template("eligibility_unknown", user_lang)


def _unknown_eligibility_answer(
    result: Dict[str, Any],
    user_lang: str,
    pending_q: Optional[str] = None,
) -> Tuple[str, Optional[str]]:
    pending_q = pending_q or _eligibility_pending_question(result)
    answer = conversational_templates.get_template("eligibility_unknown", user_lang)
    if pending_q:
        answer = f"{answer} {_eligibility_question_text(pending_q, user_lang)}"
    return answer, pending_q


def _build_resolved_followup(
    scheme: Scheme,
    db: Session,
    query: str,
    intent: str,
    reference_type: Optional[str],
    profile: Dict[str, Any],
    user_lang: str,
    translation_warnings: List[str],
    user_state: Optional[str],
) -> Tuple[str, Optional[Dict[str, Any]], List[SourceCitation], Optional[str]]:
    source = [_scheme_source_citation(scheme)]
    lower_query = query.casefold()
    pending_q = None

    if re.search(r"\b(?:interest\s+)?subsid(?:y|ies)\b", lower_query):
        subsidy_chunks = db.query(SchemeChunk).filter(
            SchemeChunk.scheme_id == scheme.id,
            SchemeChunk.verification_status == "approved",
        ).all()
        chunk_benefits = [
            chunk.content
            for chunk in subsidy_chunks
            if "subsid" in (chunk.content or "").casefold()
        ]
        benefit_text = scheme.benefits or ""
        if "subsid" not in benefit_text.casefold():
            benefit_text = " ".join(chunk_benefits)
        record_texts = [
            scheme.benefits or "",
            scheme.eligibility or "",
            *chunk_benefits,
        ]
        record_text = " ".join(record_texts).casefold()
        interest_subsidy_recorded = any(
            re.search(r"\binterest\b.{0,60}\bsubsid", text, re.IGNORECASE)
            or re.search(r"\bsubsid\w*\b.{0,60}\binterest\b", text, re.IGNORECASE)
            for text in record_texts
        )
        requires_interest_subsidy = bool(
            re.search(r"\binterest\s+subsid(?:y|ies)\b", lower_query)
        )
        if "subsid" in record_text and (
            not requires_interest_subsidy or interest_subsidy_recorded
        ):
            message = (
                f"**{scheme.name}**\n\n"
                f"Available verified benefit information: {benefit_text}\n\n"
                "The available record does not provide separate structured eligibility "
                "rules for this subsidy, so I can’t confirm personal eligibility from it."
            )
        else:
            message = (
                f"The available verified record for **{scheme.name}** does not specify "
                "the requested subsidy benefit or its eligibility criteria."
            )
        if user_lang != "en":
            message = _translate_followup_text(message, user_lang, translation_warnings)
        return message, None, source, pending_q

    scheme_text = " ".join([
        scheme.name or "",
        scheme.description or "",
        scheme.target_beneficiaries or "",
        scheme.benefits or "",
    ]).casefold()
    if reference_type == "scholarship" and "scholarship" not in scheme_text:
        message = (
            f"The verified record describes **{scheme.name}** as an education loan service, "
            "not a scholarship. I can’t provide scholarship eligibility criteria from this record."
        )
        if user_lang != "en":
            message = _translate_followup_text(message, user_lang, translation_warnings)
        return message, None, source, pending_q

    query_type = {
        "DOCUMENT_ENQUIRY": "documents",
        "APPLICATION_PROCESS": "application",
        "ELIGIBILITY_ENQUIRY": "eligibility",
        "BENEFITS_ENQUIRY": "benefits",
    }.get(intent)
    if query_type == "benefits":
        answer = f"**{scheme.name}**\n\n{scheme.benefits}\n\nOfficial website: {scheme.official_source_url}"
        if user_lang != "en":
            answer = _translate_followup_text(answer, user_lang, translation_warnings)
        return answer, None, source, pending_q

    answer = _render_scheme_followup(
        _scheme_followup_context(scheme),
        query_type or "eligibility",
        user_lang,
        translation_warnings,
        user_state=user_state,
    )

    eligibility_result = None
    if intent == "ELIGIBILITY_ENQUIRY" and _is_personal_eligibility_question(query):
        eligibility_result = eligibility_engine.evaluate(
            profile,
            scheme.eligibility_rules or {},
        )
        pending_q = _eligibility_pending_question(eligibility_result)
        summary = _eligibility_summary(
            eligibility_result,
            _scheme_followup_context(scheme),
            profile,
            user_lang,
        )
        if pending_q:
            question = _eligibility_question_text(pending_q, user_lang)
            summary = f"{summary} {question}"
        answer = f"**{scheme.name}**\n\n{summary}"
        eligibility_result = _translate_eligibility_result(
            eligibility_result,
            user_lang,
            translation_warnings,
        )

    return answer, eligibility_result, source, pending_q


def _is_school_level_education_query(query: str) -> bool:
    normalized = (query or "").lower().replace("-", " ")
    return any(
        phrase in normalized
        for phrase in (
            "10th student",
            "10th class",
            "10th grade",
            "10th standard",
            "class 10",
            "grade 10",
            "standard 10",
            "class ten",
        )
    )


def _is_verified_school_level_scheme(chunk: Dict[str, Any]) -> bool:
    rules = chunk.get("eligibility_rules")
    statuses = rules.get("education_status") if isinstance(rules, dict) else None
    if isinstance(statuses, str):
        statuses = [statuses]
    if statuses:
        return any(
            any(
                term in str(status).lower().replace("-", "_")
                for term in ("school", "secondary", "pre_matric", "class_10", "grade_10")
            )
            for status in statuses
        )

    evidence = " ".join(
        str(chunk.get(key) or "")
        for key in ("eligibility", "description", "target_beneficiaries")
    ).lower().replace("-", " ")
    return any(
        phrase in evidence
        for phrase in ("pre matric", "class 10", "grade 10", "10th standard", "secondary school", "school students")
    )


def _scheme_source_citation(scheme: Any) -> SourceCitation:
    if isinstance(scheme, dict):
        get_value = scheme.get
        scheme_name = scheme.get("scheme_name") or scheme.get("name") or ""
        source_url = scheme.get("source_url") or scheme.get("official_source_url") or ""
    else:
        get_value = lambda key, default=None: getattr(scheme, key, default)
        scheme_name = getattr(scheme, "scheme_name", None) or getattr(scheme, "name", "")
        source_url = getattr(scheme, "source_url", None) or getattr(scheme, "official_source_url", "")

    verification_status = get_value("verification_status")
    return SourceCitation(
        scheme_name=scheme_name,
        department=get_value("department") or "Government Department",
        source_url=source_url,
        verification_status=verification_status if isinstance(verification_status, str) and verification_status else "unknown",
        last_verified_at=_format_source_verified_at(get_value("last_verified_at"))
    )


def _safe_tts(answer: str, user_lang: str, enabled: bool = False) -> Optional[str]:
    """Skip network TTS for simple dialogue so greetings stay local and fast."""
    if not enabled:
        return None
    try:
        return tts_service.generate_audio_base64(answer, language=user_lang) or None
    except Exception:
        return None


def _reply_language(query: str, ui_lang: str, detected_lang: Optional[str] = None) -> str:
    """
    The selected UI language takes precedence over script detection.
    """
    if ui_lang in translator.SUPPORTED_LANGUAGES:
        return ui_lang
    if detected_lang and detected_lang in translator.SUPPORTED_LANGUAGES:
        return detected_lang
    return "en"


def _translate_followup_text(text: str, user_lang: str, warnings: List[str]) -> str:
    outcome = translator.translate_from_english_with_status(text, user_lang)
    if not outcome.complete:
        translator.add_translation_warning(warnings, user_lang)
    return outcome.text


def _render_scheme_followup(
    scheme: Dict[str, Any],
    query_type: str,
    user_lang: str,
    translation_warnings: Optional[List[str]] = None,
    user_state: Optional[str] = None,
) -> str:
    """
    Renders documents, application steps, or eligibility for a previously discussed scheme
    directly in the citizen's selected language.
    """
    name = scheme.get("scheme_name") or scheme.get("name") or "Government Scheme"
    url = scheme.get("source_url") or scheme.get("official_source_url", "")
    warnings = translation_warnings if translation_warnings is not None else []
    trans_entry = None
    for key, entry in translator.SCHEME_TRANSLATIONS.items():
        if key.lower() in name.lower():
            trans_entry = entry
            break
    if trans_entry and user_lang in trans_entry.get("title", {}):
        name = trans_entry["title"][user_lang]
    elif user_lang != "en":
        name = _translate_followup_text(name, user_lang, warnings)

    if query_type == "documents":
        docs, has_invalid_entries = normalize_document_names(scheme.get("documents"))
        doc_list = []
        for d in docs:
            translated_d = d
            if user_lang != "en":
                translated_d = translator.COMMON_CIVIC_TERMS.get(user_lang, {}).get(d)
                if translated_d is None:
                    translated_d = _translate_followup_text(d, user_lang, warnings)
            doc_list.append(f"- {translated_d}")
        copy = DOCUMENT_FOLLOWUP_TEXT.get(user_lang, DOCUMENT_FOLLOWUP_TEXT["en"])
        body = "\n".join(doc_list) if doc_list else copy["no_list"]
        if doc_list:
            body += "\n\n" + copy["status_note"]
        if has_invalid_entries:
            body += "\n\n" + copy["invalid_entries"]

        response_parts = [
            f"**{copy['heading'].format(scheme_name=name)}**",
            body,
        ]
        if url:
            response_parts.append(copy["source"].format(url=url))
        response_parts.append(copy["followup"])
        return "\n\n".join(response_parts)

    elif query_type == "application":
        steps = scheme.get("application_steps") or ""
        portal_note = ""
        if (
            "ssp karnataka" in steps.casefold()
            and not (
                isinstance(user_state, str)
                and user_state.strip().casefold() == "karnataka"
            )
        ):
            steps = re.sub(
                r"\s+or\s+State\s+Portal\s*\(e\.g\.\s*SSP\s+Karnataka\s*/\s*SSP\s+Post-Matric\)",
                "",
                steps,
                flags=re.IGNORECASE,
            )
            if not isinstance(user_state, str) or not user_state.strip() or user_state.strip().casefold() == "all india":
                portal_note = (
                    "Which state are you studying in? I can then help you find the "
                    "appropriate state-specific application portal."
                )
            else:
                portal_note = (
                    "I couldn't verify the state-specific application portal. Please check "
                    "with the relevant state government department or official scholarship portal."
                )
        steps_translated = (
            trans_entry["how_to_apply"][user_lang]
            if not portal_note and trans_entry and user_lang in trans_entry.get("how_to_apply", {})
            else _translate_followup_text(steps, user_lang, warnings) if steps and user_lang != "en" else steps
        )
        if portal_note and user_lang != "en":
            portal_note = _translate_followup_text(portal_note, user_lang, warnings)
        if portal_note:
            steps_translated = f"{steps_translated}\n\n{portal_note}"
        headers = {
            "en": f"**How to Apply for {name}**:\n\n{steps_translated}\n\nOfficial website: {url}\n\nWould you like me to check the required documents or eligibility criteria?",
            "kn": f"**{name} ಯೋಜನೆಗೆ ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ವಿಧಾನ**:\n\n{steps_translated}\n\nಅಧಿಕೃತ ಜಾಲತಾಣ: {url}\n\nನೀವು ಅಗತ್ಯ ದಾಖಲೆಗಳ ಪಟ್ಟಿ ಅಥವಾ ಅರ್ಹತಾ ಮಾನದಂಡಗಳನ್ನು ಪರಿಶೀಲಿಸಲು ಬಯಸುವಿರಾ?",
            "hi": f"**{name} के लिए आवेदन कैसे करें**:\n\n{steps_translated}\n\nआधिकारिक वेबसाइट: {url}\n\nक्या आप आवश्यक दस्तावेज या पात्रता मानदंड जांचना चाहते हैं?",
            "ta": f"**{name} திட்டத்திற்கு எவ்வாறு விண்ணப்பிப்பது**:\n\n{steps_translated}\n\nஅதிகாரப்பூர்வ இணையதளம்: {url}\n\nதேவையான ஆவணங்கள் அல்லது தகுதி வரம்புகளை சரிபார்க்க விரும்புகிறீர்களா?"
        }
        return headers.get(user_lang, headers["en"])

    elif query_type == "eligibility":
        elig = scheme.get("eligibility", "")
        if trans_entry and user_lang in trans_entry.get("who_can_apply", {}):
            elig = trans_entry["who_can_apply"][user_lang]
        elif elig and user_lang != "en":
            elig = _translate_followup_text(elig, user_lang, warnings)
        headers = {
            "en": f"**Eligibility Criteria for {name}**:\n\n{elig}\n\nOfficial website: {url}\n\nWould you like me to explain the required documents or application steps?",
            "kn": f"**{name} ಯೋಜನೆಗೆ ಅರ್ಹತೆಯ ಮಾನದಂಡಗಳು**:\n\n{elig}\n\nಅಧಿಕೃತ ಜಾಲತಾಣ: {url}\n\nನೀವು ಅಗತ್ಯ ದಾಖಲೆಗಳು ಅಥವಾ ಅರ್ಜಿ ಸಲ್ಲಿಕೆಯ ಹಂತಗಳನ್ನು ತಿಳಿಯಲು ಬಯಸುವಿರಾ?",
            "hi": f"**{name} के लिए पात्रता मानदंड**:\n\n{elig}\n\nआधिकारिक वेबसाइट: {url}\n\nक्या आप आवश्यक दस्तावेज या आवेदन के चरणों को जानना चाहते हैं?",
            "ta": f"**{name} திட்டத்திற்கான தகுதி வரம்புகள்**:\n\n{elig}\n\nஅதிகாரப்பூர்வ இணையதளம்: {url}\n\nதேவையான ஆவணங்கள் அல்லது விண்ணப்ப நடைமுறைகளை தெரிந்து கொள்ள விரும்புகிறீர்களா?"
        }
        return headers.get(user_lang, headers["en"])

    return ""


def _fast_reply(
    req: ChatRequest,
    session_id: str,
    user_lang: str,
    answer: str,
    intent: str,
    detected_pii: Dict[str, int],
    pii_found: bool,
    suggestions: Optional[List[str]] = None,
    pending_q: Optional[str] = None,
    pending_topic: Optional[str] = None,
    pending_flow: Optional[str] = None,
    sources: Optional[List[SourceCitation]] = None,
    translation_warnings: Optional[List[str]] = None,
    retrieval_sufficient: bool = True,
    generation_mode: str = "local_template",
    top_similarity: float = 1.0,
    eligibility_result: Optional[Dict[str, Any]] = None,
    persist_turn: bool = True,
) -> ChatResponse:
    warnings = translation_warnings if translation_warnings is not None else []
    if eligibility_result and eligibility_result.get("status") == "UNKNOWN":
        answer, pending_q = _unknown_eligibility_answer(
            eligibility_result,
            user_lang,
            pending_q,
        )
        if pending_q and not pending_flow:
            pending_flow = "ELIGIBILITY_FLOW"

    if user_lang != "en" and user_lang not in conversational_templates.RESPONSES:
        answer_outcome = translator.translate_from_english_with_status(answer, user_lang)
        answer = answer_outcome.text
        if not answer_outcome.complete:
            translator.add_translation_warning(warnings, user_lang)
        localized_suggestions = []
        for suggestion in suggestions or []:
            suggestion_outcome = translator.translate_from_english_with_status(
                suggestion,
                user_lang,
            )
            localized_suggestions.append(suggestion_outcome.text)
            if not suggestion_outcome.complete:
                translator.add_translation_warning(warnings, user_lang)
        suggestions = localized_suggestions

    session = conversation_manager.get_or_create_session(session_id)
    if pending_topic is not None:
        session["pending_topic"] = pending_topic
    elif pending_q is None:
        session["pending_topic"] = None
    if pending_flow is not None:
        session["pending_flow"] = pending_flow
    elif pending_q is None:
        session["pending_flow"] = None
    if persist_turn:
        conversation_manager.record_turn(
            session_id,
            req.query.strip(),
            answer,
            intent=intent,
            pending_q=pending_q,
            retrieval_sufficient=retrieval_sufficient,
            top_similarity=top_similarity,
            generation_mode=generation_mode,
            language=user_lang,
            eligibility_result=eligibility_result,
        )
    return ChatResponse(
        answer=answer,
        reply=answer,
        language=user_lang,
        original_query=req.query,
        pii_scrubbed=pii_found,
        detected_pii=detected_pii,
        sources=sources or [],
        official_sources=sources or [],
        eligibility_result=eligibility_result,
        retrieval_sufficient=retrieval_sufficient,
        grounded_scheme_used=bool(sources),
        top_similarity=top_similarity,
        audio_base64=_safe_tts(answer, user_lang, enabled=False),
        session_id=session_id,
        followup_suggestions=suggestions or [],
        detected_intent=intent,
        intent=intent.lower() if intent else None,
        generation_mode=generation_mode,
        translation_warnings=warnings
    )


def _extract_city(query: str) -> Optional[str]:
    cities = {
        "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "mysuru": "Mysuru", "mysore": "Mysuru",
        "hubballi": "Hubballi", "hubli": "Hubballi", "mangaluru": "Mangaluru", "chennai": "Chennai",
        "delhi": "Delhi", "mumbai": "Mumbai", "hyderabad": "Hyderabad", "pune": "Pune"
    }
    t = query.lower()
    for key, name in cities.items():
        if key in t:
            return name
    return None


def _translate_eligibility_result(
    eligibility_result: Dict[str, Any],
    user_lang: str,
    translation_warnings: Optional[List[str]] = None
) -> Dict[str, Any]:
    if not eligibility_result or user_lang == "en":
        return eligibility_result

    warnings = translation_warnings if translation_warnings is not None else []

    def translate_criteria(criteria):
        translated = []
        for criterion in criteria:
            outcome = translator.translate_from_english_with_status(str(criterion), user_lang)
            translated.append(outcome.text)
            if not outcome.complete:
                translator.add_translation_warning(warnings, user_lang)
        return translated

    return {
        "status": eligibility_result.get("status"),
        "matched_criteria": translate_criteria(eligibility_result.get("matched_criteria", [])),
        "unmatched_criteria": translate_criteria(eligibility_result.get("unmatched_criteria", [])),
        "missing_criteria": translate_criteria(eligibility_result.get("missing_criteria", []))
    }


def _nearby_centers_answer(centers: List[Dict[str, Any]], user_lang: str) -> str:
    lines = []
    for c in centers[:5]:
        name = c.get("name") or "Civic centre"
        address = c.get("address") or ""
        phone = c.get("contact_phone") or ""
        if phone == "N/A":
            phone = ""
        parts = [name]
        if address:
            parts.append(address)
        if phone:
            parts.append(phone)
        lines.append(" • " + " — ".join(parts))
    header = {
        "en": "Here are nearby civic service centres from our directory:",
        "kn": "ನಮ್ಮ ಡೈರೆಕ್ಟರಿಯಿಂದ ಹತ್ತಿರದ ಸೇವಾ ಕೇಂದ್ರಗಳು:",
        "hi": "हमारी निर्देशिका से नजदीकी सेवा केंद्र:",
        "ta": "எங்கள் பட்டியலிலுள்ள அருகிலுள்ள சேவை மையங்கள்:"
    }.get(user_lang, "Here are nearby civic service centres from our directory:")
    return header + "\n" + "\n".join(lines)

@router.post("/reset")
def reset_chat_session(req: ResetSessionRequest, request: Request, response: Response):
    """Resets the multi-turn conversational session context."""
    client_id = session_client_id(request, response)
    if not conversation_manager.reset_session(req.session_id, client_id=client_id):
        raise HTTPException(status_code=404, detail="Session not found.")
    return {"status": "success", "session_id": req.session_id, "message": "Session reset successfully."}

@router.post("", response_model=ChatResponse)
async def process_chat(req: ChatRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    raw_query = (req.query or req.message or "").strip()
    if not raw_query:
        raise HTTPException(status_code=400, detail="Query string cannot be empty.")
    req.query = raw_query

    ui_lang = req.language if req.language in translator.SUPPORTED_LANGUAGES else "en"
    user_lang = _reply_language(req.query, ui_lang)

    # Step 1: Session Management & Context Retrieval
    client_id = session_client_id(request, response)
    session = conversation_manager.get_or_create_session(
        req.session_id,
        language=ui_lang,
        client_id=client_id,
    )
    session_id = session["session_id"]

    # Step 2: PII Scrubbing
    scrubbed_query, detected_pii = pii_scrubber.scrub(req.query)
    pii_found = any(v > 0 for v in detected_pii.values())

    legacy_farmer_flow = session.get("pending_flow") in {
        "FARMER_AWAITING_STATE",
        "FARMER_AWAITING_LAND",
    }
    if legacy_farmer_flow:
        # Older farmer flows set this automatically; require a fresh explicit statement.
        session["user_profile"].pop("occupation", None)
    if legacy_farmer_flow and intent_recognizer.is_information_seeking(scrubbed_query):
        session["pending_flow"] = None
        session["pending_question"] = None
    elif legacy_farmer_flow and not session.get("pending_question"):
        session["pending_question"] = (
            "ASK_STATE"
            if session.get("pending_flow") == "FARMER_AWAITING_STATE"
            else "ASK_LAND_OWNERSHIP"
        )

    # Merge explicitly provided user profile if any
    if req.user_profile:
        session["user_profile"].update(conversation_manager._sanitize_profile(req.user_profile))

    # Step 3: Extract any citizen details from the current utterance
    ambiguous_income_answer = conversation_manager.income_answer_is_ambiguous(
        scrubbed_query,
        session.get("pending_question"),
    )
    extracted_profile = conversation_manager.update_profile(session_id, scrubbed_query)
    current_profile = session.get("user_profile", {})
    if ambiguous_income_answer:
        clarification = conversational_templates.get_template(
            "eligibility_income_clarification",
            user_lang,
        )
        last_scheme = session.get("last_discussed_scheme") or {}
        return _fast_reply(
            req,
            session_id,
            user_lang,
            clarification,
            "CLARIFY",
            detected_pii,
            pii_found,
            pending_q="ASK_INCOME",
            pending_flow=session.get("pending_flow"),
            sources=[_scheme_source_citation(last_scheme)] if last_scheme else [],
            translation_warnings=[],
        )

    # Step 4: Intent Recognition Layer
    intent, confidence, intent_meta = intent_recognizer.classify_intent(scrubbed_query, context=session)
    explicit_schemes = intent_meta.get("explicit_schemes", [])
    if intent == "WOMEN_WELFARE_ENQUIRY" and not intent_recognizer.is_information_seeking(scrubbed_query):
        intent = "WOMEN_INTRO"
    pending_flow = session.get("pending_flow")
    if (
        pending_flow in {
            "STUDENT_AWAITING_STATE",
            "STUDENT_AWAITING_GOAL",
            "STUDENT_AWAITING_COURSE",
        }
        and extracted_profile
        and intent in {
            "FOLLOW_UP_RESPONSE",
            "PROFILE_UPDATE",
            "WOMEN_WELFARE_ENQUIRY",
        }
        and not intent_recognizer.is_information_seeking(scrubbed_query)
    ):
        intent = "PROFILE_UPDATE"
    student_flow_active = pending_flow in {
        "STUDENT_AWAITING_STATE",
        "STUDENT_AWAITING_GOAL",
        "STUDENT_AWAITING_COURSE",
    }
    if (
        (student_flow_active or session.get("student_search_query"))
        and not _student_context_is_related(
            scrubbed_query,
            intent,
            pending_flow,
            explicit_schemes,
            current_profile,
        )
    ):
        session["student_search_query"] = None
        if student_flow_active:
            session["pending_flow"] = None
            session["pending_question"] = None
        if intent == "FOLLOW_UP_RESPONSE":
            intent, confidence, intent_meta = intent_recognizer.classify_intent(
                scrubbed_query,
            )
            explicit_schemes = intent_meta.get("explicit_schemes", [])

    pending_flow = session.get("pending_flow")
    if pending_flow == "WOMEN_AWAITING_STATE":
        if intent in {"FOLLOW_UP_RESPONSE", "PROFILE_UPDATE"}:
            state = current_profile.get("state")
            if not state:
                return _fast_reply(
                    req,
                    session_id,
                    user_lang,
                    conversational_templates.get_template("women_ask_state", user_lang),
                    "CLARIFY",
                    detected_pii,
                    pii_found,
                    pending_q="ASK_STATE",
                    pending_topic="women_schemes",
                    pending_flow="WOMEN_AWAITING_STATE",
                )
            guided_query = session.get("guided_search_query") or "women schemes"
            scrubbed_query = f"{guided_query} {state}".strip()
            session["guided_search_query"] = None
            session["pending_question"] = None
            session["pending_topic"] = None
            session["pending_flow"] = None
            pending_flow = None
            intent = "WOMEN_WELFARE_ENQUIRY"
        else:
            session["guided_search_query"] = None
            session["pending_question"] = None
            session["pending_topic"] = None
            session["pending_flow"] = None
            pending_flow = None

    if intent == "WOMEN_INTRO":
        intent = "WOMEN_WELFARE_ENQUIRY"
        scrubbed_query = "women schemes"

    if (
        intent == "WOMEN_WELFARE_ENQUIRY"
        and not explicit_schemes
        and not current_profile.get("state")
    ):
        session["guided_search_query"] = scrubbed_query or "women schemes"
        return _fast_reply(
            req,
            session_id,
            user_lang,
            conversational_templates.get_template("women_ask_state", user_lang),
            "CLARIFY",
            detected_pii,
            pii_found,
            pending_q="ASK_STATE",
            pending_topic="women_schemes",
            pending_flow="WOMEN_AWAITING_STATE",
        )

    if intent == "GENERAL_CHAT":
        conversation_manager.clear_active_topic(session_id)
        pending_flow = None
    elif session.get("last_discussed_scheme") and intent in {
        "SCHEME_ENQUIRY",
        "SCHOLARSHIP_ENQUIRY",
        "STUDENT_INTRO",
        "FARMER_INTRO",
        "WOMEN_INTRO",
        "WOMEN_WELFARE_ENQUIRY",
        "HEALTH_SCHEME_ENQUIRY",
    }:
        current_scheme_name = (
            session["last_discussed_scheme"].get("scheme_name") or ""
        ).casefold()
        if not current_scheme_name or not any(
            canonical.casefold() in current_scheme_name
            for canonical in explicit_schemes
        ):
            conversation_manager.clear_active_topic(session_id)
            pending_flow = None

    max_schemes = (
        len(explicit_schemes)
        if explicit_schemes and intent not in {"ALTERNATIVE_SCHEMES", "COMPARE_SCHEMES"}
        else 4
    )
    detected_lang = intent_meta.get("greeting_lang") or intent_meta.get("gratitude_lang")
    user_lang = _reply_language(req.query, ui_lang, detected_lang=detected_lang)
    translation_warnings: List[str] = []

    # =========================================================================
    # FAST DETERMINISTIC HANDLERS: Common Dialogue, Greetings, Farewells, Gratitude
    # (Zero external LLM / Translation network calls needed)
    # =========================================================================

    if intent == "GREETING":
        return _fast_reply(
            req, session_id, user_lang,
            conversational_templates.get_template("greeting", user_lang),
            "GREETING", detected_pii, pii_found,
            conversational_templates.get_followup_suggestions("greeting", user_lang)
        )

    elif intent == "FAREWELL":
        return _fast_reply(
            req, session_id, user_lang,
            conversational_templates.get_template("farewell", user_lang),
            "FAREWELL", detected_pii, pii_found
        )

    elif intent == "GRATITUDE":
        return _fast_reply(
            req, session_id, user_lang,
            conversational_templates.get_template("gratitude", user_lang),
            "GRATITUDE", detected_pii, pii_found,
            conversational_templates.get_followup_suggestions("greeting", user_lang)
        )

    elif intent == "CAPABILITIES_HELP":
        return _fast_reply(
            req, session_id, user_lang,
            conversational_templates.get_template("capabilities", user_lang),
            "CAPABILITIES_HELP", detected_pii, pii_found,
            conversational_templates.get_followup_suggestions("greeting", user_lang)
        )

    elif intent == "GENERAL_HELP":
        return _fast_reply(
            req, session_id, user_lang,
            conversational_templates.get_template("general_help", user_lang),
            "GENERAL_HELP", detected_pii, pii_found,
            conversational_templates.get_followup_suggestions("greeting", user_lang)
        )

    elif intent == "RESET":
        if not conversation_manager.reset_session(session_id, client_id=client_id):
            raise HTTPException(status_code=404, detail="Session not found.")
        return _fast_reply(
            req, session_id, user_lang,
            conversational_templates.get_template("reset", user_lang),
            "RESET", detected_pii, pii_found,
            conversational_templates.get_followup_suggestions("greeting", user_lang),
            persist_turn=False,
        )

    # =========================================================================
    # LANGUAGE SWITCH REQUEST (e.g. "Explain in Kannada", "ಕನ್ನಡದಲ್ಲಿ ತಿಳಿಸಿ")
    # =========================================================================
    elif intent == "LANGUAGE_SWITCH":
        target_lang = intent_meta.get("target_lang") or user_lang
        session["language"] = target_lang
        user_lang = target_lang

        last_scheme = session.get("last_discussed_scheme")
        if last_scheme:
            # Re-render previously discussed scheme in requested language
            formatted = _render_scheme_followup(
                last_scheme,
                "application" if "apply" in scrubbed_query.lower() else ("documents" if "document" in scrubbed_query.lower() else "eligibility"),
                user_lang,
                translation_warnings,
                user_state=current_profile.get("state"),
            )
            if not formatted:
                outcome = translator.translate_from_english_with_status(
                    f"**{last_scheme.get('scheme_name')} – {last_scheme.get('category')}**\n\n"
                    f"**What is it?**\n{last_scheme.get('description')}\n\n"
                    f"**Who can apply?**\n{last_scheme.get('eligibility')}\n\n"
                    f"**Official website:** {last_scheme.get('source_url')}",
                    target_lang
                )
                formatted = outcome.text
                if not outcome.complete:
                    translator.add_translation_warning(translation_warnings, user_lang)
            source_cite = [_scheme_source_citation(last_scheme)]
            return _fast_reply(
                req, session_id, user_lang, formatted, "LANGUAGE_SWITCH", detected_pii, pii_found,
                conversational_templates.get_followup_suggestions("scheme_general", user_lang),
                sources=source_cite,
                translation_warnings=translation_warnings
            )
        else:
            confirms = {
                "kn": "ಖಂಡಿತ! ನಾನು ಇನ್ನು ಮುಂದೆ ಕನ್ನಡದಲ್ಲಿ ಮಾಹಿತಿಯನ್ನು ಒದಗಿಸುತ್ತೇನೆ. ನಾನು ನಿಮಗೆ ಇಂದು ಹೇಗೆ ಸಹಾಯ ಮಾಡಲಿ?",
                "hi": "अवश्य! मैं अब आपको हिंदी में जानकारी प्रदान करूँगा। मैं आज आपकी क्या सहायता कर सकता हूँ?",
                "ta": "நிச்சயமாக! இனி நான் தமிழில் பதிலளிப்பேன். இன்று உங்களுக்கு என்ன உதவி தேவை?",
                "en": "Certainly! I will provide information in English. How can I help you today?"
            }
            return _fast_reply(
                req, session_id, user_lang,
                confirms.get(target_lang, confirms["en"]),
                "LANGUAGE_SWITCH", detected_pii, pii_found,
                conversational_templates.get_followup_suggestions("greeting", user_lang)
            )

    if intent == "GENERAL_CHAT":
        session["pending_question"] = None
        session["pending_topic"] = None
        session["pending_flow"] = None
        general_answer = llm_engine.generate_general_response(
            query=scrubbed_query,
            conversation_history=session.get("history", []),
            target_language=user_lang,
        )
        generation_mode = llm_engine.describe_status().get("mode", "general")
        if not general_answer:
            general_answer = conversational_templates.get_template(
                "general_chat_unavailable",
                user_lang,
            )
            generation_mode = "general_unavailable"
        return _fast_reply(
            req,
            session_id,
            user_lang,
            general_answer,
            "GENERAL_CHAT",
            detected_pii,
            pii_found,
            retrieval_sufficient=False,
            generation_mode=generation_mode,
            top_similarity=0.0,
        )

    # =========================================================================
    # MULTI-TURN CONVERSATION CONTEXT: Resolve named schemes and benefits first
    # =========================================================================
    followup_intents = {
        "DOCUMENT_ENQUIRY",
        "APPLICATION_PROCESS",
        "ELIGIBILITY_ENQUIRY",
        "BENEFITS_ENQUIRY",
    }
    followup_has_reference = False
    if intent in followup_intents:
        candidates, followup_has_reference, reference_type = _resolve_followup_schemes(
            scrubbed_query,
            db,
        )
        if len(candidates) > 1:
            names = ", ".join(scheme.name for scheme in candidates[:4])
            clarification = (
                f"I found more than one verified scheme matching that reference: {names}. "
                "Which scheme would you like me to check?"
            )
            if user_lang != "en":
                clarification = _translate_followup_text(
                    clarification,
                    user_lang,
                    translation_warnings,
                )
            return _fast_reply(
                req,
                session_id,
                user_lang,
                clarification,
                "CLARIFY",
                detected_pii,
                pii_found,
                sources=[_scheme_source_citation(scheme) for scheme in candidates[:4]],
                translation_warnings=translation_warnings,
            )
        if len(candidates) == 1:
            answer, eligibility_result, sources, pending_q = _build_resolved_followup(
                candidates[0],
                db,
                scrubbed_query,
                intent,
                reference_type,
                current_profile,
                user_lang,
                translation_warnings,
                current_profile.get("state"),
            )
            return _fast_reply(
                req,
                session_id,
                user_lang,
                answer,
                intent,
                detected_pii,
                pii_found,
                conversational_templates.get_followup_suggestions("scheme_general", user_lang),
                pending_q=pending_q,
                pending_flow="ELIGIBILITY_FLOW" if pending_q else None,
                sources=sources,
                translation_warnings=translation_warnings,
                eligibility_result=eligibility_result,
            )

    # =========================================================================
    # MULTI-TURN CONVERSATION CONTEXT: Follow-up Questions on Discussed Scheme
    # =========================================================================
    last_scheme = None if followup_has_reference else session.get("last_discussed_scheme")
    if last_scheme:
        if intent == "DOCUMENT_ENQUIRY":
            answer = _render_scheme_followup(
                last_scheme,
                "documents",
                user_lang,
                translation_warnings,
                user_state=current_profile.get("state"),
            )
            source_cite = [_scheme_source_citation(last_scheme)]
            return _fast_reply(
                req, session_id, user_lang, answer, "DOCUMENT_ENQUIRY", detected_pii, pii_found,
                conversational_templates.get_followup_suggestions("scheme_general", user_lang),
                sources=source_cite,
                translation_warnings=translation_warnings
            )
        elif intent == "APPLICATION_PROCESS":
            answer = _render_scheme_followup(
                last_scheme,
                "application",
                user_lang,
                translation_warnings,
                user_state=current_profile.get("state"),
            )
            source_cite = [_scheme_source_citation(last_scheme)]
            return _fast_reply(
                req, session_id, user_lang, answer, "APPLICATION_PROCESS", detected_pii, pii_found,
                conversational_templates.get_followup_suggestions("scheme_general", user_lang),
                sources=source_cite,
                translation_warnings=translation_warnings
            )
        elif intent == "ELIGIBILITY_ENQUIRY":
            answer = _render_scheme_followup(
                last_scheme,
                "eligibility",
                user_lang,
                translation_warnings,
                user_state=current_profile.get("state"),
            )
            eligibility_result = None
            pending_q = None
            if _is_personal_eligibility_question(scrubbed_query):
                eligibility_result = eligibility_engine.evaluate(
                    current_profile,
                    last_scheme.get("eligibility_rules") or {},
                )
                pending_q = _eligibility_pending_question(eligibility_result)
                summary = _eligibility_summary(
                    eligibility_result,
                    last_scheme,
                    current_profile,
                    user_lang,
                )
                if pending_q:
                    summary = (
                        f"{summary} "
                        f"{_eligibility_question_text(pending_q, user_lang)}"
                    )
                answer = (
                    f"**{last_scheme.get('scheme_name') or 'Government Scheme'}**\n\n"
                    f"{summary}"
                )
                eligibility_result = _translate_eligibility_result(
                    eligibility_result,
                    user_lang,
                    translation_warnings,
                )
            source_cite = [_scheme_source_citation(last_scheme)]
            return _fast_reply(
                req, session_id, user_lang, answer, "ELIGIBILITY_ENQUIRY", detected_pii, pii_found,
                conversational_templates.get_followup_suggestions("scheme_general", user_lang),
                pending_q=pending_q,
                pending_flow="ELIGIBILITY_FLOW" if pending_q else None,
                sources=source_cite,
                translation_warnings=translation_warnings,
                eligibility_result=eligibility_result,
            )

    # =========================================================================
    # PERSONA CONVERSATIONAL FLOWS (Women, Student, Farmer, Clarification)
    # =========================================================================
    pending_flow = session.get("pending_flow")

    # -------------------------------------------------------------------------
    # Flow A: Women Welfare & Gruha Lakshmi Conversational Flow
    # -------------------------------------------------------------------------
    if (
        intent == "WOMEN_WELFARE_ENQUIRY"
        and not pending_flow
        and "Gruha Lakshmi" in explicit_schemes
        and current_profile.get("state") == "Karnataka"
    ):
        s_gruha = db.query(Scheme).filter(
            Scheme.name.ilike("%Gruha Lakshmi%"),
            Scheme.active_status.is_(True),
            Scheme.verification_status == "approved",
        ).first()
        if s_gruha:
            conversation_manager.set_discussed_scheme(session_id, {
                "scheme_id": s_gruha.id,
                "scheme_name": s_gruha.name,
                "department": s_gruha.department,
                "category": s_gruha.category,
                "description": s_gruha.description,
                "eligibility": s_gruha.eligibility,
                "eligibility_rules": s_gruha.eligibility_rules,
                "benefits": s_gruha.benefits,
                "documents": s_gruha.documents,
                "application_steps": s_gruha.application_steps,
                "source_url": s_gruha.official_source_url,
                "verification_status": s_gruha.verification_status,
                "last_verified_at": _format_source_verified_at(s_gruha.last_verified_at)
            })
            source_cite = [_scheme_source_citation(s_gruha)]
            return _fast_reply(
                req, session_id, user_lang,
                conversational_templates.get_template("women_intro", user_lang),
                "WOMEN_WELFARE_ENQUIRY", detected_pii, pii_found,
                conversational_templates.get_followup_suggestions("women_intro", user_lang),
                pending_q="CONFIRM_GRUHA_LAKSHMI", pending_flow="WOMEN_FLOW", pending_topic="Gruha Lakshmi",
                sources=source_cite
            )

    if pending_flow == "WOMEN_FLOW":
        if current_profile.get("state") != "Karnataka":
            session["pending_question"] = None
            session["pending_flow"] = None
            session["pending_topic"] = None
            pending_flow = None

    if pending_flow == "WOMEN_FLOW":
        s_gruha = db.query(Scheme).filter(
            Scheme.name.ilike("%Gruha Lakshmi%"),
            Scheme.active_status.is_(True),
            Scheme.verification_status == "approved",
        ).first()
        if not s_gruha:
            return _fast_reply(
                req,
                session_id,
                user_lang,
                conversational_templates.get_template("abstain_unverified", user_lang),
                "UNSUPPORTED",
                detected_pii,
                pii_found,
            )
        source_cite = [_scheme_source_citation(s_gruha)]

        # Step 1: User confirmed interest ("ಹೌದು", "yes", "tell me more")
        if session.get("pending_question") == "CONFIRM_GRUHA_LAKSHMI" and (
            intent == "AFFIRMATIVE" or intent == "FOLLOW_UP_RESPONSE" or any(w in scrubbed_query.lower() for w in ["yes", "ಹೌದು", "sari", "tell", "more", "ok", "haan", "aam"])
        ):
            benefit_summary = (
                f"**{s_gruha.name}**\n\n{s_gruha.benefits}\n\n"
                "Would you like me to check the eligibility rules?"
            ) if s_gruha else conversational_templates.get_template(
                "abstain_unverified",
                user_lang,
            )
            if user_lang != "en" and s_gruha:
                benefit_summary = _translate_followup_text(
                    benefit_summary,
                    user_lang,
                    translation_warnings,
                )
            return _fast_reply(
                req, session_id, user_lang,
                benefit_summary,
                "FOLLOW_UP_RESPONSE", detected_pii, pii_found,
                conversational_templates.get_followup_suggestions("women_intro", user_lang),
                pending_q="ASK_ELIGIBILITY_OR_PROCESS", pending_flow="WOMEN_FLOW", pending_topic="Gruha Lakshmi",
                sources=source_cite
            )

        # Step 2: User asks "ನಾನು ಇದಕ್ಕೆ ಅರ್ಹಳೇ?" or "Who can apply?" or confirms yes to eligibility
        if (session.get("pending_question") in ["CONFIRM_GRUHA_LAKSHMI", "ASK_ELIGIBILITY_OR_PROCESS"] and
            (intent in ["ELIGIBILITY_ENQUIRY", "AFFIRMATIVE", "FOLLOW_UP_RESPONSE"] or any(w in scrubbed_query for w in ["ಅರ್ಹ", "eligible", "qualify", "ಹೌದು", "yes"]))):
            if current_profile.get("must_be_head_of_family") is None and current_profile.get("is_head_of_family") is None:
                return _fast_reply(
                    req, session_id, user_lang,
                    conversational_templates.get_template("women_ask_head_of_family", user_lang),
                    "CLARIFY", detected_pii, pii_found,
                    ["Yes, Head of Family", "No, not head"],
                    pending_q="ASK_HEAD_OF_FAMILY", pending_flow="WOMEN_FLOW", pending_topic="Gruha Lakshmi",
                    sources=source_cite
                )

        # Step 3: User answers ASK_HEAD_OF_FAMILY
        if session.get("pending_question") == "ASK_HEAD_OF_FAMILY":
            if intent == "AFFIRMATIVE" or current_profile.get("must_be_head_of_family") is True:
                session["user_profile"]["must_be_head_of_family"] = True
                session["user_profile"]["is_head_of_family"] = True
                if current_profile.get("is_taxpayer") is None:
                    return _fast_reply(
                        req, session_id, user_lang,
                        conversational_templates.get_template("women_ask_taxpayer", user_lang),
                        "CLARIFY", detected_pii, pii_found,
                        ["No, we don't pay tax", "Yes, taxpayer"],
                        pending_q="ASK_TAXPAYER", pending_flow="WOMEN_FLOW", pending_topic="Gruha Lakshmi",
                        sources=source_cite
                    )
            elif intent == "NEGATIVE" or current_profile.get("must_be_head_of_family") is False:
                session["user_profile"]["must_be_head_of_family"] = False
                session["user_profile"]["is_head_of_family"] = False
                eligibility_result = eligibility_engine.evaluate(
                    current_profile,
                    (s_gruha.eligibility_rules or {}) if s_gruha else {},
                )
                pending_q = _eligibility_pending_question(eligibility_result)
                not_head_ans = _eligibility_summary(
                    eligibility_result,
                    _scheme_followup_context(s_gruha) if s_gruha else {},
                    current_profile,
                    user_lang,
                )
                if pending_q:
                    not_head_ans = (
                        f"{not_head_ans} "
                        f"{_eligibility_question_text(pending_q, user_lang)}"
                    )
                return _fast_reply(
                    req, session_id, user_lang, not_head_ans, "ELIGIBILITY_ENQUIRY", detected_pii, pii_found,
                    conversational_templates.get_followup_suggestions("eligibility", user_lang),
                    pending_q=pending_q,
                    pending_flow="ELIGIBILITY_FLOW" if pending_q else None,
                    sources=source_cite,
                    eligibility_result=_translate_eligibility_result(
                        eligibility_result,
                        user_lang,
                        translation_warnings,
                    ),
                )

        # Step 4: User answers ASK_TAXPAYER
        if session.get("pending_question") == "ASK_TAXPAYER":
            eligibility_result = eligibility_engine.evaluate(
                current_profile,
                (s_gruha.eligibility_rules or {}) if s_gruha else {},
            )
            pending_q = _eligibility_pending_question(eligibility_result)
            eligibility_answer = _eligibility_summary(
                eligibility_result,
                _scheme_followup_context(s_gruha) if s_gruha else {},
                current_profile,
                user_lang,
            )
            if pending_q:
                eligibility_answer = (
                    f"{eligibility_answer} "
                    f"{_eligibility_question_text(pending_q, user_lang)}"
                )
            return _fast_reply(
                req,
                session_id,
                user_lang,
                eligibility_answer,
                "ELIGIBILITY_ENQUIRY",
                detected_pii,
                pii_found,
                conversational_templates.get_followup_suggestions("eligibility", user_lang),
                pending_q=pending_q,
                pending_flow="ELIGIBILITY_FLOW" if pending_q else None,
                sources=source_cite,
                eligibility_result=_translate_eligibility_result(
                    eligibility_result,
                    user_lang,
                    translation_warnings,
                ),
            )

    if (
        pending_flow in {"FARMER_AWAITING_STATE", "FARMER_AWAITING_LAND"}
        and intent in {
            "FOLLOW_UP_RESPONSE",
            "PROFILE_UPDATE",
            "AFFIRMATIVE",
            "NEGATIVE",
        }
    ):
        session["pending_flow"] = None
        session["pending_question"] = None
        pending_flow = None
        legacy_farmer_scheme = db.query(Scheme).filter(
            Scheme.name.ilike("%PM-KISAN%"),
            Scheme.active_status.is_(True),
            Scheme.verification_status == "approved",
        ).first()
        if not legacy_farmer_scheme:
            return _fast_reply(
                req,
                session_id,
                user_lang,
                conversational_templates.get_template("abstain_unverified", user_lang),
                "UNSUPPORTED",
                detected_pii,
                pii_found,
            )

        legacy_scheme_context = _scheme_followup_context(legacy_farmer_scheme)
        conversation_manager.set_discussed_scheme(
            session_id,
            legacy_scheme_context,
        )
        eligibility_result = eligibility_engine.evaluate(
            current_profile,
            legacy_farmer_scheme.eligibility_rules or {},
        )
        pending_q = _eligibility_pending_question(eligibility_result)
        answer = _eligibility_summary(
            eligibility_result,
            legacy_scheme_context,
            current_profile,
            user_lang,
        )
        if pending_q:
            answer = f"{answer} {_eligibility_question_text(pending_q, user_lang)}"
        return _fast_reply(
            req,
            session_id,
            user_lang,
            answer,
            "ELIGIBILITY_ENQUIRY",
            detected_pii,
            pii_found,
            conversational_templates.get_followup_suggestions("eligibility", user_lang),
            pending_q=pending_q,
            pending_flow="ELIGIBILITY_FLOW" if pending_q else None,
            sources=[_scheme_source_citation(legacy_farmer_scheme)],
            translation_warnings=translation_warnings,
            eligibility_result=_translate_eligibility_result(
                eligibility_result,
                user_lang,
                translation_warnings,
            ),
        )
    elif pending_flow in {"FARMER_AWAITING_STATE", "FARMER_AWAITING_LAND"}:
        session["pending_flow"] = None
        session["pending_question"] = None
        pending_flow = None

    if (
        intent == "FARMER_INTRO"
        and not intent_recognizer.is_information_seeking(scrubbed_query)
    ):
        return _fast_reply(
            req,
            session_id,
            user_lang,
            conversational_templates.get_template("farmer_intro", user_lang),
            "FARMER_INTRO",
            detected_pii,
            pii_found,
            conversational_templates.get_followup_suggestions("farmer_intro", user_lang),
        )

    if intent == "FARMER_INTRO":
        intent = "SCHEME_ENQUIRY"

    student_query_for_rag = None

    student_assistance_request = (
        intent == "SCHOLARSHIP_ENQUIRY"
        or (
            intent == "STUDENT_INTRO"
            and intent_meta.get("student_assistance")
        )
    )

    if pending_flow == "STUDENT_AWAITING_COURSE":
        has_education_context = any(
            current_profile.get(key)
            for key in ("education_status", "education_level", "course")
        )
        if not has_education_context:
            return _fast_reply(
                req,
                session_id,
                user_lang,
                conversational_templates.get_template("student_ask_course", user_lang),
                "CLARIFY",
                detected_pii,
                pii_found,
                conversational_templates.get_followup_suggestions(
                    "student_ask_course",
                    user_lang,
                ),
                pending_q="ASK_EDUCATION",
                pending_flow="STUDENT_AWAITING_COURSE",
            )

        session["pending_question"] = None
        session["pending_flow"] = None
        session["pending_topic"] = None
        pending_flow = None

        if not current_profile.get("state"):
            stored_query = session.get("student_search_query") or ""
            if scrubbed_query and scrubbed_query not in stored_query:
                session["student_search_query"] = (
                    f"{stored_query} {scrubbed_query}".strip()
                )
            return _fast_reply(
                req,
                session_id,
                user_lang,
                conversational_templates.get_template("student_ask_state", user_lang),
                "CLARIFY",
                detected_pii,
                pii_found,
                conversational_templates.get_followup_suggestions(
                    "student_intro",
                    user_lang,
                ),
                pending_q="ASK_STATE",
                pending_flow="STUDENT_AWAITING_STATE",
            )

        intent = (
            "SCHOLARSHIP_ENQUIRY"
            if current_profile.get("education_goal") == "scholarship"
            else "SCHEME_ENQUIRY"
        )

    # Student Flow Step 1: Gather the study level before searching for assistance.
    if student_assistance_request and not pending_flow:
        if re.search(
            r"\b(?:i am|i'm)\s+(?:a\s+)?student\b|\bstudying\s+(?:in|at)\b",
            scrubbed_query.casefold(),
        ):
            session["user_profile"]["occupation"] = "student"
        session["student_search_query"] = scrubbed_query
        lower_student_query = scrubbed_query.casefold()
        session["user_profile"]["education_goal"] = (
            "education_loan"
            if "loan" in lower_student_query
            else "scholarship"
            if any(
                word in lower_student_query
                for word in ("scholarship", "fellowship", "stipend")
            )
            else "education_assistance"
        )

        has_education_context = any(
            current_profile.get(key)
            for key in ("education_status", "education_level", "course")
        )
        if not has_education_context:
            return _fast_reply(
                req,
                session_id,
                user_lang,
                conversational_templates.get_template("student_ask_course", user_lang),
                "CLARIFY",
                detected_pii,
                pii_found,
                conversational_templates.get_followup_suggestions(
                    "student_ask_course",
                    user_lang,
                ),
                pending_q="ASK_EDUCATION",
                pending_flow="STUDENT_AWAITING_COURSE",
            )

        if not current_profile.get("state"):
            return _fast_reply(
                req,
                session_id,
                user_lang,
                conversational_templates.get_template("student_ask_state", user_lang),
                "CLARIFY",
                detected_pii,
                pii_found,
                conversational_templates.get_followup_suggestions("student_intro", user_lang),
                pending_q="ASK_STATE",
                pending_flow="STUDENT_AWAITING_STATE",
            )
    elif intent == "STUDENT_INTRO" and not pending_flow:
        session["user_profile"]["occupation"] = "student"
        return _fast_reply(
            req,
            session_id,
            user_lang,
            conversational_templates.get_template("student_intro", user_lang),
            "STUDENT_INTRO",
            detected_pii,
            pii_found,
            conversational_templates.get_followup_suggestions("student_intro", user_lang),
            pending_q="ASK_EDUCATION_GOAL",
            pending_flow="STUDENT_AWAITING_GOAL",
        )

    # Student Flow Step 2: Preserve the citizen's requested type of assistance.
    if (
        pending_flow == "STUDENT_AWAITING_GOAL"
        or intent == "SCHOLARSHIP_ENQUIRY"
    ) and not current_profile.get("state"):
        if any(
            word in scrubbed_query.casefold()
            for word in [
                "scholarship", "fellowship", "stipend", "loan",
                "financial assistance", "financial aid", "education funding",
                "ಶಿಷ್ಯವೇತನ", "ವಿದ್ಯಾರ್ಥಿವೇತನ", "ಸ್ಕಾಲರ್‌ಶಿಪ್",
                "छात्रवृत्ति", "स्कॉलरशिप", "கல்வி உதவித்தொகை",
            ]
        ):
            previous_search = session.get("student_search_query")
            session["student_search_query"] = " ".join(
                part for part in (previous_search, scrubbed_query) if part
            )
            session["user_profile"]["education_goal"] = (
                "education_loan"
                if "loan" in scrubbed_query.casefold()
                else "scholarship"
                if "scholarship" in scrubbed_query.casefold()
                or "fellowship" in scrubbed_query.casefold()
                else "education_assistance"
            )
            has_education_context = any(
                current_profile.get(key)
                for key in ("education_status", "education_level", "course")
            )
            if not has_education_context:
                return _fast_reply(
                    req,
                    session_id,
                    user_lang,
                    conversational_templates.get_template("student_ask_course", user_lang),
                    "CLARIFY",
                    detected_pii,
                    pii_found,
                    conversational_templates.get_followup_suggestions(
                        "student_ask_course",
                        user_lang,
                    ),
                    pending_q="ASK_EDUCATION",
                    pending_flow="STUDENT_AWAITING_COURSE",
                )
            return _fast_reply(
                req,
                session_id,
                user_lang,
                conversational_templates.get_template("student_ask_state", user_lang),
                "CLARIFY",
                detected_pii,
                pii_found,
                conversational_templates.get_followup_suggestions("student_intro", user_lang),
                pending_q="ASK_STATE",
                pending_flow="STUDENT_AWAITING_STATE",
            )

    if pending_flow == "STUDENT_AWAITING_GOAL":
        return _fast_reply(
            req,
            session_id,
            user_lang,
            conversational_templates.get_template("student_intro", user_lang),
            "STUDENT_INTRO",
            detected_pii,
            pii_found,
            conversational_templates.get_followup_suggestions("student_intro", user_lang),
            pending_q="ASK_EDUCATION_GOAL",
            pending_flow="STUDENT_AWAITING_GOAL",
        )

    # Student Flow Step 3: Use the actual request and explicit profile; never default a state.
    if pending_flow == "STUDENT_AWAITING_STATE":
        st = current_profile.get("state")
        if not st:
            return _fast_reply(
                req,
                session_id,
                user_lang,
                conversational_templates.get_template("student_ask_state", user_lang),
                "CLARIFY",
                detected_pii,
                pii_found,
                conversational_templates.get_followup_suggestions("student_intro", user_lang),
                pending_q="ASK_STATE",
                pending_flow="STUDENT_AWAITING_STATE",
            )

        intro_prefix = conversational_templates.get_template(
            "checking_state_schemes",
            user_lang,
        ).format(state=st)
        student_query = session.get("student_search_query") or scrubbed_query
        student_query_lang = (
            intent_recognizer.detect_script_language(student_query) or user_lang
        )
        student_query_en = translator.translate_to_english(
            student_query,
            source_lang=student_query_lang,
        )
        student_query_for_rag = f"{student_query_en} {st}".strip()
        session["pending_flow"] = None
        session["pending_question"] = None

        rag_res = rag_pipeline.retrieve(
            query=student_query_for_rag,
            db=db,
            category="Education",
            threshold=CHAT_RETRIEVAL_THRESHOLD,
            user_profile=current_profile,
            max_schemes=max_schemes,
        )
        _log_retrieval_result(rag_res, CHAT_RETRIEVAL_THRESHOLD)
        if rag_res.get("chunks"):
            state_safe_chunks = [
                _sanitize_state_specific_chunk(chunk, st)
                for chunk in rag_res["chunks"]
            ]
            top_chunk = state_safe_chunks[0]
            s_obj = db.query(Scheme).filter(Scheme.id == top_chunk["scheme_id"]).first()
            if s_obj:
                scheme_context = _scheme_followup_context(s_obj)
                conversation_manager.set_discussed_scheme(session_id, scheme_context)
                eligibility_result = eligibility_engine.evaluate(
                    current_profile,
                    s_obj.eligibility_rules or {},
                )
            else:
                conversation_manager.set_discussed_scheme(
                    session_id,
                    top_chunk,
                )
                eligibility_result = eligibility_engine.evaluate(
                    current_profile,
                    top_chunk.get("eligibility_rules") or {},
                )
            pending_q = _eligibility_pending_question(eligibility_result)
            session["student_search_query"] = None
            answer_body = llm_engine.generate_response(
                query=student_query_en,
                retrieved_context=state_safe_chunks,
                eligibility_result=eligibility_result,
                target_language=user_lang,
                translation_warnings=translation_warnings,
            )
            final_ans = intro_prefix + "\n\n" + answer_body
            source_cite = [_scheme_source_citation(top_chunk)]
            eligibility_result = _translate_eligibility_result(
                eligibility_result,
                user_lang,
                translation_warnings,
            )
            return _fast_reply(
                req,
                session_id,
                user_lang,
                final_ans,
                "SCHEME_ENQUIRY",
                detected_pii,
                pii_found,
                conversational_templates.get_followup_suggestions("scheme_education", user_lang),
                sources=source_cite,
                translation_warnings=translation_warnings,
                top_similarity=rag_res.get("top_similarity", 0.0),
                pending_q=pending_q,
                pending_flow="ELIGIBILITY_FLOW" if pending_q else None,
                eligibility_result=eligibility_result,
            )


    elif intent == "STATUS_ENQUIRY":
        return _fast_reply(
            req, session_id, user_lang,
            conversational_templates.get_template("status_guidance", user_lang),
            "STATUS_ENQUIRY", detected_pii, pii_found,
            ["PM-KISAN Status", "Ayushman Card Status", "Gruha Lakshmi Status", "National Scholarship Status"]
        )

    elif intent == "UNSUPPORTED":
        return _fast_reply(
            req, session_id, user_lang,
            conversational_templates.get_template("abstain_unverified", user_lang),
            "UNSUPPORTED", detected_pii, pii_found,
            conversational_templates.get_followup_suggestions("greeting", user_lang)
        )

    elif intent == "UNCLEAR":
        return _fast_reply(
            req, session_id, user_lang,
            conversational_templates.get_template("unclear", user_lang),
            "UNCLEAR", detected_pii, pii_found,
            conversational_templates.get_followup_suggestions("greeting", user_lang)
        )

    elif intent == "NEARBY_SERVICE" or session.get("pending_topic") == "nearby":
        city = _extract_city(scrubbed_query) or current_profile.get("city")
        state = current_profile.get("state")
        if not city and not state:
            ask = conversational_templates.get_template("followup_state", user_lang)
            return _fast_reply(
                req, session_id, user_lang, ask, "NEARBY_SERVICE", detected_pii, pii_found,
                ["Bengaluru", "Mysuru", "Chennai", "Delhi"], pending_q="ASK_STATE", pending_topic="nearby"
            )
        centers = location_service.find_centers(db=db, city=city, state=state)
        if not centers:
            return _fast_reply(
                req, session_id, user_lang,
                conversational_templates.get_template("abstain_unverified", user_lang),
                "NEARBY_SERVICE", detected_pii, pii_found, pending_topic=""
            )
        return _fast_reply(
            req, session_id, user_lang, _nearby_centers_answer(centers, user_lang),
            "NEARBY_SERVICE", detected_pii, pii_found, pending_topic=""
        )

    if (
        session.get("pending_flow") == "ELIGIBILITY_FLOW"
        and session.get("last_discussed_scheme")
        and intent in {
            "FOLLOW_UP_RESPONSE",
            "PROFILE_UPDATE",
            "AFFIRMATIVE",
            "NEGATIVE",
        }
    ):
        active_scheme = session["last_discussed_scheme"]
        eligibility_result = eligibility_engine.evaluate(
            current_profile,
            active_scheme.get("eligibility_rules") or {},
        )
        pending_q = _eligibility_pending_question(eligibility_result)
        summary = _eligibility_summary(
            eligibility_result,
            active_scheme,
            current_profile,
            user_lang,
        )
        if pending_q:
            summary = (
                f"{summary} "
                f"{_eligibility_question_text(pending_q, user_lang)}"
            )
        return _fast_reply(
            req,
            session_id,
            user_lang,
            summary,
            "ELIGIBILITY_ENQUIRY",
            detected_pii,
            pii_found,
            conversational_templates.get_followup_suggestions("eligibility", user_lang),
            pending_q=pending_q,
            pending_flow="ELIGIBILITY_FLOW" if pending_q else None,
            sources=[_scheme_source_citation(active_scheme)],
            eligibility_result=_translate_eligibility_result(
                eligibility_result,
                user_lang,
                translation_warnings,
            ),
        )

    if intent == "PROFILE_UPDATE":
        return _fast_reply(
            req,
            session_id,
            user_lang,
            conversational_templates.get_template("profile_update_ack", user_lang),
            "PROFILE_UPDATE",
            detected_pii,
            pii_found,
            conversational_templates.get_followup_suggestions("greeting", user_lang),
        )

    if intent == "ALTERNATIVE_SCHEMES" and not session.get("last_discussed_scheme"):
        clarification = (
            "Which scheme would you like me to look for alternatives to?"
        )
        if user_lang != "en":
            clarification = _translate_followup_text(
                clarification,
                user_lang,
                translation_warnings,
            )
        return _fast_reply(
            req,
            session_id,
            user_lang,
            clarification,
            "CLARIFY",
            detected_pii,
            pii_found,
        )

    # Clear pending question if answered
    pending_question = session.get("pending_question")
    if pending_question:
        session["pending_question"] = None
        session["pending_topic"] = None
        session["pending_flow"] = None

    # =========================================================================
    # KNOWLEDGE RETRIEVAL & GROUNDED CITIZEN ASSISTANCE
    # =========================================================================

    query_for_rag = scrubbed_query
    stored_student_query = session.get("student_search_query")
    if stored_student_query and stored_student_query != scrubbed_query:
        query_for_rag = f"{stored_student_query} {scrubbed_query}"
    excluded_scheme_ids = []
    excluded_scheme_names = []
    alternative_scheme = session.get("last_discussed_scheme")
    if intent == "ALTERNATIVE_SCHEMES" and alternative_scheme:
        scheme_name = alternative_scheme.get("scheme_name") or ""
        if scheme_name:
            query_for_rag = (
                f"{query_for_rag} alternatives to {scheme_name}"
            ).strip()
            excluded_scheme_names.append(scheme_name)
        if alternative_scheme.get("scheme_id") is not None:
            excluded_scheme_ids.append(alternative_scheme["scheme_id"])
        if alternative_scheme.get("category"):
            query_for_rag = (
                f"{query_for_rag} in {alternative_scheme['category']}"
            ).strip()
    session["student_search_query"] = None
    if not stored_student_query and (
        intent == "FOLLOW_UP_RESPONSE" or len(scrubbed_query.split()) <= 4
    ):
        context_parts = []
        if current_profile.get("occupation"):
            context_parts.append(current_profile["occupation"])
        if current_profile.get("state"):
            context_parts.append(current_profile["state"])
        if current_profile.get("has_land"):
            context_parts.append("landholding farmer")
        if context_parts:
            query_for_rag = f"{scrubbed_query} {' '.join(context_parts)} government scheme"

    detected_script_language = intent_recognizer.detect_script_language(scrubbed_query)
    if detected_script_language == "hi" and ui_lang == "mr":
        source_lang = "mr"
    else:
        source_lang = detected_script_language or ui_lang
    user_lang = source_lang or ui_lang

    # Step 5: Language Translation to English (Retrieval Language)
    query_en = translator.translate_to_english(query_for_rag, source_lang=source_lang)
    if source_lang in {"te", "ml", "mr", "pa"} and translator._has_target_script(query_en, source_lang):
        translator.add_translation_warning(translation_warnings, source_lang)

    # Determine category filter from query, profile, or parameter
    active_category = req.category
    if active_category == "all" or not active_category:
        if intent == "ALTERNATIVE_SCHEMES" and alternative_scheme:
            active_category = alternative_scheme.get("category") or "all"
        elif intent == "WOMEN_WELFARE_ENQUIRY" or any(w in query_en.lower() for w in ["women", "woman", "female", "girl", "mother", "gruha lakshmi", "mahila"]):
            active_category = "Women Welfare"
        elif intent == "HEALTH_SCHEME_ENQUIRY" or any(w in query_en.lower() for w in ["health", "hospital", "ayushman", "medical", "treatment", "aarogya", "swasthya"]):
            active_category = "Health"
        elif intent == "SCHOLARSHIP_ENQUIRY" or any(w in query_en.lower() for w in ["scholarship", "student", "education", "college", "vidya lakshmi"]):
            active_category = "Education"
        elif any(w in query_en.lower() for w in ["farmer", "kisan", "agriculture", "crop", "fasal", "krishi"]):
            active_category = "Agriculture"

    # Step 6: RAG Retrieval over verified approved government chunks
    retrieval_options = {}
    if excluded_scheme_ids:
        retrieval_options["exclude_scheme_ids"] = excluded_scheme_ids
    if excluded_scheme_names:
        retrieval_options["exclude_scheme_names"] = excluded_scheme_names
    rag_res = rag_pipeline.retrieve(
        query=query_en,
        db=db,
        category=active_category,
        threshold=CHAT_RETRIEVAL_THRESHOLD,
        user_profile=current_profile,
        max_schemes=max_schemes,
        **retrieval_options,
    )
    is_sufficient = rag_res.get("is_sufficient", False)
    retrieved_chunks = rag_res.get("chunks", [])
    top_similarity = rag_res.get("top_similarity", 0.0)

    # Fallback search across all categories if specific category had no results
    if not is_sufficient or not retrieved_chunks:
        if active_category and active_category != "all":
            rag_res_all = rag_pipeline.retrieve(
                query=query_en,
                db=db,
                category="all",
                threshold=CHAT_RETRIEVAL_THRESHOLD,
                user_profile=current_profile,
                max_schemes=max_schemes,
                **retrieval_options,
            )
            if rag_res_all.get("is_sufficient") and rag_res_all.get("chunks"):
                is_sufficient = True
                retrieved_chunks = rag_res_all["chunks"]
                top_similarity = rag_res_all["top_similarity"]

    if (
        is_sufficient
        and not explicit_schemes
        and _is_school_level_education_query(query_en)
    ):
        retrieved_chunks = [
            chunk for chunk in retrieved_chunks
            if _is_verified_school_level_scheme(chunk)
        ]
        is_sufficient = bool(retrieved_chunks)

    user_state = current_profile.get("state")
    state_specific_guidance_withheld = (
        not (
            isinstance(user_state, str)
            and user_state.strip().casefold() == "karnataka"
        )
        and any(
            _chunk_has_karnataka_portal_guidance(chunk)
            for chunk in retrieved_chunks
        )
    )
    retrieved_chunks = [
        _sanitize_state_specific_chunk(chunk, current_profile.get("state"))
        for chunk in retrieved_chunks
    ]
    _log_retrieval_result(
        {
            "is_sufficient": is_sufficient,
            "top_similarity": top_similarity,
            "chunks": retrieved_chunks,
        },
        CHAT_RETRIEVAL_THRESHOLD,
    )

    if not is_sufficient or not retrieved_chunks:
        abstain_text_lang = conversational_templates.get_template("abstain_unverified", user_lang)
        audio_b64 = None
        conversation_manager.record_turn(session_id, scrubbed_query, abstain_text_lang, intent="ABSTAIN")

        return ChatResponse(
            answer=abstain_text_lang,
            reply=abstain_text_lang,
            language=user_lang,
            original_query=req.query,
            pii_scrubbed=pii_found,
            detected_pii=detected_pii,
            sources=[],
            official_sources=[],
            eligibility_result=None,
            retrieval_sufficient=False,
            grounded_scheme_used=False,
            top_similarity=top_similarity,
            audio_base64=audio_b64,
            session_id=session_id,
            followup_suggestions=conversational_templates.get_followup_suggestions("greeting", user_lang),
            detected_intent="ABSTAIN",
            intent="abstain"
        )

    # Step 7: Record discussed scheme with full metadata for multi-turn follow-ups
    top_chunk = retrieved_chunks[0]
    s_obj = db.query(Scheme).filter(Scheme.id == top_chunk.get("scheme_id")).first()
    if s_obj:
        conversation_manager.set_discussed_scheme(session_id, {
            "scheme_id": s_obj.id,
            "scheme_name": s_obj.name,
            "department": s_obj.department,
            "category": s_obj.category,
            "description": s_obj.description,
            "eligibility": s_obj.eligibility,
            "eligibility_rules": s_obj.eligibility_rules,
            "benefits": s_obj.benefits,
            "documents": s_obj.documents,
            "application_steps": s_obj.application_steps,
            "source_url": s_obj.official_source_url,
            "verification_status": s_obj.verification_status,
            "last_verified_at": _format_source_verified_at(s_obj.last_verified_at)
        })
    else:
        conversation_manager.set_discussed_scheme(session_id, {
            "scheme_id": top_chunk.get("scheme_id"),
            "scheme_name": top_chunk.get("scheme_name"),
            "department": top_chunk.get("department", "Government Department"),
            "category": top_chunk.get("category"),
            "description": top_chunk.get("description", ""),
            "eligibility": top_chunk.get("eligibility", ""),
            "eligibility_rules": top_chunk.get("eligibility_rules") or {},
            "documents": top_chunk.get("documents", []),
            "application_steps": top_chunk.get("application_steps", ""),
            "source_url": top_chunk.get("source_url"),
            "verification_status": top_chunk.get("verification_status"),
            "last_verified_at": _format_source_verified_at(top_chunk.get("last_verified_at"))
        })

    # Step 8: Eligibility Evaluation using context profile
    eligibility_result = None
    if current_profile and len(current_profile) > 0:
        top_scheme_rules = top_chunk.get("eligibility_rules")
        if top_scheme_rules:
            eligibility_result = eligibility_engine.evaluate(current_profile, top_scheme_rules)

    # Step 9: Direct Multilingual LLM Grounded Answer Generation
    llm_status = llm_engine.describe_status()
    raw_answer = llm_engine.generate_response(
        query=scrubbed_query,
        retrieved_context=retrieved_chunks,
        conversation_history=session.get("history", []),
        eligibility_result=eligibility_result,
        target_language=user_lang,
        intent=intent,
        excluded_schemes=excluded_scheme_names,
        is_alternative=intent == "ALTERNATIVE_SCHEMES",
        is_simple=intent == "EXPLAIN_SIMPLY",
        is_compare=intent == "COMPARE_SCHEMES",
        is_benefits=intent == "BENEFITS_ENQUIRY",
        translation_warnings=translation_warnings
    )

    # Step 10: Anti-Hallucination Grounding & Language Validation
    is_valid, validated_answer, meta = answer_validator.validate(
        llm_response=raw_answer,
        retrieved_context=retrieved_chunks
    )

    if eligibility_result and eligibility_result.get("status") == "UNKNOWN":
        pending_q = _eligibility_pending_question(eligibility_result)
        translated_eligibility = _translate_eligibility_result(
            eligibility_result,
            user_lang,
            translation_warnings,
        )
        return _fast_reply(
            req,
            session_id,
            user_lang,
            validated_answer,
            intent,
            detected_pii,
            pii_found,
            pending_q=pending_q,
            pending_flow="ELIGIBILITY_FLOW" if pending_q else None,
            sources=[_scheme_source_citation(top_chunk)],
            translation_warnings=translation_warnings,
            retrieval_sufficient=True,
            top_similarity=top_similarity,
            eligibility_result=translated_eligibility,
        )

    # Validate that non-English requests actually contain the target language script
    # If the model fails or returns English, gracefully handle by generating directly via grounded native generator
    if user_lang == "kn" and not re.search(r'[\u0C80-\u0CFF]', validated_answer):
        validated_answer = llm_engine._generate_fallback_grounded_answer(
            query=scrubbed_query,
            retrieved_context=retrieved_chunks,
            eligibility_result=eligibility_result,
            target_language="kn",
            translation_warnings=translation_warnings
        )
    elif user_lang == "hi" and not re.search(r'[\u0900-\u097F]', validated_answer):
        validated_answer = llm_engine._generate_fallback_grounded_answer(
            query=scrubbed_query,
            retrieved_context=retrieved_chunks,
            eligibility_result=eligibility_result,
            target_language="hi",
            translation_warnings=translation_warnings
        )
    elif user_lang == "ta" and not re.search(r'[\u0B80-\u0BFF]', validated_answer):
        validated_answer = llm_engine._generate_fallback_grounded_answer(
            query=scrubbed_query,
            retrieved_context=retrieved_chunks,
            eligibility_result=eligibility_result,
            target_language="ta",
            translation_warnings=translation_warnings
        )
    elif user_lang in {"te", "ml", "mr", "pa"} and not translator._has_target_script(validated_answer, user_lang):
        validated_answer = llm_engine._generate_fallback_grounded_answer(
            query=scrubbed_query,
            retrieved_context=retrieved_chunks,
            eligibility_result=eligibility_result,
            target_language=user_lang,
            translation_warnings=translation_warnings
        )

    if state_specific_guidance_withheld and intent == "APPLICATION_PROCESS":
        if (
            not isinstance(user_state, str)
            or not user_state.strip()
            or user_state.strip().casefold() == "all india"
        ):
            portal_note = (
                "Which state are you studying in? I can then help you find the "
                "appropriate state-specific application portal."
            )
        else:
            portal_note = (
                "I couldn't verify the state-specific application portal. Please check "
                "with the relevant state government department or official scholarship portal."
            )
        if user_lang != "en":
            portal_note = _translate_followup_text(
                portal_note,
                user_lang,
                translation_warnings,
            )
        validated_answer = f"{validated_answer}\n\n{portal_note}"

    # Direct multilingual generation is complete; no post-translation is needed
    final_answer_lang = validated_answer
    translated_eligibility = _translate_eligibility_result(
        eligibility_result,
        user_lang,
        translation_warnings
    )

    # Step 12: Build Official Citations
    citation_map = {}
    for c in retrieved_chunks:
        name = c.get("scheme_name")
        if name not in citation_map:
            dept = c.get("department", "Government Department")
            if user_lang != "en":
                outcome = translator.translate_from_english_with_status(dept, user_lang)
                dept = outcome.text
                if not outcome.complete:
                    translator.add_translation_warning(translation_warnings, user_lang)
            citation_data = dict(c)
            citation_data["scheme_name"] = name
            citation_data["department"] = dept
            citation_map[name] = _scheme_source_citation(citation_data)
    sources = list(citation_map.values())

    # Record turn in context memory
    conversation_manager.record_turn(session_id, scrubbed_query, final_answer_lang, intent=intent)

    # Determine smart follow-up suggestions
    suggestion_key = "scheme_general"
    cat_lower = (top_chunk.get("category") or "").lower()
    if "agri" in cat_lower or "farmer" in cat_lower:
        suggestion_key = "scheme_farmer"
    elif "edu" in cat_lower or "student" in cat_lower:
        suggestion_key = "scheme_education"
    elif "women" in cat_lower:
        suggestion_key = "scheme_women"
    followup_suggestions = conversational_templates.get_followup_suggestions(suggestion_key, user_lang)

    audio_b64 = None

    return ChatResponse(
        answer=final_answer_lang,
        reply=final_answer_lang,
        language=user_lang,
        original_query=req.query,
        pii_scrubbed=pii_found,
        detected_pii=detected_pii,
        sources=sources,
        official_sources=sources,
        eligibility_result=translated_eligibility,
        retrieval_sufficient=True,
        grounded_scheme_used=len(sources) > 0,
        top_similarity=top_similarity,
        audio_base64=audio_b64,
        session_id=session_id,
        followup_suggestions=followup_suggestions,
        detected_intent=intent,
        intent=intent.lower() if intent else None,
        generation_mode=llm_status.get("mode"),
        translation_warnings=translation_warnings
    )
