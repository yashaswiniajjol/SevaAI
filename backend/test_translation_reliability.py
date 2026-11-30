import unittest
from types import SimpleNamespace
from unittest.mock import patch

from pipeline.llm import LLMEngine
from pipeline.translator import (
    MultilingualTranslator,
    TranslationOutcome,
    translator,
)
from pipeline.intent_recognizer import intent_recognizer
from routers.chat import ChatResponse, _reply_language, _translate_eligibility_result
from routers.schemes import _translate_scheme
from routers.translations import (
    InterfaceTranslationRequest,
    _interface_cache,
    _interface_warning_cache,
    _validate_interface_texts,
    translate_interface,
)
from fastapi import HTTPException


def make_scheme(**overrides):
    fields = {
        "id": 17,
        "name": "Unlisted Civic Support Scheme",
        "department": "Unlisted Department",
        "category": "Unlisted Category",
        "description": "Original description",
        "target_beneficiaries": "Original beneficiary text",
        "eligibility": "Original eligibility text",
        "eligibility_rules": {"max_income": 50000},
        "benefits": "Original benefits text",
        "documents": ["Unlisted Document"],
        "application_steps": "Original application steps",
        "application_mode": "Unlisted Mode",
        "application_location": "Unlisted Location",
        "official_source_url": "https://example.gov.in/apply",
        "source_domain": "example.gov.in",
        "last_fetched_at": None,
        "last_verified_at": None,
        "content_hash": "abc123",
        "verification_status": "approved",
        "is_demo_data": False,
    }
    fields.update(overrides)
    return SimpleNamespace(**fields)


class TranslationReliabilityTests(unittest.TestCase):
    def setUp(self):
        translator.translation_cache.clear()
        translator.translation_status_cache.clear()
        _interface_cache.clear()
        _interface_warning_cache.clear()

    def test_curated_scheme_benefits_translation_is_used(self):
        scheme = make_scheme(name="PM-KISAN")
        localized = translator.SCHEME_TRANSLATIONS["PM-KISAN"]["benefits"]["kn"]

        with patch.object(
            translator,
            "translate_from_english_with_status",
            side_effect=lambda text, language: TranslationOutcome(f"ಸ್ಥಳೀಯ: {text}", True),
        ):
            result = _translate_scheme(scheme, "kn")

        self.assertEqual(result["benefits"], localized)
        self.assertEqual(result["translation_warnings"], [])

    def test_required_documents_use_existing_civic_translation(self):
        with patch.object(
            translator,
            "translate_from_english_with_status",
            side_effect=lambda text, language: TranslationOutcome(f"ಸ್ಥಳೀಯ: {text}", True),
        ):
            result = _translate_scheme(make_scheme(documents=["Aadhaar Card"]), "kn")

        self.assertEqual(
            result["documents"],
            [translator.COMMON_CIVIC_TERMS["kn"]["Aadhaar Card"]],
        )
        self.assertEqual(result["translation_warnings"], [])

    def test_missing_structured_translation_uses_general_fallback(self):
        scheme = make_scheme()

        with patch.object(
            translator,
            "translate_from_english_with_status",
            side_effect=lambda text, language: TranslationOutcome(f"ಸ್ಥಳೀಯ: {text}", True),
        ) as general_translation:
            result = _translate_scheme(scheme, "kn")

        self.assertEqual(result["benefits"], "ಸ್ಥಳೀಯ: Original benefits text")
        self.assertEqual(result["application_steps"], "ಸ್ಥಳೀಯ: Original application steps")
        self.assertEqual(result["translation_warnings"], [])
        general_translation.assert_any_call("Original benefits text", "kn")
        general_translation.assert_any_call("Original application steps", "kn")

    def test_new_scheme_eligibility_and_application_steps_translate_for_all_languages(self):
        scheme = make_scheme(
            description="Official scheme description",
            eligibility="Official eligibility criteria",
            application_steps="Official application procedure",
            eligibility_rules={"max_income": 50000},
        )
        original_rules = dict(scheme.eligibility_rules)

        with patch.object(
            translator,
            "translate_from_english_with_status",
            side_effect=lambda text, language: TranslationOutcome(
                f"{language}: {text}",
                True,
            ),
        ):
            for language in translator.SUPPORTED_LANGUAGES:
                if language == "en":
                    continue
                with self.subTest(language=language):
                    result = _translate_scheme(scheme, language)
                    self.assertEqual(
                        result["description"],
                        f"{language}: Official scheme description",
                    )
                    self.assertEqual(
                        result["eligibility"],
                        f"{language}: Official eligibility criteria",
                    )
                    self.assertEqual(
                        result["application_steps"],
                        f"{language}: Official application procedure",
                    )
                    self.assertEqual(result["eligibility_rules"], original_rules)
                    self.assertEqual(result["translation_warnings"], [])

    def test_dynamic_languages_translate_standard_education_options(self):
        scheme = make_scheme(
            eligibility_rules={"education_status": ["higher_education", "college"]}
        )

        with patch.object(
            translator,
            "translate_from_english_with_status",
            side_effect=lambda text, language: TranslationOutcome(
                f"{language}: {text}",
                True,
            ),
        ):
            for language in ("te", "ml", "mr", "pa"):
                with self.subTest(language=language):
                    result = _translate_scheme(scheme, language)
                    self.assertEqual(
                        result["eligibility_option_labels"],
                        {
                            "higher_education": f"{language}: higher education",
                            "college": f"{language}: college",
                        },
                    )

    def test_new_eligibility_options_get_display_translation_without_changing_rules(self):
        scheme = make_scheme(
            eligibility_rules={"education_status": ["doctoral_research"]}
        )
        original_rules = dict(scheme.eligibility_rules)

        with patch.object(
            translator,
            "translate_from_english_with_status",
            side_effect=lambda text, language: TranslationOutcome(
                f"ಸ್ಥಳೀಯ: {text}",
                True,
            ),
        ) as general_translation:
            result = _translate_scheme(scheme, "kn")

        self.assertEqual(
            result["eligibility_option_labels"],
            {"doctoral_research": "ಸ್ಥಳೀಯ: doctoral research"},
        )
        self.assertEqual(result["eligibility_rules"], original_rules)
        general_translation.assert_any_call("doctoral research", "kn")

    def test_translation_service_failure_retains_source_and_marks_incomplete(self):
        local_translator = MultilingualTranslator()
        source = "Annual family income is limited to 50000 rupees."

        with patch.object(local_translator, "_translate_gtx_api", return_value=""), patch.object(
            local_translator,
            "_translate_google_lib",
            return_value="",
        ), patch.object(
            local_translator,
            "_translate_mymemory_lib",
            return_value="",
        ):
            outcome = local_translator.translate_from_english_with_status(source, "kn")

        self.assertEqual(outcome.text, source)
        self.assertFalse(outcome.complete)

    def test_failed_primary_translation_uses_secondary_provider_for_long_steps(self):
        local_translator = MultilingualTranslator()
        source = "Step 1: Prepare documents and submit the application. " * 20

        with patch.object(local_translator, "_translate_gtx_api", return_value=""), patch.object(
            local_translator,
            "_translate_google_lib",
            return_value="ಹಂತ 1: ದಾಖಲೆಗಳನ್ನು ಸಿದ್ಧಪಡಿಸಿ ಅರ್ಜಿಯನ್ನು ಸಲ್ಲಿಸಿ.",
        ) as secondary:
            outcome = local_translator.translate_from_english_with_status(source, "kn")

        self.assertTrue(outcome.complete)
        self.assertIn("ದಾಖಲೆಗಳನ್ನು", outcome.text)
        self.assertGreater(secondary.call_count, 1)
        self.assertLessEqual(
            max(len(call.args[0]) for call in secondary.call_args_list),
            500,
        )

    def test_translation_completeness_allows_english_portal_and_document_names(self):
        source = (
            "Submit the completed application through JanSamarth or Stand-Up Mitra. "
            "Upload PAN Card, Voter ID, and Passport."
        )
        translated = (
            "ಭರ್ತಿ ಮಾಡಿದ ಅರ್ಜಿಯನ್ನು JanSamarth ಅಥವಾ Stand-Up Mitra ಮೂಲಕ ಸಲ್ಲಿಸಿ. "
            "PAN Card, Voter ID ಮತ್ತು Passport ಅನ್ನು ಅಪ್‌ಲೋಡ್ ಮಾಡಿ."
        )

        self.assertTrue(
            MultilingualTranslator()._translation_chunk_is_complete(
                source,
                translated,
                "kn",
            )
        )

    def test_translation_completeness_rejects_mostly_english_output(self):
        source = "Submit the completed application through the official government portal."
        translated = (
            "Submit the completed application through the official government portal. "
            "ಅರ್ಜಿ ಸಲ್ಲಿಸಿ."
        )

        self.assertFalse(
            MultilingualTranslator()._translation_chunk_is_complete(
                source,
                translated,
                "kn",
            )
        )

    def test_partial_civic_term_replacement_continues_to_full_translation(self):
        local_translator = MultilingualTranslator()
        source = "Please upload Aadhaar Card through the official portal."
        translated = "ದಯವಿಟ್ಟು ಆಧಾರ್ ಕಾರ್ಡ್ ಅನ್ನು ಅಧಿಕೃತ ಪೋರ್ಟಲ್ ಮೂಲಕ ಅಪ್‌ಲೋಡ್ ಮಾಡಿ."
        structured = local_translator._translate_structured_content(source, "kn")

        self.assertNotEqual(structured, source)
        self.assertFalse(
            local_translator._translation_chunk_is_complete(source, structured, "kn")
        )

        with patch.object(
            local_translator,
            "_translate_gtx_api",
            return_value=translated,
        ) as primary:
            outcome = local_translator.translate_from_english_with_status(source, "kn")

        self.assertTrue(outcome.complete)
        self.assertEqual(outcome.text, translated)
        primary.assert_called_once()

    def test_scheme_serializer_reports_incomplete_translation(self):
        source = "Original benefits text"

        with patch.object(
            translator,
            "translate_from_english_with_status",
            side_effect=lambda text, language: TranslationOutcome(text, False),
        ):
            result = _translate_scheme(make_scheme(), "ta")

        self.assertEqual(result["benefits"], source)
        self.assertEqual(result["eligibility"], "Original eligibility text")
        self.assertEqual(result["application_steps"], "Original application steps")
        self.assertEqual(result["translation_warnings"], [translator.TRANSLATION_WARNING_MESSAGES["ta"]])

    def test_general_translation_preserves_urls_numbers_and_scheme_ids(self):
        local_translator = MultilingualTranslator()
        source = "Income is ₹50,000. Apply at https://example.gov.in PM-KISAN."
        translated_chunk = (
            "வருமானம் __URL_PLACEHOLDER_0__. "
            "__URL_PLACEHOLDER_1__ __URL_PLACEHOLDER_2__."
        )

        with patch.object(local_translator, "_translate_gtx_api", return_value=translated_chunk):
            outcome = local_translator.translate_from_english_with_status(source, "ta")

        self.assertTrue(outcome.complete)
        self.assertIn("₹50,000", outcome.text)
        self.assertIn("https://example.gov.in", outcome.text)
        self.assertIn("PM-KISAN", outcome.text)

    def test_corrupted_protected_value_placeholder_falls_back_to_source_text(self):
        local_translator = MultilingualTranslator()
        source = "The grant is ₹50,000 and applications close on 31 March 2031."

        with patch.object(
            local_translator,
            "_translate_gtx_api",
            return_value="ಅನುದಾನವು __0__ ಮತ್ತು ಅರ್ಜಿಗಳು ಮುಕ್ತಾಯಗೊಳ್ಳುತ್ತವೆ.",
        ), patch.object(
            local_translator,
            "_translate_google_lib",
            return_value="",
        ), patch.object(
            local_translator,
            "_translate_mymemory_lib",
            return_value="",
        ):
            outcome = local_translator.translate_from_english_with_status(source, "kn")

        self.assertEqual(outcome.text, source)
        self.assertFalse(outcome.complete)

    def test_eligibility_translation_failure_adds_warning_without_changing_status(self):
        source = "Applicant must reside in Karnataka."
        warnings = []

        with patch.object(
            translator,
            "translate_from_english_with_status",
            return_value=TranslationOutcome(source, False),
        ):
            result = _translate_eligibility_result(
                {
                    "status": "UNKNOWN",
                    "matched_criteria": [],
                    "unmatched_criteria": [],
                    "missing_criteria": [source],
                },
                "ta",
                warnings,
            )

        self.assertEqual(result["status"], "UNKNOWN")
        self.assertEqual(result["missing_criteria"], [source])
        self.assertEqual(warnings, [translator.TRANSLATION_WARNING_MESSAGES["ta"]])

    def test_llm_dynamic_fallback_reports_original_english(self):
        engine = LLMEngine()
        source = "Additional supporting information"
        warnings = []

        with patch.object(engine, "describe_status", return_value={"configured": False}), patch.object(
            translator,
            "translate_from_english_with_status",
            return_value=TranslationOutcome(source, False),
        ):
            localized = engine._localize_text_dynamic(source, "hi", warnings)

        self.assertEqual(localized, source)
        self.assertEqual(warnings, [translator.TRANSLATION_WARNING_MESSAGES["hi"]])

    def test_chat_response_serializes_additive_warning_field(self):
        response = ChatResponse(
            answer="Answer",
            language="en",
            original_query="Question",
            pii_scrubbed=False,
            detected_pii={},
            sources=[],
            retrieval_sufficient=True,
            top_similarity=0.8,
            translation_warnings=["Warning"],
        )

        self.assertEqual(response.model_dump()["translation_warnings"], ["Warning"])

    def test_successful_translation_has_no_warning(self):
        local_translator = MultilingualTranslator()
        outcome = local_translator.translate_from_english_with_status("Aadhaar Card", "kn")

        self.assertTrue(outcome.complete)
        self.assertEqual(outcome.text, translator.COMMON_CIVIC_TERMS["kn"]["Aadhaar Card"])

    def test_legacy_chat_response_fields_remain_compatible(self):
        response = ChatResponse(
            answer="Answer",
            language="en",
            original_query="Question",
            pii_scrubbed=False,
            detected_pii={},
            sources=[],
            retrieval_sufficient=True,
            top_similarity=0.8,
        )

        self.assertEqual(response.translation_warnings, [])
        result = _translate_scheme(make_scheme(), "en")
        self.assertEqual(result["id"], 17)
        self.assertEqual(result["official_source_url"], "https://example.gov.in/apply")
        self.assertEqual(result["eligibility_rules"], {"max_income": 50000})

    def test_all_supported_languages_have_localized_warning_messages(self):
        self.assertEqual(
            set(translator.SUPPORTED_LANGUAGES),
            {"en", "kn", "hi", "ta", "te", "ml", "mr", "pa"},
        )
        for language in translator.SUPPORTED_LANGUAGES:
            warnings = []
            translator.add_translation_warning(warnings, language)
            translator.add_translation_warning(warnings, language)
            self.assertEqual(warnings, [translator.TRANSLATION_WARNING_MESSAGES[language]])

    def test_new_indic_scripts_are_detected_and_marathi_respects_ui_language(self):
        self.assertEqual(intent_recognizer.detect_script_language("నమస్కారం"), "te")
        self.assertEqual(intent_recognizer.detect_script_language("നമസ്കാരം"), "ml")
        self.assertEqual(intent_recognizer.detect_script_language("नमस्कार"), "hi")
        self.assertEqual(intent_recognizer.detect_script_language("ਸਤ ਸ੍ਰੀ ਅਕਾਲ"), "pa")
        self.assertEqual(_reply_language("नमस्कार", "mr"), "mr")

    def test_interface_translation_rejects_unrecognized_text_sets(self):
        with self.assertRaises(HTTPException) as raised:
            _validate_interface_texts({"arbitrary": "arbitrary text"})
        self.assertEqual(raised.exception.status_code, 400)

    def test_interface_translations_support_all_four_new_languages(self):
        samples = {
            "te": "తెలుగు",
            "ml": "മലയാളം",
            "mr": "मराठी",
            "pa": "ਪੰਜਾਬੀ",
        }
        with patch("routers.translations._validate_interface_texts"):
            for language, translated in samples.items():
                with self.subTest(language=language), patch.object(
                    translator,
                    "translate_from_english_with_status",
                    return_value=TranslationOutcome(
                        f"__UI_TEXT_000__\n{translated}",
                        True,
                    ),
                ):
                    result = translate_interface(
                        InterfaceTranslationRequest(
                            language=language,
                            texts={"label": "Language"},
                        )
                    )

                self.assertEqual(result["translations"], {"label": translated})
                self.assertEqual(result["translation_warnings"], [])

    def test_interface_translation_failure_retains_english_and_warns(self):
        original = "__UI_TEXT_000__\nLanguage"
        with patch("routers.translations._validate_interface_texts"), patch.object(
            translator,
            "translate_from_english_with_status",
            return_value=TranslationOutcome(original, False),
        ):
            result = translate_interface(
                InterfaceTranslationRequest(
                    language="ml",
                    texts={"label": "Language"},
                )
            )

        self.assertEqual(result["translations"], {"label": "Language"})
        self.assertEqual(
            result["translation_warnings"],
            [translator.TRANSLATION_WARNING_MESSAGES["ml"]],
        )

    def test_new_language_fallback_retains_english_and_warns_on_failure(self):
        engine = LLMEngine()
        source = "Official scheme information"
        warnings = []

        with patch.object(
            engine,
            "_generate_fallback_grounded_answer_base",
            return_value=source,
        ), patch.object(
            translator,
            "translate_from_english_with_status",
            return_value=TranslationOutcome(source, False),
        ):
            result = engine._generate_fallback_grounded_answer(
                query="scheme",
                retrieved_context=[],
                eligibility_result=None,
                target_language="te",
                translation_warnings=warnings,
            )

        self.assertEqual(result, source)
        self.assertEqual(warnings, [translator.TRANSLATION_WARNING_MESSAGES["te"]])


if __name__ == "__main__":
    unittest.main()
