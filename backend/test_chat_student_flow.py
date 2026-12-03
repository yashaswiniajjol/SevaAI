import re
import unittest
import uuid
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from database.database import get_db
from database.models import Scheme, SchemeChunk
from main import app
from pipeline.conversation_manager import conversation_manager
from pipeline.intent_recognizer import intent_recognizer
from pipeline.llm import llm_engine
from pipeline.rag import rag_pipeline
from routers import chat as chat_router


def make_scheme(
    scheme_id,
    name,
    eligibility,
    benefits,
    application_steps,
    eligibility_rules=None,
):
    return SimpleNamespace(
        id=scheme_id,
        name=name,
        department="Government Department",
        category="Education",
        description=f"Verified information about {name}.",
        target_beneficiaries="Students",
        eligibility=eligibility,
        eligibility_rules=eligibility_rules or {},
        benefits=benefits,
        documents=["Admission proof"],
        application_steps=application_steps,
        official_source_url="https://example.gov.in/",
        source_domain="example.gov.in",
        verification_status="approved",
        active_status=True,
        last_verified_at="2026-10-01",
    )


def make_chunk(scheme, chunk_id, section="Overview", content=None):
    return {
        "chunk_id": chunk_id,
        "scheme_id": scheme.id,
        "scheme_name": scheme.name,
        "department": scheme.department,
        "category": scheme.category,
        "description": scheme.description,
        "target_beneficiaries": scheme.target_beneficiaries,
        "benefits": scheme.benefits,
        "eligibility": scheme.eligibility,
        "eligibility_rules": scheme.eligibility_rules,
        "application_steps": scheme.application_steps,
        "documents": scheme.documents,
        "source_url": scheme.official_source_url,
        "verification_status": scheme.verification_status,
        "last_verified_at": scheme.last_verified_at,
        "section": section,
        "content": content or scheme.description,
        "similarity": 0.82,
    }


class FakeQuery:
    def __init__(self, rows):
        self.rows = list(rows)

    def filter(self, *conditions):
        for condition in conditions:
            column = getattr(condition, "left", None)
            right = getattr(condition, "right", None)
            if getattr(column, "key", None) == "id" and hasattr(right, "value"):
                self.rows = [row for row in self.rows if row.id == right.value]
        return self

    def all(self):
        return self.rows

    def first(self):
        return self.rows[0] if self.rows else None


class FakeDatabase:
    def __init__(self, schemes, chunks):
        self.schemes = schemes
        self.chunks = chunks

    def query(self, model):
        if model is Scheme:
            return FakeQuery(self.schemes)
        if model is SchemeChunk:
            return FakeQuery(self.chunks)
        return FakeQuery([])


class TestChatStudentFlow(unittest.TestCase):
    def setUp(self):
        self.post_matric = make_scheme(
            6,
            "Post-Matric Scholarship Scheme for SC/ST/OBC Students",
            "Eligible category and income criteria apply.",
            "Tuition and maintenance assistance for eligible students.",
            "1. Apply via National Scholarship Portal (scholarships.gov.in) "
            "or State Portal (e.g. SSP Karnataka / SSP Post-Matric).\n"
            "2. Upload supporting documents.",
            {
                "occupation": ["student"],
                "category_allowed": ["SC", "ST", "OBC"],
                "max_family_income": 250000,
            },
        )
        self.vidya = make_scheme(
            3,
            "PM Vidya Lakshmi Higher Education Loan Scheme",
            "Indian national with admission to a recognized higher education institution.",
            "Education loans with interest subsidy for EWS families below ₹4.5 lakh/year.",
            "Register at the official Vidya Lakshmi portal.",
            {
                "occupation": ["student"],
                "education_status": ["higher_education", "college"],
                "states_allowed": "ALL",
            },
        )
        self.second_subsidy = make_scheme(
            9,
            "Verified State Education Subsidy",
            "Separate criteria apply.",
            "Interest subsidy information for eligible students.",
            "Apply through the official portal.",
        )
        self.chunks = [
            SimpleNamespace(
                scheme_id=self.post_matric.id,
                content=self.post_matric.eligibility,
            ),
            SimpleNamespace(
                scheme_id=self.vidya.id,
                content="Interest subsidy for eligible EWS families.",
            ),
            SimpleNamespace(
                scheme_id=self.second_subsidy.id,
                content="Interest subsidy information.",
            ),
        ]
        self.database = FakeDatabase(
            [self.post_matric, self.vidya, self.second_subsidy],
            self.chunks,
        )
        self._old_overrides = dict(app.dependency_overrides)
        app.dependency_overrides[get_db] = lambda: self.database
        self.addCleanup(self._restore_overrides)

        self._patches = [
            patch.object(conversation_manager, "_load_session_from_db", return_value=None),
            patch.object(conversation_manager, "_persist_session_state"),
            patch.object(conversation_manager, "record_turn", side_effect=self._record_turn),
        ]
        for patcher in self._patches:
            patcher.start()
            self.addCleanup(patcher.stop)

        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def _restore_overrides(self):
        app.dependency_overrides.clear()
        app.dependency_overrides.update(self._old_overrides)

    @staticmethod
    def _record_turn(session_id, user_text, assistant_text, intent, pending_q=None, **_kwargs):
        session = conversation_manager.sessions.get(session_id)
        if session is None:
            return
        session["pending_question"] = pending_q
        session["last_intent"] = intent
        session.setdefault("history", []).extend([
            {"role": "user", "text": user_text},
            {"role": "assistant", "text": assistant_text},
        ])

    def _new_session(self):
        response = self.client.post(
            "/api/chat",
            json={"message": "Hi", "language": "en"},
        )
        self.assertEqual(response.status_code, 200)
        return response.json()["session_id"]

    def test_natural_student_requests_enter_assistance_flow_without_assuming_eligibility(self):
        examples = [
            "I am a student. Which schemes can I apply for?",
            "I am studying in college. What scholarships are available?",
            "Can you help me find financial assistance for my education?",
        ]
        for query in examples:
            with self.subTest(query=query):
                intent, _confidence, meta = intent_recognizer.classify_intent(query)
                self.assertEqual(intent, "STUDENT_INTRO")
                self.assertTrue(meta["student_assistance"])

        with patch.object(rag_pipeline, "retrieve") as retrieve:
            response = self.client.post(
                "/api/chat",
                json={
                    "message": examples[0],
                    "language": "en",
                },
            )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        session = conversation_manager.sessions[data["session_id"]]
        self.assertEqual(data["intent"], "clarify")
        self.assertIn("Which state", data["answer"])
        self.assertEqual(session["pending_flow"], "STUDENT_AWAITING_STATE")
        self.assertEqual(session["user_profile"].get("occupation"), "student")
        self.assertIsNone(data["eligibility_result"])
        retrieve.assert_not_called()
        profile = conversation_manager.extract_profile_from_text(
            "I am studying in college",
            {},
        )
        self.assertEqual(profile.get("education_status"), ["higher_education", "college"])

    def test_subsidy_income_limit_and_scholarship_criteria_are_eligibility_followups(self):
        income_intent, _, _ = intent_recognizer.classify_intent(
            "What is the income limit for subsidy?"
        )
        scholarship_intent, _, _ = intent_recognizer.classify_intent(
            "What are the scholarship eligibility criteria?"
        )
        self.assertEqual(income_intent, "ELIGIBILITY_ENQUIRY")
        self.assertEqual(scholarship_intent, "ELIGIBILITY_ENQUIRY")

        self.database.schemes = [self.post_matric, self.vidya]
        self.database.chunks = self.chunks[:2]
        session_id = self._new_session()
        conversation_manager.sessions[session_id]["last_discussed_scheme"] = (
            chat_router._scheme_followup_context(self.vidya)
        )
        response = self.client.post(
            "/api/chat",
            json={
                "session_id": session_id,
                "message": "What are the scholarship eligibility criteria?",
                "language": "en",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("Post-Matric Scholarship", response.json()["answer"])
        self.assertNotIn("Vidya Lakshmi", response.json()["answer"])

    def test_scholarship_state_reply_retrieves_actual_question_with_profile(self):
        response = self.client.post(
            "/api/chat",
            json={"message": "Help me find a scholarship", "language": "en"},
        )
        self.assertEqual(response.status_code, 200)
        session_id = response.json()["session_id"]
        self.assertEqual(
            conversation_manager.sessions[session_id]["student_search_query"],
            "Help me find a scholarship",
        )
        result = {
            "is_sufficient": True,
            "top_similarity": 0.82,
            "chunks": [make_chunk(self.post_matric, 60, "Eligibility")],
        }
        with patch.object(rag_pipeline, "retrieve", return_value=result) as retrieve, patch.object(
            llm_engine,
            "generate_response",
            return_value="Grounded scholarship information.",
        ):
            with self.assertLogs("routers.chat", level="INFO") as log_output:
                response = self.client.post(
                    "/api/chat",
                    json={
                        "session_id": session_id,
                        "message": "Maharashtra",
                        "language": "en",
                    },
                )

        self.assertEqual(response.status_code, 200)
        call = retrieve.call_args.kwargs
        self.assertIn("Help me find a scholarship", call["query"])
        self.assertIn("Maharashtra", call["query"])
        self.assertNotIn("Post-Matric Scholarship Scheme", call["query"])
        self.assertEqual(call["user_profile"]["state"], "Maharashtra")
        self.assertEqual(call["threshold"], 0.60)
        self.assertIn("mode=", log_output.output[0])
        self.assertIn("threshold=0.60", log_output.output[0])
        self.assertIn("top_score=0.820", log_output.output[0])
        self.assertIn("chunk_ids=[60]", log_output.output[0])
        self.assertIn("scheme_ids=[6]", log_output.output[0])
        self.assertIn("abstained=False", log_output.output[0])
        self.assertNotIn("Help me find a scholarship", log_output.output[0])

    def test_unrelated_general_chat_clears_abandoned_student_search_context(self):
        response = self.client.post(
            "/api/chat",
            json={"message": "Help me find a scholarship", "language": "en"},
        )
        self.assertEqual(response.status_code, 200)
        session_id = response.json()["session_id"]
        session = conversation_manager.sessions[session_id]
        self.assertIsNotNone(session["student_search_query"])

        with patch.object(
            llm_engine,
            "generate_general_response",
            return_value="Here is a joke.",
        ) as general_response:
            response = self.client.post(
                "/api/chat",
                json={
                    "session_id": session_id,
                    "message": "What time is it?",
                    "language": "en",
                },
            )

        self.assertEqual(response.status_code, 200)
        general_response.assert_called_once()
        self.assertIsNone(session["student_search_query"])
        self.assertIsNone(session["pending_flow"])

        result = {
            "is_sufficient": True,
            "top_similarity": 0.82,
            "chunks": [make_chunk(self.post_matric, 61, "Overview")],
        }
        with patch.object(rag_pipeline, "retrieve", return_value=result) as retrieve, patch.object(
            llm_engine,
            "generate_response",
            return_value="Verified scheme information.",
        ), patch.object(
            chat_router.answer_validator,
            "validate",
            return_value=(True, "Verified scheme information.", {}),
        ):
            response = self.client.post(
                "/api/chat",
                json={
                    "session_id": session_id,
                    "message": "Tell me about PM-KISAN.",
                    "language": "en",
                },
            )

        self.assertEqual(response.status_code, 200)
        retrieval_query = retrieve.call_args.kwargs["query"]
        self.assertIn("PM-KISAN", retrieval_query)
        self.assertNotIn("Help me find a scholarship", retrieval_query)

    def test_interest_subsidy_followup_resolves_vidya_lakshmi_not_last_scheme(self):
        self.database.schemes = [self.post_matric, self.vidya]
        self.database.chunks = self.chunks[:2]
        session_id = self._new_session()
        session = conversation_manager.sessions[session_id]
        session["last_discussed_scheme"] = {
            "scheme_id": self.post_matric.id,
            "scheme_name": self.post_matric.name,
            "eligibility": self.post_matric.eligibility,
            "eligibility_rules": self.post_matric.eligibility_rules,
            "source_url": self.post_matric.official_source_url,
            "verification_status": "approved",
        }
        with patch.object(rag_pipeline, "retrieve") as retrieve:
            response = self.client.post(
                "/api/chat",
                json={
                    "session_id": session_id,
                    "message": "Am I eligible for interest subsidy?",
                    "language": "en",
                },
            )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("Vidya Lakshmi", data["answer"])
        self.assertIn("does not provide separate structured eligibility rules", data["answer"])
        self.assertNotIn("Post-Matric", data["answer"])
        self.assertIsNone(data["eligibility_result"])
        retrieve.assert_not_called()

    def test_interest_subsidy_does_not_match_crop_premium_subsidy(self):
        crop_scheme = make_scheme(
            2,
            "Pradhan Mantri Fasal Bima Yojana",
            "Farmers enrolled in the notified crop insurance scheme.",
            "Remaining crop insurance premium is subsidized by Government.",
            "Apply through the crop insurance portal.",
        )
        self.database.schemes = [crop_scheme, self.vidya]
        self.database.chunks = [
            SimpleNamespace(
                scheme_id=crop_scheme.id,
                content=crop_scheme.benefits,
            ),
            SimpleNamespace(
                scheme_id=self.vidya.id,
                content="Interest subsidy for eligible EWS families.",
            ),
        ]

        candidates, has_reference, reference_type = chat_router._resolve_followup_schemes(
            "Am I eligible for interest subsidy?",
            self.database,
        )

        self.assertTrue(has_reference)
        self.assertEqual(reference_type, "interest_subsidy")
        self.assertEqual([scheme.name for scheme in candidates], [self.vidya.name])
        income_candidates, _, income_reference_type = chat_router._resolve_followup_schemes(
            "What is the income limit for subsidy?",
            self.database,
        )
        self.assertEqual(income_reference_type, "income_subsidy")
        self.assertEqual(
            [scheme.name for scheme in income_candidates],
            [self.vidya.name],
        )

    def test_maharashtra_application_hides_karnataka_portal_and_reports_unverified_portal(self):
        session_id = self._new_session()
        session = conversation_manager.sessions[session_id]
        session["user_profile"]["state"] = "Maharashtra"
        session["last_discussed_scheme"] = {
            **chat_router._scheme_followup_context(self.post_matric),
        }
        response = self.client.post(
            "/api/chat",
            json={
                "session_id": session_id,
                "message": "How do I apply?",
                "language": "en",
            },
        )

        self.assertEqual(response.status_code, 200)
        answer = response.json()["answer"]
        self.assertIn("scholarships.gov.in", answer)
        self.assertIn(
            "I couldn't verify the state-specific application portal.",
            answer,
        )
        self.assertNotIn("SSP Karnataka", answer)

    def test_unknown_state_application_keeps_national_portal_and_asks_for_state(self):
        session_id = self._new_session()
        session = conversation_manager.sessions[session_id]
        session["last_discussed_scheme"] = chat_router._scheme_followup_context(
            self.post_matric,
        )
        response = self.client.post(
            "/api/chat",
            json={
                "session_id": session_id,
                "message": "How do I apply?",
                "language": "en",
            },
        )

        self.assertEqual(response.status_code, 200)
        answer = response.json()["answer"]
        self.assertIn("scholarships.gov.in", answer)
        self.assertIn(
            "Which state are you studying in? I can then help you find the "
            "appropriate state-specific application portal.",
            answer,
        )
        self.assertNotIn("SSP Karnataka", answer)

    def test_unknown_state_generic_rag_withholds_state_portal_but_keeps_national_info(self):
        session_id = self._new_session()
        result = {
            "is_sufficient": True,
            "top_similarity": 0.82,
            "chunks": [
                make_chunk(
                    self.post_matric,
                    62,
                    "Application Procedure",
                    self.post_matric.application_steps,
                ),
            ],
        }
        generated_answer = (
            "Apply via the National Scholarship Portal (scholarships.gov.in)."
        )
        with patch.object(
            rag_pipeline,
            "retrieve",
            return_value=result,
        ) as retrieve, patch.object(
            llm_engine,
            "generate_response",
            return_value=generated_answer,
        ) as generate, patch.object(
            chat_router.answer_validator,
            "validate",
            return_value=(True, generated_answer, {}),
        ):
            response = self.client.post(
                "/api/chat",
                json={
                    "session_id": session_id,
                    "message": "How do I apply?",
                    "language": "en",
                },
            )

        self.assertEqual(response.status_code, 200)
        retrieved_context = generate.call_args.kwargs["retrieved_context"]
        self.assertNotIn("SSP Karnataka", str(retrieved_context))
        self.assertIn("scholarships.gov.in", str(retrieved_context))
        answer = response.json()["answer"]
        self.assertIn(generated_answer, answer)
        self.assertIn(
            "Which state are you studying in? I can then help you find the "
            "appropriate state-specific application portal.",
            answer,
        )
        self.assertNotIn("SSP Karnataka", answer)
        self.assertIn(
            "How do I apply?",
            retrieve.call_args.kwargs["query"],
        )

    def test_national_education_query_passes_state_without_excluding_national_scheme(self):
        session_id = self._new_session()
        session = conversation_manager.sessions[session_id]
        session["user_profile"].update({
            "occupation": "student",
            "state": "Maharashtra",
        })
        result = {
            "is_sufficient": True,
            "top_similarity": 0.82,
            "chunks": [make_chunk(self.vidya, 30, "Benefits")],
        }
        with patch.object(rag_pipeline, "retrieve", return_value=result) as retrieve, patch.object(
            llm_engine,
            "generate_response",
            return_value="Verified national education scheme information.",
        ), patch.object(
            chat_router.answer_validator,
            "validate",
            return_value=(True, "Verified national education scheme information.", {}),
        ):
            response = self.client.post(
                "/api/chat",
                json={
                    "session_id": session_id,
                    "message": "Tell me about a national education scheme",
                    "language": "en",
                },
            )

        self.assertEqual(response.status_code, 200)
        call = retrieve.call_args.kwargs
        self.assertEqual(call["user_profile"]["state"], "Maharashtra")
        self.assertEqual(call["threshold"], 0.60)
        self.assertNotIn("exclude_scheme_ids", call)
        self.assertGreater(
            rag_pipeline._is_state_compatible(self.vidya, "Maharashtra"),
            0,
        )

    def test_karnataka_state_retains_verified_state_portal(self):
        session_id = self._new_session()
        session = conversation_manager.sessions[session_id]
        session["user_profile"]["state"] = "Karnataka"
        session["last_discussed_scheme"] = chat_router._scheme_followup_context(
            self.post_matric,
        )
        response = self.client.post(
            "/api/chat",
            json={
                "session_id": session_id,
                "message": "How do I apply?",
                "language": "en",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("SSP Karnataka", response.json()["answer"])

    def test_ambiguous_subsidy_reference_requests_clarification(self):
        session_id = self._new_session()
        session = conversation_manager.sessions[session_id]
        session["last_discussed_scheme"] = chat_router._scheme_followup_context(
            self.post_matric,
        )
        with patch.object(rag_pipeline, "retrieve") as retrieve:
            response = self.client.post(
                "/api/chat",
                json={
                    "session_id": session_id,
                    "message": "What is the interest subsidy eligibility?",
                    "language": "en",
                },
            )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["intent"], "clarify")
        self.assertIn("more than one verified scheme", data["answer"])
        self.assertIn("Vidya Lakshmi", data["answer"])
        self.assertIn("Verified State Education Subsidy", data["answer"])
        retrieve.assert_not_called()

    def test_state_specific_chunk_sanitization_only_removes_karnataka_example_for_other_states(self):
        chunk = make_chunk(
            self.post_matric,
            60,
            "Application Procedure",
            self.post_matric.application_steps,
        )
        maharashtra = chat_router._sanitize_state_specific_chunk(chunk, "Maharashtra")
        karnataka = chat_router._sanitize_state_specific_chunk(chunk, "Karnataka")
        unknown = chat_router._sanitize_state_specific_chunk(chunk, None)

        self.assertNotRegex(maharashtra["content"], re.compile("SSP Karnataka", re.IGNORECASE))
        self.assertRegex(karnataka["content"], re.compile("SSP Karnataka", re.IGNORECASE))
        self.assertNotRegex(unknown["content"], re.compile("SSP Karnataka", re.IGNORECASE))
        self.assertIn("scholarships.gov.in", unknown["content"])


if __name__ == "__main__":
    unittest.main()
