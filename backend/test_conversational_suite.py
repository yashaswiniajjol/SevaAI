"""
Conversational and multilingual acceptance tests for SevaAI.
Coverage includes:
1. "Hi" receives a friendly greeting.
2. "Hello" does not trigger a scheme search.
3. Kannada greetings receive Kannada responses.
4. Hindi greetings receive Hindi responses.
5. Tamil greetings receive Tamil responses.
6. Common transliterated greetings are recognized.
7. "Thank you" receives an appropriate response.
8. A scheme question uses the government knowledge base.
9. Follow-up questions retain relevant conversation context.
10. The user is not repeatedly asked for information already given.
11. Eligibility results distinguish unknown information from failure.
12. Unsupported claims are not presented as verified facts.
13. Translation rate limits do not crash the backend.
14. Failed translation does not duplicate chunks.
15. A missing LLM API key produces a clear, safe error.
16. Voice failures do not prevent text chat from working.
17. Existing scheme, eligibility, document, and service-centre functionality remains operational.
"""

import sys
import os
import unittest
import uuid
from unittest.mock import patch, MagicMock

# Fix Windows console UTF-8 output
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding='utf-8')

from fastapi.testclient import TestClient
from main import app
from database.database import SessionLocal
from pipeline.intent_recognizer import intent_recognizer
from pipeline.conversational_templates import conversational_templates
from pipeline.conversation_manager import conversation_manager
from pipeline.translator import translator
from pipeline.eligibility_engine import eligibility_engine
from pipeline.rag import rag_pipeline
from pipeline.llm import llm_engine

client = TestClient(app)


class TestSevaAIConversationalSuite(unittest.TestCase):

    def test_general_and_grounded_prompts_support_contextual_followups(self):
        instruction = "ask at most one focused follow-up question at a time"
        self.assertIn(instruction, llm_engine.get_system_prompt("en").lower())

        with patch.object(
            llm_engine,
            "_call_configured_llm",
            return_value="I can help with that.",
        ) as call_llm:
            response = llm_engine.generate_general_response(
                query="What should I do next?",
                conversation_history=[
                    {"role": "user", "text": "I am looking for a scholarship."},
                    {"role": "assistant", "text": "What course are you studying?"},
                ],
                target_language="en",
            )

        self.assertEqual(response, "I can help with that.")
        system_prompt, user_prompt = call_llm.call_args.args
        self.assertIn(instruction, system_prompt.lower())
        self.assertIn("I am looking for a scholarship.", user_prompt)
        self.assertIn("What course are you studying?", user_prompt)

    # ---------------------------------------------------------
    # Case 1: "Hi" receives a friendly greeting
    # ---------------------------------------------------------
    def test_01_hi_receives_friendly_greeting(self):
        resp = client.post("/api/chat", json={"message": "Hi", "language": "en"})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data.get("intent"), "greeting")
        self.assertIn("Hello! 😊 Welcome to SevaAI", data.get("reply", ""))
        self.assertIn("explore government schemes", data.get("reply", ""))

    # ---------------------------------------------------------
    # Case 2: "Hello" does not trigger a scheme search
    # ---------------------------------------------------------
    def test_02_hello_does_not_trigger_scheme_search(self):
        resp = client.post("/api/chat", json={"message": "Hello", "language": "en"})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data.get("intent"), "greeting")
        self.assertFalse(data.get("grounded_scheme_used"), "Greeting should not trigger RAG scheme search")
        self.assertEqual(len(data.get("official_sources", [])), 0)

    # ---------------------------------------------------------
    # Case 3: Kannada greetings receive Kannada responses
    # ---------------------------------------------------------
    def test_03_kannada_greetings_receive_kannada_response(self):
        # Explicit kn language mode
        resp_kn = client.post("/api/chat", json={"message": "ನಮಸ್ಕಾರ", "language": "kn"})
        self.assertEqual(resp_kn.status_code, 200)
        data_kn = resp_kn.json()
        self.assertEqual(data_kn.get("intent"), "greeting")
        self.assertIn("ನಮಸ್ಕಾರ! 😊", data_kn.get("reply", ""))
        self.assertIn("ಸ್ವಾಗತ", data_kn.get("reply", ""))

        # Auto-detected native script even if default "en" was sent
        resp_auto = client.post("/api/chat", json={"message": "ನಮಸ್ಕಾರ", "language": "en"})
        self.assertEqual(resp_auto.status_code, 200)
        data_auto = resp_auto.json()
        self.assertEqual(data_auto.get("intent"), "greeting")
        self.assertIn("ನಮಸ್ಕಾರ! 😊", data_auto.get("reply", ""))
        self.assertIn("ಸ್ವಾಗತ", data_auto.get("reply", ""))

    # ---------------------------------------------------------
    # Case 4: Hindi greetings receive Hindi responses
    # ---------------------------------------------------------
    def test_04_hindi_greetings_receive_hindi_response(self):
        # Explicit hi mode
        resp_hi = client.post("/api/chat", json={"message": "नमस्ते", "language": "hi"})
        self.assertEqual(resp_hi.status_code, 200)
        data_hi = resp_hi.json()
        self.assertEqual(data_hi.get("intent"), "greeting")
        self.assertIn("नमस्ते! 😊", data_hi.get("reply", ""))
        self.assertIn("स्वागत", data_hi.get("reply", ""))

        # Auto-detected native script even if "en" was sent
        resp_auto = client.post("/api/chat", json={"message": "नमस्ते", "language": "en"})
        self.assertEqual(resp_auto.status_code, 200)
        data_auto = resp_auto.json()
        self.assertEqual(data_auto.get("intent"), "greeting")
        self.assertIn("नमस्ते! 😊", data_auto.get("reply", ""))
        self.assertIn("स्वागत", data_auto.get("reply", ""))

    # ---------------------------------------------------------
    # Case 5: Tamil greetings receive Tamil responses
    # ---------------------------------------------------------
    def test_05_tamil_greetings_receive_tamil_response(self):
        # Explicit ta mode
        resp_ta = client.post("/api/chat", json={"message": "வணக்கம்", "language": "ta"})
        self.assertEqual(resp_ta.status_code, 200)
        data_ta = resp_ta.json()
        self.assertEqual(data_ta.get("intent"), "greeting")
        self.assertIn("வணக்கம்! 😊", data_ta.get("reply", ""))
        self.assertIn("வரவேற்கிறோம்", data_ta.get("reply", ""))

        # Auto-detected native script
        resp_auto = client.post("/api/chat", json={"message": "வணக்கம்", "language": "en"})
        self.assertEqual(resp_auto.status_code, 200)
        data_auto = resp_auto.json()
        self.assertEqual(data_auto.get("intent"), "greeting")
        self.assertIn("வணக்கம்! 😊", data_auto.get("reply", ""))
        self.assertIn("வரவேற்கிறோம்", data_auto.get("reply", ""))

    # ---------------------------------------------------------
    # Case 6: Common transliterated greetings are recognized
    # ---------------------------------------------------------
    def test_06_common_transliterated_greetings_recognized(self):
        # Kannada transliteration
        resp_kn = client.post("/api/chat", json={"message": "namaskara", "language": "kn"})
        self.assertEqual(resp_kn.status_code, 200)
        self.assertEqual(resp_kn.json().get("intent"), "greeting")
        self.assertIn("ನಮಸ್ಕಾರ! 😊", resp_kn.json().get("reply", ""))
        self.assertIn("ಸ್ವಾಗತ", resp_kn.json().get("reply", ""))

        # Hindi transliteration
        resp_hi = client.post("/api/chat", json={"message": "namaste", "language": "hi"})
        self.assertEqual(resp_hi.status_code, 200)
        self.assertEqual(resp_hi.json().get("intent"), "greeting")
        self.assertIn("नमस्ते! 😊", resp_hi.json().get("reply", ""))
        self.assertIn("स्वागत", resp_hi.json().get("reply", ""))

        # Tamil transliteration
        resp_ta = client.post("/api/chat", json={"message": "vanakkam", "language": "ta"})
        self.assertEqual(resp_ta.status_code, 200)
        self.assertEqual(resp_ta.json().get("intent"), "greeting")
        self.assertIn("வணக்கம்! 😊", resp_ta.json().get("reply", ""))
        self.assertIn("வரவேற்கிறோம்", resp_ta.json().get("reply", ""))

    # ---------------------------------------------------------
    # Case 7: "Thank you" receives an appropriate response
    # ---------------------------------------------------------
    def test_07_thank_you_receives_appropriate_response(self):
        # English
        resp_en = client.post("/api/chat", json={"message": "Thank you.", "language": "en"})
        self.assertEqual(resp_en.status_code, 200)
        data_en = resp_en.json()
        self.assertEqual(data_en.get("intent"), "gratitude")
        self.assertIn("You're very welcome! 😊", data_en.get("reply", ""))

        # Kannada
        resp_kn = client.post("/api/chat", json={"message": "ಧನ್ಯವಾದಗಳು", "language": "kn"})
        self.assertEqual(resp_kn.status_code, 200)
        data_kn = resp_kn.json()
        self.assertEqual(data_kn.get("intent"), "gratitude")
        self.assertTrue("ಸ್ವಾಗತ" in data_kn.get("reply", "") or "ಧನ್ಯವಾದ" in data_kn.get("reply", ""))

        # Hindi
        resp_hi = client.post("/api/chat", json={"message": "धन्यवाद", "language": "hi"})
        self.assertEqual(resp_hi.status_code, 200)
        data_hi = resp_hi.json()
        self.assertEqual(data_hi.get("intent"), "gratitude")
        self.assertTrue("धन्यवाद" in data_hi.get("reply", "") or "स्वागत" in data_hi.get("reply", ""))

        # Tamil
        resp_ta = client.post("/api/chat", json={"message": "நன்றி", "language": "ta"})
        self.assertEqual(resp_ta.status_code, 200)
        data_ta = resp_ta.json()
        self.assertEqual(data_ta.get("intent"), "gratitude")
        self.assertTrue("மகிழ்ச்சி" in data_ta.get("reply", "") or "நன்றி" in data_ta.get("reply", ""))

    # ---------------------------------------------------------
    # Case 8: A scheme question uses the government knowledge base
    # ---------------------------------------------------------
    def test_08_scheme_question_uses_government_knowledge_base(self):
        resp = client.post("/api/chat", json={
            "message": "What is PM-KISAN scheme and who qualifies?",
            "language": "en"
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data.get("grounded_scheme_used"), "Factual question must use government knowledge base")
        self.assertGreater(len(data.get("official_sources", [])), 0)
        # Verify source domain is an allowed official portal
        sources = [s.get("source_url", "") for s in data.get("official_sources", [])]
        self.assertTrue(any(".gov.in" in s or ".nic.in" in s for s in sources))
        # Answer contains structured verified facts
        self.assertIn("PM-KISAN", data.get("reply", ""))

    # ---------------------------------------------------------
    # Case 9: Follow-up questions retain relevant conversation context
    # ---------------------------------------------------------
    def test_09_follow_up_questions_retain_conversation_context(self):
        session_id = f"test-session-multi-turn-09-{uuid.uuid4().hex}"

        def deterministic_general_response(query, conversation_history, target_language):
            if query.strip() == "Karnataka.":
                previous_user_messages = [
                    item.get("text", "")
                    for item in conversation_history
                    if item.get("role") == "user"
                ]
                self.assertIn("My father is a farmer.", previous_user_messages)
                return "Thanks for confirming Karnataka. How much land does he own?"
            return None

        # Turn 1: Farmer mentions father is a farmer
        with patch.object(
            llm_engine,
            "generate_general_response",
            side_effect=deterministic_general_response,
        ):
            resp1 = client.post("/api/chat", json={
                "session_id": session_id,
                "message": "My father is a farmer.",
                "language": "en"
            })
            self.assertEqual(resp1.status_code, 200)
            data1 = resp1.json()
            self.assertIn("state", data1.get("reply", "").lower(), "Assistant should ask for state")
            session_id = data1["session_id"]

            # Turn 2: Citizen replies with state "Karnataka"
            resp2 = client.post("/api/chat", json={
                "session_id": session_id,
                "message": "Karnataka.",
                "language": "en"
            })
            self.assertEqual(resp2.status_code, 200)
            data2 = resp2.json()
            self.assertIn("land", data2.get("reply", "").lower(), "Assistant should ask for land ownership")
            session_id = data2["session_id"]

            # Turn 3: Citizen provides land details: "He owns two acres."
            resp3 = client.post("/api/chat", json={
                "session_id": session_id,
                "message": "He owns two acres.",
                "language": "en"
            })
            self.assertEqual(resp3.status_code, 200)
            data3 = resp3.json()
        self.assertTrue(data3.get("grounded_scheme_used"), "Should retrieve schemes based on retained context")
        reply_lower = data3.get("reply", "").lower()
        self.assertTrue("pm-kisan" in reply_lower or "farmer" in reply_lower or "scheme" in reply_lower)

    # ---------------------------------------------------------
    # Case 10: The user is not repeatedly asked for information already given
    # ---------------------------------------------------------
    def test_10_user_not_repeatedly_asked_for_information_already_given(self):
        session_id = f"test-session-multi-turn-10-{uuid.uuid4().hex}"

        # User provides both occupation AND state in one message
        resp1 = client.post("/api/chat", json={
            "session_id": session_id,
            "message": "My father is a farmer in Karnataka.",
            "language": "en"
        })
        self.assertEqual(resp1.status_code, 200)
        reply1 = resp1.json().get("reply", "").lower()
        # Should NOT ask "which state does your father live in" since Karnataka was already given
        self.assertNotIn("which state", reply1)
        # Should ask for land ownership
        self.assertIn("land", reply1)

    # ---------------------------------------------------------
    # Case 11: Eligibility results distinguish unknown information from failure
    # ---------------------------------------------------------
    def test_11_eligibility_distinguishes_unknown_from_failure(self):
        rules = {
            "occupation": ["farmer"],
            "land_holding_required": True,
            "max_land_holding_hectares": 2.0,
            "disqualify_taxpayer": True
        }

        # Subcase A: Missing info -> UNKNOWN
        profile_unknown = {
            "occupation": "farmer",
            # has_land missing
            "is_taxpayer": False
        }
        res_unknown = eligibility_engine.evaluate(profile_unknown, rules)
        self.assertEqual(res_unknown["status"], "UNKNOWN")
        self.assertGreater(len(res_unknown["missing_criteria"]), 0)

        # Subcase B: Specific criterion violated -> NOT_MATCHED (failure)
        profile_disqualified = {
            "occupation": "farmer",
            "has_land": True,
            "land_holding_hectares": 1.0,
            "is_taxpayer": True  # Explicitly disqualified
        }
        res_disqualified = eligibility_engine.evaluate(profile_disqualified, rules)
        self.assertEqual(res_disqualified["status"], "NOT_MATCHED")
        self.assertGreater(len(res_disqualified["unmatched_criteria"]), 0)

        # Subcase C: Satisfies all conditions -> MATCHED
        profile_matched = {
            "occupation": "farmer",
            "has_land": True,
            "land_holding_hectares": 1.5,
            "is_taxpayer": False
        }
        res_matched = eligibility_engine.evaluate(profile_matched, rules)
        self.assertEqual(res_matched["status"], "MATCHED")

    # ---------------------------------------------------------
    # Case 12: Unsupported claims are not presented as verified facts
    # ---------------------------------------------------------
    def test_12_unsupported_claims_not_presented_as_verified_facts(self):
        db = SessionLocal()
        try:
            # Query about completely fabricated scheme
            unsupported_query = "Can I get 1 crore rupee subsidy for buying personal submarine?"
            res = rag_pipeline.retrieve(
                query=unsupported_query,
                db=db,
                threshold=0.60
            )
            # RAG must flag as insufficient
            self.assertFalse(res["is_sufficient"])

            # Generation must decline and guide to official portal
            resp = client.post("/api/chat", json={
                "message": unsupported_query,
                "language": "en"
            })
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertFalse(data.get("grounded_scheme_used"))
            self.assertIn("official", data.get("reply", "").lower())
        finally:
            db.close()

    # ---------------------------------------------------------
    # Case 13: Translation rate limits do not crash the backend
    # ---------------------------------------------------------
    def test_13_translation_rate_limits_do_not_crash_backend(self):
        # Simulate rate-limit trigger on translator
        with patch.object(translator, "_translate_gtx_api", return_value=""):
            # Mark cooldown active
            translator._mark_rate_limited(seconds=30)
            self.assertTrue(translator._is_rate_limited())

            # translate_to_english should fall back gracefully without error
            res_en = translator.translate_to_english("raitha", "kn")
            self.assertIsInstance(res_en, str)
            self.assertEqual(res_en, "farmer")

            # translate_from_english should return fallback without crashing
            res_kn = translator.translate_from_english("Hello world", "kn", attach_notice=False)
            self.assertIsInstance(res_kn, str)

            # Reset rate limit cooldown
            translator._cooldown_until = 0.0

    # ---------------------------------------------------------
    # Case 14: Failed translation does not duplicate chunks
    # ---------------------------------------------------------
    def test_14_failed_translation_does_not_duplicate_chunks(self):
        test_text = f"This is a single paragraph explaining scheme details. {uuid.uuid4().hex}"
        with patch.object(translator, "_translate_gtx_api", return_value=""), patch.object(
            translator,
            "_translate_google_lib",
            return_value="",
        ), patch.object(
            translator,
            "_translate_mymemory_lib",
            return_value="",
        ):
            translated_1 = translator.translate_from_english(test_text, target_lang="kn", attach_notice=True)
            # Notice should appear at most once
            notice = translator.TRANSLATION_WARNING_NOTICES["kn"]
            self.assertEqual(translated_1.count(notice), 1)

            # Re-translating already noticed text should NOT stack duplicate notices
            translated_2 = translator.translate_from_english(translated_1, target_lang="kn", attach_notice=True)
            self.assertEqual(translated_2.count(notice), 1)

    # ---------------------------------------------------------
    # Case 15: A missing LLM API key produces a clear, safe error / fallback
    # ---------------------------------------------------------
    def test_15_missing_llm_api_key_safe_fallback(self):
        # Verify that when LLM_API_KEY is unset or invalid, the system safely generates
        # the structured fallback grounded answer without unhandled exception or leaking secrets
        sample_chunk = [{
            "scheme_name": "Test Scheme",
            "department": "Ministry of Welfare",
            "description": "Financial assistance program",
            "eligibility": "Small and marginal farmers",
            "benefits": "₹6,000 per year",
            "documents": ["Aadhaar Card", "Bank Passbook"],
            "application_steps": "Apply via official portal",
            "source_url": "https://test.gov.in"
        }]

        with patch.dict(os.environ, {"LLM_API_KEY": ""}, clear=False):
            # Test grounded answer generation
            ans = llm_engine.generate_response("Tell me about Test Scheme", sample_chunk)
            self.assertIsInstance(ans, str)
            self.assertIn("Test Scheme", ans)
            self.assertIn("₹6,000", ans)
            self.assertIn("Final eligibility and benefit approval decisions are made solely by the relevant government authority", ans)

    # ---------------------------------------------------------
    # Case 16: Voice failures do not prevent text chat from working
    # ---------------------------------------------------------
    def test_16_voice_failures_do_not_prevent_text_chat(self):
        # Even if TTS service raises an exception, the chat API still functions 100%
        with patch("services.text_to_speech.tts_service.generate_audio_base64", side_effect=Exception("Audio device unavailable")):
            resp = client.post("/api/chat", json={
                "message": "What is PM-KISAN?",
                "language": "en"
            })
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertTrue(len(data.get("reply", "")) > 0)
            self.assertIn("PM-KISAN", data.get("reply", ""))

    # ---------------------------------------------------------
    # Case 17: Existing scheme, eligibility, document, and service-centre functionality remains operational
    # ---------------------------------------------------------
    def test_17_existing_functionality_remains_operational(self):
        # 17.1 Schemes list endpoint
        resp_schemes = client.get("/api/schemes?status=approved")
        self.assertEqual(resp_schemes.status_code, 200)
        schemes_data = resp_schemes.json()
        self.assertGreater(len(schemes_data), 0)
        first_scheme = schemes_data[0]
        self.assertIn("id", first_scheme)
        self.assertIn("name", first_scheme)
        self.assertIn("official_source_url", first_scheme)

        # 17.2 Scheme detail endpoint
        resp_detail = client.get(f"/api/schemes/{first_scheme['id']}")
        self.assertEqual(resp_detail.status_code, 200)
        self.assertEqual(resp_detail.json()["id"], first_scheme["id"])

        # 17.3 Eligibility check endpoint
        resp_elig = client.post("/api/eligibility/check", json={
            "scheme_id": first_scheme["id"],
            "user_profile": {
                "occupation": "farmer",
                "has_land": True,
                "land_holding_hectares": 1.5,
                "income": 120000,
                "state": "Karnataka",
                "is_taxpayer": False
            },
            "language": "en"
        })
        self.assertEqual(resp_elig.status_code, 200)
        elig_data = resp_elig.json()
        self.assertIn("evaluation", elig_data)
        self.assertIn(elig_data["evaluation"]["status"], ["MATCHED", "NOT_MATCHED", "UNKNOWN"])

        # 17.4 Nearby service centres endpoint
        resp_nearby = client.get("/api/services/nearby?city=Bengaluru")
        self.assertEqual(resp_nearby.status_code, 200)
        nearby_data = resp_nearby.json()
        self.assertIn("centers", nearby_data)
        self.assertGreater(len(nearby_data["centers"]), 0)

    def test_general_questions_use_configured_model_without_civic_rag(self):
        session_id = f"test-general-chat-{uuid.uuid4().hex}"
        session = {
            "session_id": session_id,
            "user_profile": {},
            "history": [],
            "pending_question": None,
            "pending_topic": None,
            "pending_flow": None,
        }
        with patch.object(
            conversation_manager,
            "get_or_create_session",
            return_value=session,
        ), patch.object(
            conversation_manager,
            "update_profile",
            return_value={},
        ), patch.object(
            conversation_manager,
            "record_turn",
        ), patch.object(
            llm_engine,
            "generate_general_response",
            return_value="Photosynthesis is how plants use light to make food.",
        ) as general_response, patch.object(
            rag_pipeline,
            "retrieve",
            side_effect=AssertionError("General questions must not use civic RAG."),
        ):
            response = client.post(
                "/api/chat",
                json={
                    "session_id": session_id,
                    "message": "What is photosynthesis?",
                    "language": "en",
                },
            )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["intent"], "general_chat")
        self.assertIn("Photosynthesis", data["answer"])
        self.assertFalse(data["grounded_scheme_used"])
        self.assertFalse(data["retrieval_sufficient"])
        self.assertEqual(data["sources"], [])
        general_response.assert_called_once()

    def test_general_chat_reports_unavailable_model_without_making_up_answer(self):
        session_id = f"test-general-chat-unavailable-{uuid.uuid4().hex}"
        session = {
            "session_id": session_id,
            "user_profile": {},
            "history": [],
            "pending_question": None,
            "pending_topic": None,
            "pending_flow": None,
        }
        with patch.object(
            conversation_manager,
            "get_or_create_session",
            return_value=session,
        ), patch.object(
            conversation_manager,
            "update_profile",
            return_value={},
        ), patch.object(
            conversation_manager,
            "record_turn",
        ), patch.object(
            llm_engine,
            "generate_general_response",
            return_value=None,
        ), patch.object(
            rag_pipeline,
            "retrieve",
            side_effect=AssertionError("General questions must not use civic RAG."),
        ):
            response = client.post(
                "/api/chat",
                json={
                    "session_id": session_id,
                    "message": "Tell me a joke.",
                    "language": "kn",
                },
            )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["intent"], "general_chat")
        self.assertIn("ಚಾಟ್ ಮಾದರಿ", data["answer"])
        self.assertFalse(data["grounded_scheme_used"])
        self.assertEqual(data["generation_mode"], "general_unavailable")

    def test_civic_scheme_questions_stay_out_of_general_chat(self):
        intent, _, _ = intent_recognizer.classify_intent(
            "Tell me about Stand Up India schems."
        )
        self.assertEqual(intent, "SCHEME_ENQUIRY")

    def test_colloquial_messages_use_greeting_scheme_and_eligibility_intents(self):
        greeting_intent, _, _ = intent_recognizer.classify_intent("hay")
        eligibility_intent, _, _ = intent_recognizer.classify_intent(
            "how can I know I am eligible"
        )
        women_schemes_intent, _, _ = intent_recognizer.classify_intent(
            "are there any schemes for women"
        )
        casual_women_schemes_intent, _, _ = intent_recognizer.classify_intent(
            "is there any women schemes"
        )
        named_scheme_intent, _, named_scheme_meta = intent_recognizer.classify_intent(
            "what is stand up India scheme"
        )

        self.assertEqual(greeting_intent, "GREETING")
        self.assertEqual(eligibility_intent, "ELIGIBILITY_ENQUIRY")
        self.assertEqual(women_schemes_intent, "SCHEME_ENQUIRY")
        self.assertEqual(casual_women_schemes_intent, "SCHEME_ENQUIRY")
        self.assertEqual(named_scheme_intent, "SCHEME_ENQUIRY")
        self.assertEqual(named_scheme_meta["explicit_schemes"], ["Stand Up India"])

    def test_colloquial_eligibility_followup_uses_last_discussed_scheme(self):
        session_id = f"test-eligibility-followup-{uuid.uuid4().hex}"
        session = {
            "session_id": session_id,
            "user_profile": {},
            "history": [],
            "pending_question": None,
            "pending_topic": None,
            "pending_flow": None,
            "last_discussed_scheme": {
                "scheme_name": "Stand UP India",
                "eligibility": "SC/ST or women entrepreneurs aged 18 and older.",
                "source_url": "https://www.myscheme.gov.in/schemes/sui",
                "verification_status": "approved",
            },
        }
        with patch.object(
            conversation_manager,
            "get_or_create_session",
            return_value=session,
        ), patch.object(
            conversation_manager,
            "update_profile",
            return_value={},
        ), patch.object(
            conversation_manager,
            "record_turn",
        ), patch.object(
            rag_pipeline,
            "retrieve",
            side_effect=AssertionError("A contextual eligibility follow-up should use its discussed scheme."),
        ):
            response = client.post(
                "/api/chat",
                json={
                    "session_id": session_id,
                    "message": "how can I know I am eligible",
                    "language": "en",
                },
            )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["intent"], "eligibility_enquiry")
        self.assertIn("SC/ST or women entrepreneurs", data["answer"])
        self.assertEqual(data["sources"][0]["scheme_name"], "Stand UP India")

    def test_scheme_search_keeps_generic_requests_open_and_limits_named_requests(self):
        session_id = f"test-scheme-scope-{uuid.uuid4().hex}"
        session = {
            "session_id": session_id,
            "user_profile": {},
            "history": [],
            "pending_question": None,
            "pending_topic": None,
            "pending_flow": None,
            "last_discussed_scheme": None,
        }
        no_match = {"is_sufficient": False, "chunks": [], "top_similarity": 0.0}
        with patch.object(
            conversation_manager,
            "get_or_create_session",
            return_value=session,
        ), patch.object(
            conversation_manager,
            "update_profile",
            return_value={},
        ), patch.object(
            conversation_manager,
            "record_turn",
        ), patch.object(
            rag_pipeline,
            "retrieve",
            return_value=no_match,
        ) as retrieve:
            women_response = client.post(
                "/api/chat",
                json={
                    "session_id": session_id,
                    "message": "are there any schemes for women",
                    "language": "en",
                },
            )
            named_response = client.post(
                "/api/chat",
                json={
                    "session_id": session_id,
                    "message": "what is stand up India scheme",
                    "language": "en",
                },
            )

        self.assertEqual(women_response.status_code, 200)
        women_search = retrieve.call_args_list[0].kwargs
        self.assertEqual(women_search["category"], "Women Welfare")
        self.assertNotIn("Gruha Lakshmi", women_search["query"])
        self.assertNotIn("Karnataka", women_search["query"])

        self.assertEqual(named_response.status_code, 200)
        named_search = next(
            call.kwargs
            for call in retrieve.call_args_list
            if "stand up India scheme" in call.kwargs["query"]
        )
        self.assertEqual(named_search["max_schemes"], 1)

    def test_class_ten_request_does_not_match_only_higher_education_sources(self):
        session_id = f"test-class-ten-scheme-{uuid.uuid4().hex}"
        session = {
            "session_id": session_id,
            "user_profile": {},
            "history": [],
            "pending_question": None,
            "pending_topic": None,
            "pending_flow": None,
            "last_discussed_scheme": None,
        }
        retrieved_chunks = [
            {
                "scheme_name": "PM Vidya Lakshmi Higher Education Loan Scheme",
                "category": "Education",
                "eligibility_rules": {"education_status": ["higher_education", "college"]},
                "eligibility": "Student admitted to a higher education course.",
            },
            {
                "scheme_name": "Post-Matric Scholarship Scheme",
                "category": "Education",
                "eligibility": "Students pursuing post-matriculation, college, diploma, or university courses.",
            },
        ]
        with patch.object(
            conversation_manager,
            "get_or_create_session",
            return_value=session,
        ), patch.object(
            conversation_manager,
            "update_profile",
            return_value={},
        ), patch.object(
            conversation_manager,
            "record_turn",
        ), patch.object(
            rag_pipeline,
            "retrieve",
            return_value={
                "is_sufficient": True,
                "chunks": retrieved_chunks,
                "top_similarity": 0.9,
            },
        ):
            response = client.post(
                "/api/chat",
                json={
                    "session_id": session_id,
                    "message": "is there any 10th student schemes",
                    "language": "en",
                },
            )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["intent"], "abstain")
        self.assertFalse(data["grounded_scheme_used"])
        self.assertEqual(data["sources"], [])

    def test_general_model_prompt_keeps_civic_answers_grounded(self):
        history = [{"role": "user", "text": "Hello"}]
        with patch.object(
            llm_engine,
            "_call_configured_llm",
            return_value="Plants use sunlight to make food.",
        ) as call_model:
            answer = llm_engine.generate_general_response(
                "What is photosynthesis?",
                conversation_history=history,
                target_language="en",
            )

        self.assertEqual(answer, "Plants use sunlight to make food.")
        system_prompt, user_prompt = call_model.call_args.args
        self.assertIn("government schemes and civic-service information", system_prompt)
        self.assertIn("do not guess", system_prompt)
        self.assertIn("User: Hello", user_prompt)
        self.assertIn("What is photosynthesis?", user_prompt)


if __name__ == "__main__":
    unittest.main()
