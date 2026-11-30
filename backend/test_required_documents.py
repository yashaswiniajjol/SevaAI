import unittest
from unittest.mock import patch

from pipeline.document_utils import DOCUMENT_FOLLOWUP_TEXT, normalize_document_names
from pipeline.llm import LLMEngine
from pipeline.translator import translator
from routers.chat import (
    ChatResponse,
    SourceCitation,
    _render_scheme_followup,
    _scheme_source_citation,
)


class RequiredDocumentsTests(unittest.TestCase):
    def test_chat_followup_lists_only_supplied_strings_neutrally(self):
        answer = _render_scheme_followup(
            {
                "scheme_name": "Example Scheme",
                "documents": ["Aadhaar Card", "Bank Passbook"],
                "source_url": "https://example.gov.in/scheme",
            },
            "documents",
            "en",
        )

        self.assertIn("Documents listed for Example Scheme", answer)
        self.assertIn("- Aadhaar Card", answer)
        self.assertIn("- Bank Passbook", answer)
        self.assertNotIn("Required Documents for", answer)
        self.assertIn("not separately verified", answer)
        self.assertIn("https://example.gov.in/scheme", answer)

    def test_empty_chat_document_list_does_not_invent_defaults(self):
        answer = _render_scheme_followup(
            {
                "scheme_name": "Example Scheme",
                "documents": [],
                "source_url": "https://example.gov.in/scheme",
            },
            "documents",
            "en",
        )

        self.assertIn(DOCUMENT_FOLLOWUP_TEXT["en"]["no_list"], answer)
        self.assertNotIn("Aadhaar", answer)
        self.assertNotIn("identification proof", answer)
        self.assertIn("https://example.gov.in/scheme", answer)

    def test_chat_document_followup_ignores_invalid_entries_safely(self):
        answer = _render_scheme_followup(
            {
                "scheme_name": "Example Scheme",
                "documents": ["Listed document", {"name": "unverified object"}],
                "source_url": "https://example.gov.in/scheme",
            },
            "documents",
            "en",
        )

        self.assertIn("- Listed document", answer)
        self.assertNotIn("unverified object", answer)
        self.assertIn(DOCUMENT_FOLLOWUP_TEXT["en"]["invalid_entries"], answer)

    def test_llm_document_fallback_does_not_invent_aadhaar(self):
        engine = LLMEngine()
        answer = engine._generate_fallback_grounded_answer(
            query="Which documents do I need?",
            retrieved_context=[{
                "scheme_name": "Example Scheme",
                "documents": [],
                "source_url": "https://example.gov.in/scheme",
            }],
            eligibility_result=None,
            target_language="en",
            intent="DOCUMENT_ENQUIRY",
        )

        self.assertIn(DOCUMENT_FOLLOWUP_TEXT["en"]["no_list"], answer)
        self.assertNotIn("Aadhaar", answer)
        self.assertIn("https://example.gov.in/scheme", answer)

    def test_llm_document_fallback_displays_only_string_entries(self):
        engine = LLMEngine()
        answer = engine._generate_fallback_grounded_answer(
            query="Which documents do I need?",
            retrieved_context=[{
                "scheme_name": "Example Scheme",
                "documents": ["Listed document", {"name": "unverified object"}],
                "source_url": "https://example.gov.in/scheme",
            }],
            eligibility_result=None,
            target_language="en",
            intent="DOCUMENT_ENQUIRY",
        )

        self.assertIn("- Listed document", answer)
        self.assertNotIn("unverified object", answer)
        self.assertIn(DOCUMENT_FOLLOWUP_TEXT["en"]["invalid_entries"], answer)

    def test_approval_and_dates_are_scheme_level_citation_metadata_only(self):
        scheme = {
            "scheme_name": "Example Scheme",
            "department": "Example Department",
            "source_url": "https://example.gov.in/scheme",
            "verification_status": "approved",
            "last_verified_at": "2026-10-01",
            "documents": ["Listed document"],
        }

        citation = _scheme_source_citation(scheme)
        answer = _render_scheme_followup(scheme, "documents", "en")

        self.assertEqual(citation.verification_status, "approved")
        self.assertEqual(citation.last_verified_at, "2026-10-01")
        self.assertIn("not separately verified", answer)
        self.assertNotIn("Mandatory", answer)

    def test_missing_citation_metadata_is_not_fabricated(self):
        citation = _scheme_source_citation({
            "scheme_name": "Example Scheme",
            "department": "Example Department",
            "source_url": "https://example.gov.in/scheme",
        })

        self.assertEqual(citation.verification_status, "unknown")
        self.assertEqual(citation.last_verified_at, "N/A")

    def test_non_string_document_entries_are_filtered_and_reported(self):
        names, has_invalid_entries = normalize_document_names(
            ["Document A", 17, {"name": "Document B"}, ""]
        )

        self.assertEqual(names, ["Document A"])
        self.assertTrue(has_invalid_entries)
        self.assertEqual(normalize_document_names("Single document"), (["Single document"], False))
        self.assertEqual(normalize_document_names(None), ([], False))

    def test_supported_languages_have_document_copy(self):
        self.assertEqual(set(DOCUMENT_FOLLOWUP_TEXT), {"en", "kn", "hi", "ta"})
        for copy in DOCUMENT_FOLLOWUP_TEXT.values():
            self.assertTrue(copy["heading"])
            self.assertTrue(copy["no_list"])
            self.assertTrue(copy["status_note"])

    def test_structured_translation_uses_neutral_document_heading(self):
        sources = (
            "**Required Documents for Example Scheme**",
            "**Documents listed for Example Scheme**",
        )
        localized_labels = {
            "kn": "ಪಟ್ಟಿ",
            "hi": "सूचीबद्ध",
            "ta": "பட்டியலிடப்பட்ட",
        }
        for source in sources:
            for language in ("kn", "hi", "ta"):
                translated = translator._translate_structured_content(source, language)
                self.assertIn("Example Scheme", translated)
                self.assertNotIn("Required Documents", translated)
                self.assertIn(localized_labels[language], translated)

    def test_legacy_rag_document_heading_is_neutralized_in_llm_prompt(self):
        engine = LLMEngine()
        chunk = {
            "scheme_name": "Example Scheme",
            "section": "Documents",
            "content": "Scheme Name: Example Scheme\nRequired Documents Checklist: Listed item",
            "source_url": "https://example.gov.in/scheme",
            "verification_status": "approved",
        }

        with patch.object(
            engine,
            "_call_configured_llm",
            side_effect=lambda _system_prompt, user_prompt: user_prompt,
        ):
            prompt = engine.generate_response(
                query="Show scheme documents",
                retrieved_context=[chunk],
                target_language="en",
            )

        self.assertIn("Documents listed in scheme information: Listed item", prompt)
        self.assertNotIn("Required Documents Checklist", prompt)

    def test_legacy_document_chunk_remains_readable_without_requirement_claim(self):
        engine = LLMEngine()
        localized = engine.get_localized_scheme_content(
            {
                "name": "Example Scheme",
                "sections": {
                    "Documents": "Scheme Name: Example Scheme\nRequired Documents Checklist: Listed item, Another item"
                },
            }
        )

        self.assertEqual(localized["documents"], ["Listed item", "Another item"])

    def test_chat_response_and_citation_api_fields_remain_compatible(self):
        citation = SourceCitation(
            scheme_name="Example Scheme",
            department="Example Department",
            source_url="https://example.gov.in/scheme",
            verification_status="unknown",
            last_verified_at="N/A",
        )
        response = ChatResponse(
            answer="Answer",
            language="en",
            original_query="Question",
            pii_scrubbed=False,
            detected_pii={},
            sources=[citation],
            retrieval_sufficient=True,
            top_similarity=0.8,
        )

        serialized = response.model_dump()
        self.assertEqual(
            set(citation.model_dump()),
            {"scheme_name", "department", "source_url", "verification_status", "last_verified_at"},
        )
        self.assertEqual(serialized["sources"][0]["source_url"], "https://example.gov.in/scheme")
        self.assertEqual(serialized["translation_warnings"], [])


if __name__ == "__main__":
    unittest.main()
