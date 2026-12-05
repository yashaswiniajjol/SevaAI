import os
import re
import json
import httpx
from typing import List, Dict, Any, Optional
from config import settings
from pipeline.document_utils import DOCUMENT_FOLLOWUP_TEXT, normalize_document_names
from pipeline.translator import translator


class LLMEngine:
    """
    LLM Integration Module.
    Supports Google Gemini, OpenAI, Groq, Ollama, and Grounded Conversational Fallback.
    Generates responses DIRECTLY in the citizen's selected language
    without generating English and translating afterward.
    """

    def __init__(self):
        self._scheme_loc_cache: Dict[str, Dict[str, Any]] = {}
        self._scheme_loc_warning_cache: Dict[str, List[str]] = {}

    def get_system_prompt(self, target_language: str = "en", intent: str = "SCHEME_ENQUIRY") -> str:
        lang_names = {
            "en": "English",
            "kn": "Kannada (ಕನ್ನಡ)",
            "hi": "Hindi (हिंदी)",
            "ta": "Tamil (தமிழ்)",
            "te": "Telugu (తెలుగు)",
            "ml": "Malayalam (മലയാളം)",
            "mr": "Marathi (मराठी)",
            "pa": "Punjabi (ਪੰਜਾਬੀ)"
        }
        lang_name = lang_names.get(target_language, "English")

        if target_language != "en":
            lang_instruction = (
                "CRITICAL MULTILINGUAL INSTRUCTION:\n"
                f"1. Generate the ENTIRE response directly in natural, polite, everyday {lang_name}.\n"
                "2. Do NOT generate English paragraphs or mix English sentences. Keep only official portal URLs, numbers, and official scheme acronyms (e.g., PM-KISAN, PMFBY, PM-JAY).\n"
                "3. Write all headings, benefits, eligibility, documents, and application instructions fluently in the selected language.\n"
            )
        else:
            lang_instruction = (
                "CRITICAL LANGUAGE INSTRUCTION:\n"
                "1. Generate your response in clear, natural, polite English understandable to ordinary citizens.\n"
            )

        return f"""You are SevaAI, a helpful, polite conversational AI assistant for Indian government welfare schemes and civic services.

{lang_instruction}

CONVERSATIONAL BEHAVIOR RULES:
1. Answer the citizen's actual question FIRST, concisely and naturally. Do not sound like a rigid government form or repeat the full scheme template on every follow-up.
2. When multiple verified schemes match, present ALL relevant distinct schemes clearly so the citizen can compare or choose.
3. If the user asks for alternatives ("apart from this", "other than PM-KISAN", "what else"), NEVER repeat excluded or previously recommended schemes. Present only the newly retrieved alternatives.
4. If the user asks for a simple explanation ("explain simply"), use plain, jargon-free language.
5. If the user asks to compare schemes, compare key differences (benefits, eligibility, documents) clearly.
6. Ask a helpful clarifying question only when needed, and NEVER assume missing personal details (such as state, gender, land ownership, or caste).
7. Keep the exchange conversational across turns: use relevant answers already shared, ask at most one focused follow-up question at a time, and do not repeat questions the citizen has answered.

CRITICAL GROUNDING RULES:
1. Use ONLY the supplied verified government context below.
2. NEVER invent schemes, amounts, dates, eligibility rules, documents, steps, or URLs.
3. NEVER claim a citizen is "definitely eligible"; state they may meet listed criteria based on supplied details and that final approval rests with the relevant government authority.
4. Treat document names as listed items unless the supplied source explicitly states each item's requirement status. Do not label them mandatory, conditional, or optional without that evidence.
5. If verified information is unavailable for the request, state that honestly in {lang_name}.
Current user intent: {intent}.
"""

    def _call_configured_llm(self, system_prompt: str, user_prompt: str) -> Optional[str]:
        provider = (settings.LLM_PROVIDER or "fallback").lower().strip()
        api_key = (settings.LLM_API_KEY or "").strip()

        if provider == "gemini" and api_key:
            try:
                import google.generativeai as genai
                genai.configure(api_key=api_key)
                model_name = settings.LLM_MODEL or "gemini-1.5-flash"
                model = genai.GenerativeModel(model_name, system_instruction=system_prompt)
                response = model.generate_content(user_prompt)
                if response and response.text:
                    return response.text.strip()
            except Exception as e:
                print(f"[LLM] Gemini API call failed ({type(e).__name__}); using grounded fallback.")

        elif provider in ("openai", "groq") and api_key:
            try:
                from openai import OpenAI
                base_url = "https://api.groq.com/openai/v1" if provider == "groq" else None
                client = OpenAI(api_key=api_key, base_url=base_url)
                model_name = settings.LLM_MODEL or ("llama-3.1-8b-instant" if provider == "groq" else "gpt-4o-mini")
                res = client.chat.completions.create(
                    model=model_name,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt}
                    ],
                    temperature=0.25
                )
                if res.choices and res.choices[0].message.content:
                    return res.choices[0].message.content.strip()
            except Exception as e:
                print(f"[LLM] {provider} API call failed ({type(e).__name__}); using grounded fallback.")

        elif provider == "ollama":
            try:
                ollama_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
                model_name = settings.LLM_MODEL or "qwen2.5:7b"
                res = httpx.post(
                    f"{ollama_url}/api/chat",
                    json={
                        "model": model_name,
                        "stream": False,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt}
                        ]
                    },
                    timeout=30.0
                )
                if res.status_code == 200:
                    data = res.json()
                    content = (data.get("message") or {}).get("content", "").strip()
                    if content:
                        return content
            except Exception as e:
                print(f"[LLM] Ollama API call failed ({type(e).__name__}); using grounded fallback.")

        return None

    def generate_general_response(
        self,
        query: str,
        conversation_history: Optional[List[Dict[str, str]]] = None,
        target_language: str = "en",
    ) -> Optional[str]:
        language_names = {
            "en": "English",
            "kn": "Kannada",
            "hi": "Hindi",
            "ta": "Tamil",
            "te": "Telugu",
            "ml": "Malayalam",
            "mr": "Marathi",
            "pa": "Punjabi",
        }
        language_name = language_names.get(target_language, "English")
        system_prompt = f"""You are SevaAI, a friendly general-purpose conversational assistant.
Answer everyday, educational, creative, and general-knowledge questions clearly and naturally in {language_name}.
Use recent conversation only when it is relevant. Be concise but helpful, and ask a brief clarifying question when needed.
Keep multi-turn conversations natural: carry forward relevant answers, ask at most one focused follow-up question at a time, and do not repeat questions already answered.
Do not claim to have live internet access or current real-time information.
SevaAI's government schemes and civic-service information must remain grounded in its verified government sources.
If asked for official scheme eligibility, benefits, application steps, required documents, current government decisions, or civic-centre details that are not supplied in a verified source, do not guess; tell the user to check the official source or use SevaAI's relevant civic feature.
For medical, legal, or financial topics, provide general information only and encourage consulting a qualified professional for important decisions.
Do not provide instructions that facilitate harm or wrongdoing."""

        history_lines = []
        for item in (conversation_history or [])[-8:]:
            role = "User" if item.get("role") == "user" else "SevaAI"
            text = item.get("text")
            if isinstance(text, str) and text.strip():
                history_lines.append(f"{role}: {text[:500]}")
        history = (
            "Recent conversation:\n" + "\n".join(history_lines) + "\n\n"
            if history_lines
            else ""
        )
        return self._call_configured_llm(
            system_prompt,
            f"{history}Current user question: {query}\nAnswer in {language_name}.",
        )

    def generate_response(
        self,
        query: str,
        retrieved_context: List[Dict[str, Any]],
        conversation_history: Optional[List[Dict[str, str]]] = None,
        eligibility_result: Optional[Dict[str, Any]] = None,
        target_language: str = "en",
        intent: str = "SCHEME_ENQUIRY",
        user_profile: Optional[Dict[str, Any]] = None,
        excluded_schemes: Optional[List[str]] = None,
        is_alternative: bool = False,
        is_simple: bool = False,
        is_compare: bool = False,
        is_benefits: bool = False,
        translation_warnings: Optional[List[str]] = None,
    ) -> str:
        """
        Generates a grounded natural language response DIRECTLY in the selected language.
        """
        if not retrieved_context:
            abstain_texts = {
                "kn": "ಈ ವಿನಂತಿಗೆ ಸಂಬಂಧಿಸಿದ ಪರಿಶೀಲಿಸಿದ ಸರ್ಕಾರಿ ಮಾಹಿತಿ ಸದ್ಯಕ್ಕೆ ಲಭ್ಯವಿಲ್ಲ. ದಯವಿಟ್ಟು ಅಧಿಕೃತ ಸರ್ಕಾರಿ ಪೋರ್ಟಲ್ ಅಥವಾ ಹತ್ತಿರದ ಗ್ರಾಮ ಒನ್ / ಸಿಎಸ್‌ಸಿ ಕೇಂದ್ರವನ್ನು ಸಂಪರ್ಕಿಸಿ.",
                "hi": "इस अनुरोध के लिए सत्यापित सरकारी जानकारी वर्तमान में उपलब्ध नहीं है। कृपया आधिकारिक सरकारी पोर्टल या निकटतम नागरिक सेवा केंद्र (CSC) से संपर्क करें।",
                "ta": "இந்த கோரிக்கைக்கான சரிபார்க்கப்பட்ட அரசு தகவல் தற்போது கிடைக்கவில்லை. அதிகாரப்பூர்வ அரசு இணையதளம் அல்லது அருகிலுள்ள இ-சேவை மையத்தை அணுகவும்.",
                "en": "Verified information is currently unavailable for this request. Please consult the official government portal or visit your nearest Common Service Centre (CSC)."
            }
            return abstain_texts.get(target_language, abstain_texts["en"])

        # Group unique schemes from retrieved_context for clean structured prompt
        context_blocks = []
        seen_scheme_sections = set()
        for idx, chunk in enumerate(retrieved_context, 1):
            key = (chunk.get("scheme_name"), chunk.get("section"))
            if key in seen_scheme_sections:
                continue
            seen_scheme_sections.add(key)
            content = chunk.get("content")
            if chunk.get("section") == "Documents" and isinstance(content, str):
                content = re.sub(
                    r"(?im)^(\s*)Required Documents Checklist\s*:",
                    r"\1Documents listed in scheme information:",
                    content,
                )
            block = (
                f"--- CONTEXT BLOCK {idx} ---\n"
                f"SCHEME: {chunk.get('scheme_name')}\n"
                f"CATEGORY: {chunk.get('category')}\n"
                f"DEPARTMENT: {chunk.get('department')}\n"
                f"SECTION: {chunk.get('section')}\n"
                f"SOURCE URL: {chunk.get('source_url')}\n"
                f"VERIFICATION STATUS: {chunk.get('verification_status')}\n"
                f"CONTENT:\n{content}\n"
            )
            context_blocks.append(block)

        full_context = "\n".join(context_blocks)

        eligibility_summary = ""
        if eligibility_result:
            status = eligibility_result.get("status")
            matched = eligibility_result.get("matched_criteria", [])
            unmatched = eligibility_result.get("unmatched_criteria", [])
            missing = eligibility_result.get("missing_criteria", [])
            eligibility_summary = (
                f"\nSTRUCTURED RULE EVALUATION RESULT:\n"
                f"Status: {status}\n"
                f"Matched Rules: {', '.join(matched) if matched else 'None'}\n"
                f"Unmatched Rules: {', '.join(unmatched) if unmatched else 'None'}\n"
                f"Missing Details Required: {', '.join(missing) if missing else 'None'}\n"
            )

        history_str = ""
        if conversation_history:
            turns = []
            for msg in conversation_history[-8:]:
                role = "Citizen" if msg.get("role") == "user" else "SevaAI"
                turns.append(f"{role}: {msg.get('text', '')[:350]}")
            if turns:
                history_str = "RECENT CONVERSATION HISTORY:\n" + "\n".join(turns) + "\n\n"

        profile_str = f"KNOWN USER PROFILE: {json.dumps(user_profile, ensure_ascii=False)}\n" if user_profile else ""
        excluded_str = f"EXCLUDED / ALREADY DISCUSSED SCHEMES (DO NOT REPEAT): {', '.join(excluded_schemes)}\n" if excluded_schemes else ""

        task_notes = []
        if is_alternative:
            task_notes.append("The citizen specifically asked for ALTERNATIVE schemes other than previously discussed ones.")
        if is_simple:
            task_notes.append("Explain in simple, plain, easy-to-understand language for an ordinary citizen.")
        if is_compare:
            task_notes.append("Compare the retrieved schemes clearly (benefits, who qualifies, documents).")
        if is_benefits:
            task_notes.append("Focus primarily on explaining the exact benefits and financial support.")
        task_note_str = "\n".join(task_notes)

        user_prompt = (
            f"{history_str}"
            f"{profile_str}"
            f"{excluded_str}"
            f"CITIZEN QUERY: {query}\n"
            f"TARGET LANGUAGE: {target_language}\n"
            f"{task_note_str}\n"
            f"{eligibility_summary}\n"
            f"VERIFIED GOVERNMENT CONTEXT:\n{full_context}\n\n"
            f"Generate a polite, natural, grounded response DIRECTLY in {target_language}."
        )

        system_prompt = self.get_system_prompt(target_language, intent=intent)
        llm_text = self._call_configured_llm(system_prompt, user_prompt)
        if llm_text:
            return llm_text

        return self._generate_fallback_grounded_answer(
            query=query,
            retrieved_context=retrieved_context,
            eligibility_result=eligibility_result,
            target_language=target_language,
            intent=intent,
            excluded_schemes=excluded_schemes,
            is_alternative=is_alternative,
            is_simple=is_simple,
            is_compare=is_compare,
            is_benefits=is_benefits,
            translation_warnings=translation_warnings
        )

    def _localize_text_dynamic(
        self,
        text: Any,
        target_lang: str,
        translation_warnings: Optional[List[str]] = None
    ) -> Any:
        """Translates dynamic scheme text when no static entry exists, preserving URLs and numbers."""
        if not isinstance(text, str) or not text.strip() or target_lang == "en":
            return text
        llm_status = self.describe_status()
        if llm_status.get("configured"):
            language_name = translator.SUPPORTED_LANGUAGES.get(target_lang, target_lang)
            prompt = (
                f"Translate this verified Indian government scheme field into natural {language_name}. "
                f"Preserve all numbers, ₹ amounts, URLs, and official scheme names accurately. Output ONLY the translated text:\n\n{text}"
            )
            res = self._call_configured_llm(
                f"You translate official Indian civic text accurately into {language_name}.",
                prompt
            )
            if res:
                if translator.translation_appears_complete(text, res, target_lang):
                    return res
                if translation_warnings is not None:
                    translator.add_translation_warning(translation_warnings, target_lang)
                return text
        outcome = translator.translate_from_english_with_status(text, target_lang)
        if not outcome.complete and translation_warnings is not None:
            translator.add_translation_warning(translation_warnings, target_lang)
        return outcome.text

    def get_localized_scheme_content(
        self,
        s: Dict[str, Any],
        lang: str = "en",
        translation_warnings: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Returns fully localized fields (name, category, description, benefits, eligibility,
        documents, application_steps, target_beneficiaries) for ANY scheme in the selected language.
        """
        s_name = s.get("scheme_name") or s.get("name") or "Government Scheme"
        sections = s.get("sections") or {}
        raw_docs = s.get("documents")
        if not raw_docs and "Documents" in sections:
            doc_text = sections["Documents"]
            parsed_docs = []
            for line in doc_text.splitlines():
                cleaned = line.strip()
                lowered = cleaned.lower()
                if not cleaned or lowered.startswith("scheme name"):
                    continue
                if lowered.startswith(("required documents checklist:", "documents listed in scheme information:")):
                    listed_items = cleaned.split(":", 1)[1].strip()
                    if listed_items:
                        parsed_docs.extend(item.strip() for item in listed_items.split(",") if item.strip())
                    continue
                parsed_docs.append(cleaned.strip("- •* "))
            raw_docs = parsed_docs[:6]
        document_names, has_invalid_document_entries = normalize_document_names(raw_docs)

        if lang == "en":
            return {
                "name": s_name,
                "category": s.get("category", "General Welfare"),
                "department": s.get("department", "Government Department"),
                "description": s.get("description", ""),
                "target_beneficiaries": s.get("target_beneficiaries", ""),
                "benefits": s.get("benefits", ""),
                "eligibility": s.get("eligibility", ""),
                "documents": document_names,
                "documents_have_invalid_entries": has_invalid_document_entries,
                "application_steps": s.get("application_steps", ""),
                "source_url": s.get("source_url") or s.get("official_source_url", ""),
            }

        cache_key = f"{s.get('scheme_id') or s_name}:{lang}"
        if cache_key in self._scheme_loc_cache:
            if translation_warnings is not None:
                for warning in self._scheme_loc_warning_cache.get(cache_key, []):
                    if warning not in translation_warnings:
                        translation_warnings.append(warning)
            return self._scheme_loc_cache[cache_key]

        local_warnings: List[str] = []
        trans_entry = None
        for k, val in translator.SCHEME_TRANSLATIONS.items():
            if k.lower() in s_name.lower():
                trans_entry = val
                break

        civic_map = translator.COMMON_CIVIC_TERMS.get(lang, {})

        localized_title = s_name
        if trans_entry and "title" in trans_entry and lang in trans_entry["title"]:
            localized_title = trans_entry["title"][lang]
        else:
            localized_title = self._localize_text_dynamic(s_name, lang, local_warnings)

        raw_desc = s.get("description") or sections.get("Overview", "")
        if trans_entry and "what_is_it" in trans_entry and lang in trans_entry["what_is_it"]:
            localized_desc = trans_entry["what_is_it"][lang]
        else:
            localized_desc = self._localize_text_dynamic(raw_desc, lang, local_warnings)

        raw_benefits = s.get("benefits") or sections.get("Benefits", "")
        if trans_entry and "benefits" in trans_entry and lang in trans_entry["benefits"]:
            localized_benefits = trans_entry["benefits"][lang]
        else:
            localized_benefits = self._localize_text_dynamic(raw_benefits, lang, local_warnings)

        raw_elig = s.get("eligibility") or sections.get("Eligibility", "")
        if trans_entry and "who_can_apply" in trans_entry and lang in trans_entry["who_can_apply"]:
            localized_elig = trans_entry["who_can_apply"][lang]
        else:
            localized_elig = self._localize_text_dynamic(raw_elig, lang, local_warnings)

        raw_apply = s.get("application_steps") or sections.get("Application Procedure", "")
        if trans_entry and "how_to_apply" in trans_entry and lang in trans_entry["how_to_apply"]:
            localized_apply = trans_entry["how_to_apply"][lang]
        else:
            localized_apply = self._localize_text_dynamic(raw_apply, lang, local_warnings)

        localized_docs = []
        for doc in document_names:
            translated_d = civic_map.get(doc) or self._localize_text_dynamic(doc, lang, local_warnings)
            localized_docs.append(translated_d)

        cat_val = s.get("category", "General Welfare")
        cat_localized = (
            civic_map.get(cat_val)
            or (trans_entry.get("category", {}).get(lang) if trans_entry else None)
            or self._localize_text_dynamic(cat_val, lang, local_warnings)
        )
        dept_val = s.get("department", "Government Department")
        dept_localized = (
            civic_map.get(dept_val)
            or (trans_entry.get("department", {}).get(lang) if trans_entry else None)
            or self._localize_text_dynamic(dept_val, lang, local_warnings)
        )

        raw_target = s.get("target_beneficiaries") or ""
        target_localized = self._localize_text_dynamic(raw_target, lang, local_warnings) if raw_target else ""

        result = {
            "name": localized_title,
            "category": cat_localized,
            "department": dept_localized,
            "description": localized_desc,
            "target_beneficiaries": target_localized,
            "benefits": localized_benefits,
            "eligibility": localized_elig,
            "documents": localized_docs,
            "documents_have_invalid_entries": has_invalid_document_entries,
            "application_steps": localized_apply,
            "source_url": s.get("source_url") or s.get("official_source_url", ""),
        }
        self._scheme_loc_cache[cache_key] = result
        self._scheme_loc_warning_cache[cache_key] = local_warnings
        if translation_warnings is not None:
            for warning in local_warnings:
                if warning not in translation_warnings:
                    translation_warnings.append(warning)
        return result

    def _generate_fallback_grounded_answer(
        self,
        query: str,
        retrieved_context: List[Dict[str, Any]],
        eligibility_result: Optional[Dict[str, Any]],
        target_language: str = "en",
        intent: str = "SCHEME_ENQUIRY",
        excluded_schemes: Optional[List[str]] = None,
        is_alternative: bool = False,
        is_simple: bool = False,
        is_compare: bool = False,
        is_benefits: bool = False,
        translation_warnings: Optional[List[str]] = None,
    ) -> str:
        if target_language not in {"te", "ml", "mr", "pa"}:
            return self._generate_fallback_grounded_answer_base(
                query=query,
                retrieved_context=retrieved_context,
                eligibility_result=eligibility_result,
                target_language=target_language,
                intent=intent,
                excluded_schemes=excluded_schemes,
                is_alternative=is_alternative,
                is_simple=is_simple,
                is_compare=is_compare,
                is_benefits=is_benefits,
                translation_warnings=translation_warnings,
            )

        english_fallback = self._generate_fallback_grounded_answer_base(
            query=query,
            retrieved_context=retrieved_context,
            eligibility_result=eligibility_result,
            target_language="en",
            intent=intent,
            excluded_schemes=excluded_schemes,
            is_alternative=is_alternative,
            is_simple=is_simple,
            is_compare=is_compare,
            is_benefits=is_benefits,
            translation_warnings=translation_warnings,
        )
        outcome = translator.translate_from_english_with_status(
            english_fallback,
            target_language,
        )
        if not outcome.complete and translation_warnings is not None:
            translator.add_translation_warning(translation_warnings, target_language)
        return outcome.text

    def _generate_fallback_grounded_answer_base(
        self,
        query: str,
        retrieved_context: List[Dict[str, Any]],
        eligibility_result: Optional[Dict[str, Any]],
        target_language: str = "en",
        intent: str = "SCHEME_ENQUIRY",
        excluded_schemes: Optional[List[str]] = None,
        is_alternative: bool = False,
        is_simple: bool = False,
        is_compare: bool = False,
        is_benefits: bool = False,
        translation_warnings: Optional[List[str]] = None,
    ) -> str:
        """
        Synthesizes a 100% grounded, natural conversational response directly in the target language
        when no external LLM API key is configured.
        """
        if not retrieved_context:
            abstain_texts = {
                "kn": "ಈ ವಿನಂತಿಗೆ ಸಂಬಂಧಿಸಿದ ಪರಿಶೀಲಿಸಿದ ಸರ್ಕಾರಿ ಮಾಹಿತಿ ಸದ್ಯಕ್ಕೆ ಲಭ್ಯವಿಲ್ಲ. ದಯವಿಟ್ಟು ಅಧಿಕೃತ ಸರ್ಕಾರಿ ಪೋರ್ಟಲ್ ಅಥವಾ ಹತ್ತಿರದ ಗ್ರಾಮ ಒನ್ / ಸಿಎಸ್‌ಸಿ ಕೇಂದ್ರವನ್ನು ಸಂಪರ್ಕಿಸಿ.",
                "hi": "इस अनुरोध के लिए सत्यापित सरकारी जानकारी वर्तमान में उपलब्ध नहीं है। कृपया आधिकारिक सरकारी पोर्टल या निकटतम नागरिक सेवा केंद्र (CSC) से संपर्क करें।",
                "ta": "இந்த கோரிக்கைக்கான சரிபார்க்கப்பட்ட அரசு தகவல் தற்போது கிடைக்கவில்லை. அதிகாரப்பூர்வ அரசு இணையதளம் அல்லது அருகிலுள்ள இ-சேவை மையத்தை அணுகவும்.",
                "en": "Verified government information is currently unavailable for this specific request. Please consult the official government portal or visit your nearest Common Service Centre (CSC)."
            }
            return abstain_texts.get(target_language, abstain_texts["en"])

        q_low = (query or "").lower().strip()
        lang = target_language if target_language in ["en", "kn", "hi", "ta"] else "en"

        # Group by scheme preserving retrieval rank order
        schemes_by_name: Dict[str, Dict[str, Any]] = {}
        for chunk in retrieved_context:
            name = chunk.get("scheme_name", "Government Scheme")
            if name not in schemes_by_name:
                schemes_by_name[name] = {
                    "scheme_id": chunk.get("scheme_id"),
                    "name": name,
                    "department": chunk.get("department", "Government Department"),
                    "category": chunk.get("category", "General Welfare"),
                    "description": chunk.get("description") or "",
                    "target_beneficiaries": chunk.get("target_beneficiaries") or "",
                    "eligibility": chunk.get("eligibility") or "",
                    "benefits": chunk.get("benefits") or "",
                    "documents": chunk.get("documents") or [],
                    "application_steps": chunk.get("application_steps") or "",
                    "source_url": chunk.get("source_url") or "",
                    "sections": {}
                }
            sec_name = chunk.get("section")
            if sec_name and chunk.get("content"):
                schemes_by_name[name]["sections"][sec_name] = chunk.get("content", "").strip()

        scheme_list = list(schemes_by_name.values())
        first_scheme = scheme_list[0]

        # 1. Simple citizen-friendly explanation
        if is_simple or intent == "EXPLAIN_SIMPLY":
            loc = self.get_localized_scheme_content(first_scheme, lang, translation_warnings)
            templates = {
                "kn": (
                    f"ಸರಳವಾಗಿ ಹೇಳುವುದಾದರೆ, **{loc['name']}** ಯೋಜನೆಯ ಮುಖ್ಯ ಮಾಹಿತಿ ಹೀಗಿದೆ:\n\n"
                    f"• **ಏನು ಸಿಗುತ್ತದೆ?** {loc['benefits'] or loc['description']}\n"
                    f"• **ಯಾರಿಗೆ ಲಭ್ಯ?** {loc['eligibility']}\n"
                    f"• **ಎಲ್ಲಿ ಅರ್ಜಿ ಸಲ್ಲಿಸಬೇಕು?** {loc['application_steps']}\n\n"
                    f"ಅಧಿಕೃತ ಜಾಲತಾಣ: {loc['source_url']}\n\n"
                    f"ಇದಕ್ಕೆ ಬೇಕಾಗುವ ದಾಖಲೆಗಳ ಪಟ್ಟಿ ಬೇಕಿದ್ದರೆ ತಿಳಿಸಿ."
                ),
                "hi": (
                    f"सरल शब्दों में समझें तो **{loc['name']}** की मुख्य बातें इस प्रकार हैं:\n\n"
                    f"• **क्या लाभ मिलता है?** {loc['benefits'] or loc['description']}\n"
                    f"• **कौन पात्र है?** {loc['eligibility']}\n"
                    f"• **आवेदन कैसे करें?** {loc['application_steps']}\n\n"
                    f"आधिकारिक वेबसाइट: {loc['source_url']}\n\n"
                    f"अगर आपको ज़रूरी दस्तावेज़ों की सूची चाहिए तो बताएं।"
                ),
                "ta": (
                    f"எளிமையாகச் சொன்னால், **{loc['name']}** திட்டத்தின் முக்கிய விவரங்கள்:\n\n"
                    f"• **என்ன பயன்?** {loc['benefits'] or loc['description']}\n"
                    f"• **யார் விண்ணப்பிக்கலாம்?** {loc['eligibility']}\n"
                    f"• **எப்படி விண்ணப்பிப்பது?** {loc['application_steps']}\n\n"
                    f"அதிகாரப்பூர்வ தளம்: {loc['source_url']}\n\n"
                    f"தேவையான ஆவணங்கள் பற்றி அறிய விரும்பினால் கேளுங்கள்."
                ),
                "en": (
                    f"In simple terms, here is how **{loc['name']}** works:\n\n"
                    f"• **What you get:** {loc['benefits'] or loc['description']}\n"
                    f"• **Who it is for:** {loc['eligibility']}\n"
                    f"• **How to apply:** {loc['application_steps']}\n\n"
                    f"Official website: {loc['source_url']}\n\n"
                    f"Let me know if you want the exact document checklist or want to check your eligibility."
                ),
            }
            return templates.get(lang, templates["en"])

        # 2. Benefits-focused follow-up
        if is_benefits or intent == "BENEFITS_ENQUIRY":
            loc = self.get_localized_scheme_content(first_scheme, lang, translation_warnings)
            ben = loc["benefits"] or loc["description"]
            templates = {
                "kn": f"**{loc['name']} – ಮುಖ್ಯ ಪ್ರಯೋಜನಗಳು:**\n\n{ben}\n\nಅಧಿಕೃತ ಜಾಲತಾಣ: {loc['source_url']}\n\nನೀವು ಇದರ ಅರ್ಹತೆ ಅಥವಾ ಅಗತ್ಯ ದಾಖಲೆಗಳ ಬಗ್ಗೆ ತಿಳಿಯಲು ಬಯಸುವಿರಾ?",
                "hi": f"**{loc['name']} – प्रमुख लाभ:**\n\n{ben}\n\nआधिकारिक वेबसाइट: {loc['source_url']}\n\nक्या आप पात्रता मानदंड या आवश्यक दस्तावेज़ों के बारे में जानना चाहते हैं?",
                "ta": f"**{loc['name']} – முக்கிய நன்மைகள்:**\n\n{ben}\n\nஅதிகாரப்பூர்வ இணையதளம்: {loc['source_url']}\n\nஇதன் தகுதி வரம்புகள் அல்லது தேவையான ஆவணங்கள் குறித்து அறிய விரும்புகிறீர்களா?",
                "en": f"**Key Benefits of {loc['name']}:**\n\n{ben}\n\nOfficial website: {loc['source_url']}\n\nWould you like to check the eligibility criteria or required documents?"
            }
            return templates.get(lang, templates["en"])

        # 3. Compare multiple schemes
        if (is_compare or intent == "COMPARE_SCHEMES") and len(scheme_list) >= 2:
            loc1 = self.get_localized_scheme_content(scheme_list[0], lang, translation_warnings)
            loc2 = self.get_localized_scheme_content(scheme_list[1], lang, translation_warnings)
            templates = {
                "kn": (
                    f"ಈ ಎರಡು ಯೋಜನೆಗಳ ಹೋಲಿಕೆ ಇಲ್ಲಿದೆ:\n\n"
                    f"1. **{loc1['name']}**\n"
                    f"   • **ಪ್ರಯೋಜನ:** {loc1['benefits'] or loc1['description']}\n"
                    f"   • **ಅರ್ಹತೆ:** {loc1['eligibility']}\n"
                    f"   • **ಜಾಲತಾಣ:** {loc1['source_url']}\n\n"
                    f"2. **{loc2['name']}**\n"
                    f"   • **ಪ್ರಯೋಜನ:** {loc2['benefits'] or loc2['description']}\n"
                    f"   • **ಅರ್ಹತೆ:** {loc2['eligibility']}\n"
                    f"   • **ಜಾಲತಾಣ:** {loc2['source_url']}\n\n"
                    f"ಇವುಗಳಲ್ಲಿ ಯಾವ ಯೋಜನೆಯ ಬಗ್ಗೆ ಹೆಚ್ಚಿನ ವಿವರ ಬೇಕು?"
                ),
                "hi": (
                    f"इन दोनों योजनाओं की तुलना नीचे दी गई है:\n\n"
                    f"1. **{loc1['name']}**\n"
                    f"   • **लाभ:** {loc1['benefits'] or loc1['description']}\n"
                    f"   • **पात्रता:** {loc1['eligibility']}\n"
                    f"   • **वेबसाइट:** {loc1['source_url']}\n\n"
                    f"2. **{loc2['name']}**\n"
                    f"   • **लाभ:** {loc2['benefits'] or loc2['description']}\n"
                    f"   • **पात्रता:** {loc2['eligibility']}\n"
                    f"   • **वेबसाइट:** {loc2['source_url']}\n\n"
                    f"आप इनमें से किस योजना के बारे में विस्तार से जानना चाहेंगे?"
                ),
                "ta": (
                    f"இந்த இரண்டு திட்டங்களின் ஒப்பீடு:\n\n"
                    f"1. **{loc1['name']}**\n"
                    f"   • **நன்மை:** {loc1['benefits'] or loc1['description']}\n"
                    f"   • **தகுதி:** {loc1['eligibility']}\n"
                    f"   • **தளம்:** {loc1['source_url']}\n\n"
                    f"2. **{loc2['name']}**\n"
                    f"   • **நன்மை:** {loc2['benefits'] or loc2['description']}\n"
                    f"   • **தகுதி:** {loc2['eligibility']}\n"
                    f"   • **தளம்:** {loc2['source_url']}\n\n"
                    f"இவற்றில் எந்தத் திட்டம் குறித்து விரிவாக அறிய விரும்புகிறீர்கள்?"
                ),
                "en": (
                    f"Here is a quick comparison of the two schemes:\n\n"
                    f"1. **{loc1['name']}**\n"
                    f"   • **Benefits:** {loc1['benefits'] or loc1['description']}\n"
                    f"   • **Eligibility:** {loc1['eligibility']}\n"
                    f"   • **Official portal:** {loc1['source_url']}\n\n"
                    f"2. **{loc2['name']}**\n"
                    f"   • **Benefits:** {loc2['benefits'] or loc2['description']}\n"
                    f"   • **Eligibility:** {loc2['eligibility']}\n"
                    f"   • **Official portal:** {loc2['source_url']}\n\n"
                    f"Which scheme would you like to explore further?"
                )
            }
            return templates.get(lang, templates["en"])

        # 4. Specific follow-up: Documents Checklist Only
        is_doc_query = intent == "DOCUMENT_ENQUIRY" or any(w in q_low for w in ["document", "documents", "records", "papers", "dakale", "dastavez", "aavanangal", "proof", "ದಾಖಲೆ", "दस्तावेज़", "ஆவணங்கள்"])
        if is_doc_query and len(scheme_list) == 1:
            loc = self.get_localized_scheme_content(first_scheme, lang, translation_warnings)
            docs = loc["documents"]
            copy = DOCUMENT_FOLLOWUP_TEXT.get(lang, DOCUMENT_FOLLOWUP_TEXT["en"])
            body = "\n".join([f"- {doc}" for doc in docs]) if docs else copy["no_list"]
            if docs:
                body += "\n\n" + copy["status_note"]
            if loc.get("documents_have_invalid_entries"):
                body += "\n\n" + copy["invalid_entries"]

            response_parts = [
                f"**{copy['heading'].format(scheme_name=loc['name'])}**",
                body,
            ]
            if loc["source_url"]:
                response_parts.append(copy["source"].format(url=loc["source_url"]))
            response_parts.append(copy["followup"])
            return "\n\n".join(response_parts)

        # 5. Specific follow-up: Application Process Only
        is_apply_query = intent == "APPLICATION_PROCESS" or any(w in q_low for w in ["how to apply", "how do i apply", "where to apply", "steps to apply", "application process", "apply", "ಅರ್ಜಿ", "आवेदन", "விண்ணப்பிக்க"])
        if is_apply_query and len(scheme_list) == 1:
            loc = self.get_localized_scheme_content(first_scheme, lang, translation_warnings)
            steps = loc["application_steps"]
            templates = {
                "kn": f"**{loc['name']} ಯೋಜನೆಗೆ ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ವಿಧಾನ**:\n\n{steps}\n\nಅಧಿಕೃತ ಜಾಲತಾಣ: {loc['source_url']}\n\nನೀವು ಅಗತ್ಯ ದಾಖಲೆಗಳ ಪಟ್ಟಿ ಅಥವಾ ಅರ್ಹತಾ ಮಾನದಂಡಗಳನ್ನು ಪರಿಶೀಲಿಸಲು ಬಯಸುವಿರಾ?",
                "hi": f"**{loc['name']} के लिए आवेदन कैसे करें**:\n\n{steps}\n\nआधिकारिक वेबसाइट: {loc['source_url']}\n\nक्या आप आवश्यक दस्तावेज़ या पात्रता मानदंड जांचना चाहते हैं?",
                "ta": f"**{loc['name']} திட்டத்திற்கு எவ்வாறு விண்ணப்பிப்பது**:\n\n{steps}\n\nஅதிகாரப்பூர்வ இணையதளம்: {loc['source_url']}\n\nதேவையான ஆவணங்கள் அல்லது தகுதி வரம்புகளை சரிபார்க்க விரும்புகிறீர்களா?",
                "en": f"**How to Apply for {loc['name']}**:\n\n{steps}\n\nOfficial website: {loc['source_url']}\n\nWould you like me to check the required documents or eligibility criteria?"
            }
            return templates.get(lang, templates["en"])

        # 6. Specific follow-up: Eligibility Only
        is_eligibility_query = intent == "ELIGIBILITY_ENQUIRY" or any(w in q_low for w in ["who can apply", "eligibility", "am i eligible", "who is eligible", "patrata", "arhate", "thaguthi", "ಅರ್ಹತೆ", "पात्रता", "தகுதி"])
        if is_eligibility_query and len(scheme_list) == 1:
            loc = self.get_localized_scheme_content(first_scheme, lang, translation_warnings)
            elig = loc["eligibility"]
            eval_block = ""
            if eligibility_result:
                status = eligibility_result.get("status")
                matched = [
                    self._localize_text_dynamic(m, lang, translation_warnings)
                    for m in eligibility_result.get("matched_criteria", [])
                ]
                missing = [
                    self._localize_text_dynamic(m, lang, translation_warnings)
                    for m in eligibility_result.get("missing_criteria", [])
                ]
                unmatched = [
                    self._localize_text_dynamic(m, lang, translation_warnings)
                    for m in eligibility_result.get("unmatched_criteria", [])
                ]
                eval_lines = []
                if status == "MATCHED":
                    matched_headers = {
                        "kn": "📌 **ಮೌಲ್ಯಮಾಪನ**: ನೀಡಿದ ವಿವರಗಳ ಪ್ರಕಾರ ನೀವು ಈ ಯೋಜನೆಗೆ ಅರ್ಹತಾ ಮಾನದಂಡಗಳನ್ನು ಪೂರೈಸಬಹುದು.",
                        "hi": "📌 **मूल्यांकन**: दिए गए विवरणों के आधार पर आप इस योजना के पात्रता मानदंडों को पूरा कर सकते हैं।",
                        "ta": "📌 **மதிப்பீடு**: வழங்கப்பட்ட விவரங்களின் அடிப்படையில் நீங்கள் இந்த திட்டத்தின் தகுதி வரம்புகளை பூர்த்தி செய்யலாம்.",
                        "en": "📌 **Assessment**: You may meet the listed eligibility criteria based on the supplied details."
                    }
                    eval_lines.append(matched_headers.get(lang, matched_headers["en"]))
                elif status == "NOT_MATCHED":
                    unmatched_headers = {
                        "kn": "📌 **ಮೌಲ್ಯಮಾಪನ**: ನಿರ್ದಿಷ್ಟ ಪರಿಶೀಲಿಸಿದ ಮಾನದಂಡದ ಪ್ರಕಾರ ನೀವು ಅರ್ಹರಾಗಿಲ್ಲದಿರಬಹುದು.",
                        "hi": "📌 **मूल्यांकन**: एक विशिष्ट सत्यापित मानदंड के अनुसार आप पात्र नहीं हो सकते हैं।",
                        "ta": "📌 **மதிப்பீடு**: குறிப்பிட்ட சரிபார்க்கப்பட்ட நிபந்தனையின்படி நீங்கள் தகுதியற்றவராக இருக்கலாம்.",
                        "en": "📌 **Assessment**: You may not meet a specific verified criterion."
                    }
                    eval_lines.append(unmatched_headers.get(lang, unmatched_headers["en"]))

                if matched:
                    eval_lines.append("✓ " + ("; ".join(matched)))
                if unmatched:
                    eval_lines.append("✗ " + ("; ".join(unmatched)))
                if missing:
                    missing_lbl = {
                        "kn": "ಖಚಿತಪಡಿಸಲು ಬೇಕಾದ ವಿವರಗಳು: ",
                        "hi": "पुष्टि के लिए आवश्यक विवरण: ",
                        "ta": "உறுதிப்படுத்தத் தேவையான விவரங்கள்: ",
                        "en": "Details needed to confirm: "
                    }.get(lang, "Details needed: ")
                    eval_lines.append("❓ " + missing_lbl + ("; ".join(missing)))
                eval_block = "\n\n" + "\n".join(eval_lines)

            templates = {
                "kn": f"**{loc['name']} ಯೋಜನೆಗೆ ಅರ್ಹತೆಯ ವಿವರಗಳು**:\n\n{elig}{eval_block}\n\nಅಧಿಕೃತ ಜಾಲತಾಣ: {loc['source_url']}\n\nನೀವು ಅಗತ್ಯ ದಾಖಲೆಗಳ ಪಟ್ಟಿ ಅಥವಾ ಅರ್ಜಿ ಸಲ್ಲಿಕೆಯ ಹಂತಗಳನ್ನು ತಿಳಿಯಲು ಬಯಸುವಿರಾ?",
                "hi": f"**{loc['name']} के लिए पात्रता मानदंड**:\n\n{elig}{eval_block}\n\nआधिकारिक वेबसाइट: {loc['source_url']}\n\nक्या आप आवश्यक दस्तावेज़ या आवेदन के चरणों को जानना चाहते हैं?",
                "ta": f"**{loc['name']} திட்டத்திற்கான தகுதி வரம்புகள்**:\n\n{elig}{eval_block}\n\nஅதிகாரப்பூர்வ இணையதளம்: {loc['source_url']}\n\nதேவையான ஆவணங்கள் அல்லது விண்ணப்ப நடைமுறைகளை தெரிந்து கொள்ள விரும்புகிறீர்களா?",
                "en": f"**Eligibility for {loc['name']}**:\n\n{elig}{eval_block}\n\nOfficial website: {loc['source_url']}\n\nWould you like me to explain the required documents or application steps?"
            }
            return templates.get(lang, templates["en"])

        # 7. MULTI-SCHEME DISCOVERY OR ALTERNATIVES (2+ distinct schemes or alternative request)
        if is_alternative or len(scheme_list) >= 2:
            lead = ""
            if is_alternative:
                excl_str = ", ".join(excluded_schemes) if excluded_schemes else ""
                lead_map = {
                    "kn": f"{excl_str + ' ಹೊರತುಪಡಿಸಿ, ' if excl_str else ''}ನಮ್ಮ ಪರಿಶೀಲಿಸಿದ ಸರ್ಕಾರಿ ಪಟ್ಟಿಯಲ್ಲಿ ಲಭ್ಯವಿರುವ ಇನ್ನೊಂದು/ಬೇರೆ ಯೋಜನೆಗಳು ಇಲ್ಲಿವೆ:\n\n",
                    "hi": f"{excl_str + ' के अलावा, ' if excl_str else ''}सत्यापित सरकारी सूची में आपके लिए अन्य उपलब्ध योजनाएँ यहाँ हैं:\n\n",
                    "ta": f"{excl_str + ' தவிர, ' if excl_str else ''}சரிபார்க்கப்பட்ட அரசுப் பட்டியலில் உள்ள பிற திட்டங்கள் இதோ:\n\n",
                    "en": f"{'Apart from ' + excl_str + ', h' if excl_str else 'H'}ere {'are other verified schemes' if len(scheme_list) > 1 else 'is another verified scheme'} available in our catalog:\n\n"
                }
                lead = lead_map.get(lang, lead_map["en"])
            elif len(scheme_list) > 1:
                lead_map = {
                    "kn": "ನಿಮ್ಮ ಪ್ರಶ್ನೆಗೆ ಸಂಬಂಧಿಸಿದಂತೆ ಪರಿಶೀಲಿಸಿದ ಸರ್ಕಾರಿ ಯೋಜನೆಗಳು ಇಲ್ಲಿವೆ:\n\n",
                    "hi": "आपकी जानकारी के अनुसार उपलब्ध सत्यापित सरकारी योजनाएँ यहाँ हैं:\n\n",
                    "ta": "உங்கள் கேள்விக்கான சரிபார்க்கப்பட்ட அரசுத் திட்டங்கள் இதோ:\n\n",
                    "en": "Here are the verified government schemes relevant to your query:\n\n"
                }
                lead = lead_map.get(lang, lead_map["en"])

            blocks = []
            for idx, s in enumerate(scheme_list[:4], 1):
                loc = self.get_localized_scheme_content(s, lang, translation_warnings)
                if len(scheme_list) == 1:
                    blocks.append(self._format_single_scheme_block(loc, lang))
                else:
                    if lang == "kn":
                        blocks.append(
                            f"**{idx}. {loc['name']}** ({loc['category']})\n"
                            f"• **ವಿವರ:** {loc['description']}\n"
                            f"• **ಪ್ರಯೋಜನಗಳು:** {loc['benefits']}\n"
                            f"• **ಅರ್ಹತೆ:** {loc['eligibility']}\n"
                            f"• **ಅಧಿಕೃತ ಜಾಲತಾಣ:** {loc['source_url']}"
                        )
                    elif lang == "hi":
                        blocks.append(
                            f"**{idx}. {loc['name']}** ({loc['category']})\n"
                            f"• **विवरण:** {loc['description']}\n"
                            f"• **लाभ:** {loc['benefits']}\n"
                            f"• **पात्रता:** {loc['eligibility']}\n"
                            f"• **आधिकारिक वेबसाइट:** {loc['source_url']}"
                        )
                    elif lang == "ta":
                        blocks.append(
                            f"**{idx}. {loc['name']}** ({loc['category']})\n"
                            f"• **விவரம்:** {loc['description']}\n"
                            f"• **நன்மைகள்:** {loc['benefits']}\n"
                            f"• **தகுதி:** {loc['eligibility']}\n"
                            f"• **அதிகாரப்பூர்வ தளம்:** {loc['source_url']}"
                        )
                    else:
                        blocks.append(
                            f"**{idx}. {loc['name']}** ({loc['category']})\n"
                            f"• **Overview:** {loc['description']}\n"
                            f"• **Benefits:** {loc['benefits']}\n"
                            f"• **Who can apply:** {loc['eligibility']}\n"
                            f"• **Official website:** {loc['source_url']}"
                        )

            outro_map = {
                "kn": "\n\nಗಮನಿಸಿ: ಅಂತಿಮ ಅರ್ಹತೆ ಮತ್ತು ಅನುಮೋದನೆಯನ್ನು ಸಂಬಂಧಪಟ್ಟ ಸರ್ಕಾರಿ ಪ್ರಾಧಿಕಾರವು ನಿರ್ಧರಿಸುತ್ತದೆ. ಇವುಗಳಲ್ಲಿ ಯಾವುದೇ ಯೋಜನೆಯ ದಾಖಲೆಗಳು, ಅರ್ಹತೆ ಅಥವಾ ಅರ್ಜಿ ವಿಧಾನದ ಬಗ್ಗೆ ವಿವರವಾಗಿ ಕೇಳಿ.",
                "hi": "\n\nअस्वीकरण: अंतिम पात्रता और स्वीकृति का निर्णय संबंधित सरकारी प्राधिकरण द्वारा किया जाता है। आप इनमें से किसी भी योजना के दस्तावेज़, पात्रता या आवेदन प्रक्रिया के बारे में पूछ सकते हैं।",
                "ta": "\n\nபொறுப்புத்துறப்பு: இறுதி தகுதி மற்றும் ஒப்புதலை சம்பந்தப்பட்ட அரசுத் துறையே தீர்மானிக்கும். இதில் எந்தத் திட்டத்தின் ஆவணங்கள், தகுதி அல்லது விண்ணப்ப முறை பற்றி வேண்டுமானாலும் கேட்கலாம்.",
                "en": "\n\nDisclaimer: Final eligibility and benefit approval decisions are made solely by the relevant government authority. Would you like documents, eligibility details, or application steps for any of these schemes?"
            }
            return lead + "\n\n".join(blocks) + outro_map.get(lang, outro_map["en"])

        # 8. Single Scheme Standard Response
        loc = self.get_localized_scheme_content(first_scheme, lang, translation_warnings)
        single_block = self._format_single_scheme_block(loc, lang)
        disclaimers = {
            "kn": "\n\nಗಮನಿಸಿ: ಅಂತಿಮ ಅರ್ಹತೆ ಮತ್ತು ಅನುಮೋದನೆಯನ್ನು ಸಂಬಂಧಪಟ್ಟ ಸರ್ಕಾರಿ ಪ್ರಾಧಿಕಾರವು ಅಧಿಕೃತವಾಗಿ ನಿರ್ಧರಿಸುತ್ತದೆ.\n\nನೀವು ಈ ಯೋಜನೆಯ ಅರ್ಹತೆಯ ನಿಯಮಗಳು, ಅಗತ್ಯ ದಾಖಲೆಗಳು ಅಥವಾ ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ವಿಧಾನವನ್ನು ವಿವರವಾಗಿ ತಿಳಿಯಲು ಬಯಸುವಿರಾ?",
            "hi": "\n\nअस्वीकरण: अंतिम पात्रता और स्वीकृति का निर्णय संबंधित सरकारी प्राधिकरण द्वारा लिया जाता है।\n\nक्या आप पात्रता आवश्यकताओं, दस्तावेज़ों या आवेदन प्रक्रिया के बारे में विस्तार से जानना चाहते हैं?",
            "ta": "\n\nபொறுப்புத்துறப்பு: இறுதி தகுதி மற்றும் ஒப்புதல் முடிவுகள் சம்பந்தப்பட்ட அரசு துறையால் மட்டுமே தீர்மானிக்கப்படும்.\n\nதகுதி வரம்புகள், ஆவணங்கள் அல்லது விண்ணப்பிக்கும் முறை பற்றி விரிவாக அறிய விரும்புகிறீர்களா?",
            "en": "\n\nDisclaimer: Final eligibility and benefit approval decisions are made solely by the relevant government authority.\n\nWould you like me to explain the eligibility requirements, required documents, or application process in detail?"
        }
        return single_block + disclaimers.get(lang, disclaimers["en"])

    def _format_single_scheme_block(self, loc: Dict[str, Any], lang: str) -> str:
        copy = DOCUMENT_FOLLOWUP_TEXT.get(lang, DOCUMENT_FOLLOWUP_TEXT["en"])
        documents = (loc.get("documents") or [])[:5]
        doc_str = "\n".join([f"- {d}" for d in documents]) if documents else copy["no_list"]
        if documents:
            doc_str += "\n\n" + copy["status_note"]
        if loc.get("documents_have_invalid_entries"):
            doc_str += "\n\n" + copy["invalid_entries"]
        apply_summary = loc.get("application_steps", "")
        if apply_summary and len(apply_summary.split("\n")) > 3:
            apply_summary = "\n".join(apply_summary.split("\n")[:3])

        if lang == "kn":
            benefits_part = f"**ಪ್ರಯೋಜನಗಳು:**\n{loc['benefits']}\n\n" if loc.get("benefits") else ""
            return (
                f"**{loc['name']} – {loc['category']}**\n\n"
                f"**ಯೋಜನೆಯ ವಿವರ:**\n{loc['description']}\n\n"
                f"{benefits_part}"
                f"**ಯಾರು ಅರ್ಜಿ ಸಲ್ಲಿಸಬಹುದು (ಅರ್ಹತೆ):**\n{loc['eligibility']}\n\n"
                f"**{copy['heading'].format(scheme_name=loc['name'])}:**\n{doc_str}\n\n"
                f"**ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ವಿಧಾನ:**\n{apply_summary}\n\n"
                f"**ಅಧಿಕೃತ ಜಾಲತಾಣ:** {loc['source_url']}"
            )
        elif lang == "hi":
            benefits_part = f"**लाभ:**\n{loc['benefits']}\n\n" if loc.get("benefits") else ""
            return (
                f"**{loc['name']} – {loc['category']}**\n\n"
                f"**योजना का विवरण:**\n{loc['description']}\n\n"
                f"{benefits_part}"
                f"**पात्रता (कौन आवेदन कर सकता है):**\n{loc['eligibility']}\n\n"
                f"**{copy['heading'].format(scheme_name=loc['name'])}:**\n{doc_str}\n\n"
                f"**आवेदन कैसे करें:**\n{apply_summary}\n\n"
                f"**आधिकारिक वेबसाइट:** {loc['source_url']}"
            )
        elif lang == "ta":
            benefits_part = f"**நன்மைகள்:**\n{loc['benefits']}\n\n" if loc.get("benefits") else ""
            return (
                f"**{loc['name']} – {loc['category']}**\n\n"
                f"**திட்டத்தின் விவரம்:**\n{loc['description']}\n\n"
                f"{benefits_part}"
                f"**யார் விண்ணப்பிக்கலாம் (தகுதி):**\n{loc['eligibility']}\n\n"
                f"**{copy['heading'].format(scheme_name=loc['name'])}:**\n{doc_str}\n\n"
                f"**விண்ணப்பிக்கும் முறை:**\n{apply_summary}\n\n"
                f"**அதிகாரப்பூர்வ இணையதளம்:** {loc['source_url']}"
            )
        else:
            benefits_part = f"**Benefits:**\n{loc['benefits']}\n\n" if loc.get("benefits") else ""
            return (
                f"**{loc['name']} – {loc['category']}**\n\n"
                f"**What is it?**\n{loc['description']}\n\n"
                f"{benefits_part}"
                f"**Who can apply?**\n{loc['eligibility']}\n\n"
                f"**{copy['heading'].format(scheme_name=loc['name'])}:**\n{doc_str}\n\n"
                f"**How to apply:**\n{apply_summary}\n\n"
                f"**Official website:** {loc['source_url']}"
            )

    def describe_status(self) -> Dict[str, Any]:
        """Safe status for missing API keys. Never returns the key value."""
        provider = (settings.LLM_PROVIDER or "fallback").lower()
        has_key = bool((settings.LLM_API_KEY or "").strip())
        if provider == "ollama":
            return {
                "configured": True,
                "mode": "ollama",
                "model": settings.LLM_MODEL or "qwen2.5:7b",
                "message": "Local Ollama LLM provider is configured."
            }
        if provider in ("fallback", "none", "grounded"):
            return {
                "configured": False,
                "mode": "grounded_fallback",
                "model": "none",
                "message": "LLM provider is set to fallback. SevaAI will answer from verified government records only."
            }
        if not has_key:
            return {
                "configured": False,
                "mode": "grounded_fallback",
                "model": settings.LLM_MODEL,
                "message": (
                    f"LLM provider '{provider}' ({settings.LLM_MODEL}) has no LLM_API_KEY configured. "
                    "SevaAI is using the Grounded Conversational Fallback Engine from verified government records."
                )
            }
        return {
            "configured": True,
            "mode": provider,
            "model": settings.LLM_MODEL,
            "message": f"LLM provider '{provider}' ({settings.LLM_MODEL}) is configured."
        }


llm_engine = LLMEngine()
