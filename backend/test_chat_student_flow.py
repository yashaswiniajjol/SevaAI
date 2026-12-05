import re
import unittest
import uuid
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from database.database import get_db
from database.models import ChatMessage, ChatSession, Scheme, SchemeChunk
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

    @staticmethod
    def _verified_pmkisan_scheme():
        scheme = make_scheme(
            21,
            "Pradhan Mantri Kisan Samman Nidhi (PM-KISAN)",
            "Verified PM-KISAN eligibility conditions.",
            "Verified PM-KISAN benefit information.",
            "Apply through the official PM-KISAN portal.",
            {
                "occupation": ["farmer"],
                "land_holding_required": True,
                "max_land_holding_hectares": 10.0,
                "is_taxpayer_excluded": True,
                "min_age": 18,
                "states_allowed": "ALL",
            },
        )
        scheme.category = "Agriculture"
        scheme.target_beneficiaries = "Farmer families"
        return scheme

    def test_natural_student_requests_enter_assistance_flow_without_assuming_eligibility(self):
        examples = [
            "i am student which schemes apply",
            "I am a student. Which schemes can I apply for?",
            "I am a student. Which schemes could help me?",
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
        self.assertIn("school", data["answer"].casefold())
        self.assertIn("college", data["answer"].casefold())
        self.assertEqual(session["pending_flow"], "STUDENT_AWAITING_COURSE")
        self.assertEqual(session["user_profile"].get("occupation"), "student")
        self.assertIsNone(data["eligibility_result"])
        retrieve.assert_not_called()
        profile = conversation_manager.extract_profile_from_text(
            "I am studying in college",
            {},
        )
        self.assertEqual(profile.get("education_status"), ["higher_education", "college"])

    def test_student_shares_age_then_selects_assistance_and_state_across_turns(self):
        response = self.client.post(
            "/api/chat",
            json={"message": "I am a student.", "language": "en"},
        )
        self.assertEqual(response.status_code, 200)
        session_id = response.json()["session_id"]
        session = conversation_manager.sessions[session_id]
        self.assertEqual(session["pending_flow"], "STUDENT_AWAITING_GOAL")

        response = self.client.post(
            "/api/chat",
            json={
                "session_id": session_id,
                "message": "I am 20 years old.",
                "language": "en",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(session["user_profile"]["age"], 20)
        self.assertEqual(session["pending_flow"], "STUDENT_AWAITING_GOAL")

        response = self.client.post(
            "/api/chat",
            json={
                "session_id": session_id,
                "message": "I am in college.",
                "language": "en",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            session["user_profile"]["education_status"],
            ["higher_education", "college"],
        )
        self.assertEqual(session["pending_flow"], "STUDENT_AWAITING_GOAL")

        response = self.client.post(
            "/api/chat",
            json={
                "session_id": session_id,
                "message": "Scholarship",
                "language": "en",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(session["pending_flow"], "STUDENT_AWAITING_STATE")

        result = {
            "is_sufficient": True,
            "top_similarity": 0.82,
            "chunks": [make_chunk(self.vidya, 65, "Eligibility")],
        }
        with patch.object(rag_pipeline, "retrieve", return_value=result) as retrieve, patch.object(
            llm_engine,
            "generate_response",
            return_value="Verified education assistance.",
        ):
            response = self.client.post(
                "/api/chat",
                json={
                    "session_id": session_id,
                    "message": "Maharashtra",
                    "language": "en",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(retrieve.call_args.kwargs["user_profile"]["age"], 20)
        self.assertEqual(retrieve.call_args.kwargs["user_profile"]["state"], "Maharashtra")
        self.assertEqual(
            retrieve.call_args.kwargs["user_profile"]["education_status"],
            ["higher_education", "college"],
        )

    def test_profile_extraction_uses_only_explicit_personal_details(self):
        age_intent, _, _ = intent_recognizer.classify_intent("I am 40 years old.")
        self.assertEqual(age_intent, "PROFILE_UPDATE")
        profile = conversation_manager.extract_profile_from_text(
            "I am 40 years old. I am a woman. My family income is low. I have two children.",
            {},
        )
        self.assertEqual(profile["age"], 40)
        self.assertEqual(profile["gender"], "female")
        self.assertEqual(profile["income_level"], "low")
        self.assertEqual(profile["children_count"], 2)
        self.assertNotIn("state", profile)
        self.assertNotIn("income", profile)

    def test_profile_extraction_ignores_benefit_amounts_and_unowned_mentions(self):
        existing_profile = {
            "state": "Maharashtra",
            "income": 120000,
            "category": "SC",
        }
        unrelated = conversation_manager.extract_profile_from_text(
            "The Karnataka scheme pays ₹10,000 and discusses OBC eligibility.",
            existing_profile,
        )

        self.assertNotIn("income", unrelated)
        self.assertNotIn("category", unrelated)
        self.assertNotIn("state", unrelated)
        self.assertEqual({**existing_profile, **unrelated}, existing_profile)
        category_question = conversation_manager.extract_profile_from_text(
            "Am I eligible for OBC?",
            existing_profile,
        )
        self.assertNotIn("category", category_question)
        ambiguous_occupation = conversation_manager.extract_profile_from_text(
            "farmer here",
            {},
        )
        self.assertNotIn("occupation", ambiguous_occupation)
        self.assertNotEqual(
            intent_recognizer.classify_intent("farmer here")[0],
            "FARMER_INTRO",
        )
        unowned_income = conversation_manager.extract_profile_from_text(
            "Family income is low. The scheme benefit is ₹2 lakh.",
            {},
        )
        self.assertNotIn("income_level", unowned_income)
        self.assertNotIn("age", conversation_manager.extract_profile_from_text(
            "The scheme age is 40 years.",
            {},
        ))
        scheme_description = conversation_manager.extract_profile_from_text(
            "This scheme is for women aged 18 and above.",
            {},
        )
        self.assertNotIn("gender", scheme_description)
        self.assertNotIn("age", scheme_description)

        explicit = conversation_manager.extract_profile_from_text(
            "I live in Goa. My annual family income is 2 lakh. "
            "My category is OBC. I am a woman.",
            existing_profile,
        )
        self.assertEqual(explicit["state"], "Goa")
        self.assertEqual(explicit["income"], 200000)
        self.assertEqual(explicit["category"], "OBC")
        self.assertEqual(explicit["gender"], "female")

    def test_education_course_requires_explicit_enrollment_or_pending_answer(self):
        incidental = conversation_manager.extract_profile_from_text(
            "What scholarships are available for BTech students?",
            {},
        )
        self.assertNotIn("course", incidental)
        self.assertNotIn("education_status", incidental)

        explicit = conversation_manager.extract_profile_from_text(
            "I am currently studying BTech.",
            {},
        )
        self.assertEqual(explicit["course"], "BTECH")
        self.assertEqual(
            explicit["education_status"],
            ["higher_education", "college"],
        )

        pending = conversation_manager.extract_profile_from_text(
            "BTech",
            {},
            pending_question="ASK_EDUCATION",
        )
        self.assertEqual(pending["course"], "BTECH")

    def test_explicit_and_pending_zero_income_are_recognized(self):
        explicit_intent, _, _ = intent_recognizer.classify_intent(
            "My annual family income is 2 lakh."
        )
        self.assertEqual(explicit_intent, "PROFILE_UPDATE")
        explicit = conversation_manager.extract_profile_from_text(
            "My annual family income is zero.",
            {},
        )
        self.assertEqual(explicit["income"], 0)

        pending_intent, _, _ = intent_recognizer.classify_intent(
            "zero",
            context={"pending_question": "ASK_INCOME"},
        )
        self.assertEqual(pending_intent, "FOLLOW_UP_RESPONSE")
        pending = conversation_manager.extract_profile_from_text(
            "zero",
            {},
            pending_question="ASK_INCOME",
        )
        self.assertEqual(pending["income"], 0)

    def test_added_states_and_union_territories_are_recognized_in_context(self):
        cases = [
            ("I live in Goa.", None, "Goa"),
            ("I am from West Bengal.", None, "West Bengal"),
            ("I live in Ladakh.", None, "Ladakh"),
            (
                "I live in Andaman and Nicobar Islands.",
                None,
                "Andaman and Nicobar Islands",
            ),
            ("Pondicherry", "ASK_STATE", "Puducherry"),
            ("Andaman & Nicobar", "ASK_STATE", "Andaman and Nicobar Islands"),
            ("Telengana", "ASK_STATE", "Telangana"),
            ("Jammu Kashmir", "ASK_STATE", "Jammu and Kashmir"),
            (
                "Dadra and Nagar Haveli and Daman and Diu",
                "ASK_STATE",
                "Dadra and Nagar Haveli and Daman and Diu",
            ),
        ]
        for utterance, pending_question, expected_state in cases:
            with self.subTest(utterance=utterance):
                profile = conversation_manager.extract_profile_from_text(
                    utterance,
                    {},
                    pending_question=pending_question,
                )
                self.assertEqual(profile["state"], expected_state)

        indian_states_and_uts = [
            "Andhra Pradesh",
            "Arunachal Pradesh",
            "Assam",
            "Bihar",
            "Chhattisgarh",
            "Goa",
            "Gujarat",
            "Haryana",
            "Himachal Pradesh",
            "Jharkhand",
            "Karnataka",
            "Kerala",
            "Madhya Pradesh",
            "Maharashtra",
            "Manipur",
            "Meghalaya",
            "Mizoram",
            "Nagaland",
            "Odisha",
            "Punjab",
            "Rajasthan",
            "Sikkim",
            "Tamil Nadu",
            "Telangana",
            "Tripura",
            "Uttar Pradesh",
            "Uttarakhand",
            "West Bengal",
            "Andaman and Nicobar Islands",
            "Chandigarh",
            "Dadra and Nagar Haveli and Daman and Diu",
            "Delhi",
            "Jammu and Kashmir",
            "Ladakh",
            "Lakshadweep",
            "Puducherry",
        ]
        for expected_state in indian_states_and_uts:
            with self.subTest(state=expected_state):
                profile = conversation_manager.extract_profile_from_text(
                    expected_state,
                    {},
                    pending_question="ASK_STATE",
                )
                self.assertEqual(profile["state"], expected_state)

        resident_state = conversation_manager.extract_profile_from_text(
            "I live in Goa and want to compare Maharashtra schemes.",
            {"state": "Karnataka"},
        )
        self.assertEqual(resident_state["state"], "Goa")
        family_state = conversation_manager.extract_profile_from_text(
            "My family lives in Odisha.",
            {},
        )
        self.assertEqual(family_state["state"], "Odisha")

        unrelated = conversation_manager.extract_profile_from_text(
            "Compare schemes in Goa and Maharashtra.",
            {"state": "Karnataka"},
        )
        self.assertNotIn("state", unrelated)

    def test_women_scheme_search_uses_only_explicitly_shared_profile_details(self):
        session_id = self._new_session()
        no_match = {
            "is_sufficient": False,
            "top_similarity": 0.0,
            "chunks": [],
        }
        with patch.object(rag_pipeline, "retrieve", return_value=no_match) as retrieve:
            response = self.client.post(
                "/api/chat",
                json={
                    "session_id": session_id,
                    "message": "I live in Maharashtra. What schemes are available for women?",
                    "language": "en",
                },
            )

        self.assertEqual(response.status_code, 200)
        search = retrieve.call_args_list[0].kwargs
        self.assertEqual(search["category"], "Women Welfare")
        self.assertEqual(search["user_profile"]["state"], "Maharashtra")
        self.assertNotIn("gender", search["user_profile"])
        self.assertNotIn("Karnataka", search["query"])

    def test_women_intro_asks_state_then_searches_with_the_answer(self):
        session_id = self._new_session()
        response = self.client.post(
            "/api/chat",
            json={
                "session_id": session_id,
                "message": "I am a woman.",
                "language": "en",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["intent"], "clarify")
        self.assertIn("which state", response.json()["answer"].casefold())
        session = conversation_manager.sessions[session_id]
        self.assertEqual(session["pending_flow"], "WOMEN_AWAITING_STATE")
        self.assertEqual(session["user_profile"]["gender"], "female")
        self.assertNotIn("state", session["user_profile"])

        no_match = {
            "is_sufficient": False,
            "top_similarity": 0.0,
            "chunks": [],
        }
        with patch.object(rag_pipeline, "retrieve", return_value=no_match) as retrieve:
            response = self.client.post(
                "/api/chat",
                json={
                    "session_id": session_id,
                    "message": "Karnataka",
                    "language": "en",
                },
            )

        self.assertEqual(response.status_code, 200)
        search = retrieve.call_args_list[0].kwargs
        self.assertEqual(search["category"], "Women Welfare")
        self.assertIn("women schemes", search["query"].casefold())
        self.assertIn("Karnataka", search["query"])
        self.assertEqual(search["user_profile"]["state"], "Karnataka")
        self.assertEqual(search["user_profile"]["gender"], "female")

    def test_farmer_benefit_query_uses_verified_agriculture_retrieval(self):
        farmer_scheme = make_scheme(
            1,
            "PM-KISAN",
            "Verified farmer eligibility conditions.",
            "Verified farmer benefit information.",
            "Apply through the official PM-KISAN portal.",
            {"occupation": ["farmer"]},
        )
        farmer_scheme.category = "Agriculture"
        self.database.schemes = [farmer_scheme]
        result = {
            "is_sufficient": True,
            "top_similarity": 0.82,
            "chunks": [make_chunk(farmer_scheme, 66, "Benefits")],
        }
        session_id = self._new_session()
        with patch.object(rag_pipeline, "retrieve", return_value=result) as retrieve, patch.object(
            llm_engine,
            "generate_response",
            return_value="Verified farmer benefit information.",
        ), patch.object(
            chat_router.answer_validator,
            "validate",
            return_value=(True, "Verified farmer benefit information.", {}),
        ):
            response = self.client.post(
                "/api/chat",
                json={
                    "session_id": session_id,
                    "message": "I am a farmer. What benefits can I get?",
                    "language": "en",
                },
            )

        self.assertEqual(response.status_code, 200)
        search = retrieve.call_args.kwargs
        self.assertEqual(search["category"], "Agriculture")
        self.assertEqual(search["user_profile"]["occupation"], "farmer")
        self.assertNotIn("has_land", search["user_profile"])

    def test_farmer_intro_is_natural_without_assuming_location_or_land(self):
        session_id = self._new_session()

        with patch.object(rag_pipeline, "retrieve") as retrieve:
            response = self.client.post(
                "/api/chat",
                json={
                    "session_id": session_id,
                    "message": "I am a farmer.",
                    "language": "en",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["intent"], "farmer_intro")
        self.assertIn("crop insurance", response.json()["answer"].casefold())
        self.assertIn(
            "Crop insurance (PMFBY)",
            response.json()["followup_suggestions"],
        )
        profile = conversation_manager.sessions[session_id]["user_profile"]
        self.assertEqual(profile["occupation"], "farmer")
        self.assertNotIn("state", profile)
        self.assertNotIn("has_land", profile)
        self.assertNotIn("has_notified_crop", profile)
        self.assertIsNone(response.json()["eligibility_result"])
        self.assertIsNone(
            conversation_manager.sessions[session_id]["pending_question"]
        )
        retrieve.assert_not_called()

    def test_farmer_general_scheme_enquiry_uses_agriculture_retrieval(self):
        farmer_scheme = make_scheme(
            19,
            "Verified Farmer Assistance",
            "Verified farmer eligibility conditions.",
            "Verified benefit description.",
            "Apply through the official scheme portal.",
            {"occupation": ["farmer"]},
        )
        farmer_scheme.category = "Agriculture"
        result = {
            "is_sufficient": True,
            "top_similarity": 0.82,
            "chunks": [make_chunk(farmer_scheme, 69, "Overview")],
        }
        session_id = self._new_session()
        with patch.object(rag_pipeline, "retrieve", return_value=result) as retrieve, patch.object(
            llm_engine,
            "generate_response",
            return_value="Verified farmer scheme information.",
        ), patch.object(
            chat_router.answer_validator,
            "validate",
            return_value=(True, "Verified farmer scheme information.", {}),
        ):
            response = self.client.post(
                "/api/chat",
                json={
                    "session_id": session_id,
                    "message": "I am a farmer. Which schemes are available?",
                    "language": "en",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(retrieve.call_args.kwargs["category"], "Agriculture")
        self.assertEqual(
            retrieve.call_args.kwargs["user_profile"]["occupation"],
            "farmer",
        )
        self.assertNotIn("state", retrieve.call_args.kwargs["user_profile"])
        self.assertNotIn("has_land", retrieve.call_args.kwargs["user_profile"])

    def test_farmer_eligibility_followups_ask_only_rule_required_state_and_land(self):
        scheme = make_scheme(
            20,
            "Verified Farmer Land Scheme",
            "Farmer occupation, state, and land requirements apply.",
            "Verified benefit description.",
            "Apply through the official scheme portal.",
            {
                "occupation": ["farmer"],
                "states_allowed": ["Karnataka"],
                "land_holding_required": True,
            },
        )
        session_id = self._new_session()
        session = conversation_manager.sessions[session_id]
        session["user_profile"]["occupation"] = "farmer"
        session["last_discussed_scheme"] = chat_router._scheme_followup_context(
            scheme,
        )

        response = self.client.post(
            "/api/chat",
            json={
                "session_id": session_id,
                "message": "Am I eligible for this scheme?",
                "language": "en",
            },
        )
        self.assertEqual(response.json()["eligibility_result"]["status"], "UNKNOWN")
        self.assertEqual(session["pending_question"], "ASK_STATE")
        self.assertIn("Which state do you live in?", response.json()["answer"])
        self.assertNotIn("state", session["user_profile"])
        self.assertNotIn("has_land", session["user_profile"])

        response = self.client.post(
            "/api/chat",
            json={
                "session_id": session_id,
                "message": "Karnataka",
                "language": "en",
            },
        )
        self.assertEqual(response.json()["eligibility_result"]["status"], "UNKNOWN")
        self.assertEqual(session["user_profile"]["state"], "Karnataka")
        self.assertEqual(session["pending_question"], "ASK_LAND_OWNERSHIP")
        self.assertIn("Do you own agricultural land?", response.json()["answer"])
        self.assertNotIn("has_land", session["user_profile"])

        response = self.client.post(
            "/api/chat",
            json={
                "session_id": session_id,
                "message": "Yes",
                "language": "en",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(session["user_profile"]["has_land"])
        self.assertEqual(response.json()["eligibility_result"]["status"], "MATCHED")

    def test_legacy_farmer_state_flow_resumes_using_verified_scheme_requirements(self):
        self.database.schemes = [self._verified_pmkisan_scheme()]
        session_id = self._new_session()
        session = conversation_manager.sessions[session_id]
        session["user_profile"].update({"age": 35, "occupation": "farmer"})
        session["pending_flow"] = "FARMER_AWAITING_STATE"

        response = self.client.post(
            "/api/chat",
            json={
                "session_id": session_id,
                "message": "Karnataka",
                "language": "en",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(session["user_profile"]["state"], "Karnataka")
        self.assertNotIn("occupation", session["user_profile"])
        self.assertNotIn("has_land", session["user_profile"])
        self.assertEqual(response.json()["eligibility_result"]["status"], "UNKNOWN")
        self.assertEqual(session["pending_question"], "ASK_OCCUPATION")
        self.assertNotIn("eligible", response.json()["answer"].casefold())
        self.assertNotIn("ineligible", response.json()["answer"].casefold())

        response = self.client.post(
            "/api/chat",
            json={
                "session_id": session_id,
                "message": "farmer",
                "language": "en",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(session["user_profile"]["occupation"], "farmer")
        self.assertEqual(response.json()["eligibility_result"]["status"], "UNKNOWN")
        self.assertEqual(session["pending_question"], "ASK_LAND_OWNERSHIP")
        self.assertIn("Do you own agricultural land?", response.json()["answer"])
        self.assertNotIn("eligible", response.json()["answer"].casefold())
        self.assertNotIn("ineligible", response.json()["answer"].casefold())

    def test_legacy_farmer_land_flow_resumes_and_evaluates_explicit_answer(self):
        self.database.schemes = [self._verified_pmkisan_scheme()]
        session_id = self._new_session()
        session = conversation_manager.sessions[session_id]
        session["user_profile"].update(
            {
                "occupation": "farmer",
                "age": 35,
                "is_taxpayer": False,
                "state": "Karnataka",
            }
        )
        session["pending_question"] = "ASK_LAND_OWNERSHIP"
        session["pending_flow"] = "FARMER_AWAITING_LAND"

        response = self.client.post(
            "/api/chat",
            json={
                "session_id": session_id,
                "message": "Yes, I own 2 acres.",
                "language": "en",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(session["user_profile"]["has_land"])
        self.assertEqual(session["user_profile"]["land_acres"], 2.0)
        self.assertNotIn("occupation", session["user_profile"])
        self.assertEqual(response.json()["eligibility_result"]["status"], "UNKNOWN")
        self.assertEqual(session["pending_question"], "ASK_OCCUPATION")
        self.assertNotIn("eligible", response.json()["answer"].casefold())
        self.assertNotIn("ineligible", response.json()["answer"].casefold())

        response = self.client.post(
            "/api/chat",
            json={
                "session_id": session_id,
                "message": "farmer",
                "language": "en",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(session["user_profile"]["occupation"], "farmer")
        self.assertEqual(response.json()["eligibility_result"]["status"], "MATCHED")
        self.assertIn("match the structured rules", response.json()["answer"])
        self.assertIsNone(session["pending_question"])
        self.assertIsNone(session["pending_flow"])

    def test_legacy_farmer_flow_can_switch_to_a_general_scheme_enquiry(self):
        scheme = self._verified_pmkisan_scheme()
        self.database.schemes = [scheme]
        result = {
            "is_sufficient": True,
            "top_similarity": 0.82,
            "chunks": [make_chunk(scheme, 70, "Overview")],
        }
        session_id = self._new_session()
        session = conversation_manager.sessions[session_id]
        session["user_profile"].update({"age": 35, "occupation": "farmer"})
        session["pending_question"] = "ASK_STATE"
        session["pending_flow"] = "FARMER_AWAITING_STATE"

        with patch.object(rag_pipeline, "retrieve", return_value=result) as retrieve, patch.object(
            llm_engine,
            "generate_response",
            return_value="You are eligible for PM-KISAN.",
        ), patch.object(
            chat_router.answer_validator,
            "validate",
            return_value=(True, "You are eligible for PM-KISAN.", {}),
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
        retrieve.assert_called_once()
        self.assertEqual(
            retrieve.call_args.kwargs["query"],
            "Tell me about PM-KISAN.",
        )
        self.assertEqual(session["pending_question"], "ASK_OCCUPATION")
        self.assertEqual(session["pending_flow"], "ELIGIBILITY_FLOW")
        self.assertEqual(session["user_profile"]["age"], 35)
        self.assertNotIn("state", session["user_profile"])
        self.assertNotIn("occupation", session["user_profile"])
        self.assertEqual(response.json()["eligibility_result"]["status"], "UNKNOWN")
        self.assertNotIn("you are eligible", response.json()["answer"].casefold())
        self.assertNotIn("you are not eligible", response.json()["answer"].casefold())

    def test_both_reset_paths_clear_owned_transcript_without_recording_confirmation(self):
        class ResetQuery:
            def __init__(self, database, result):
                self.database = database
                self.result = result
                self.filters = []

            def filter(self, *conditions):
                self.filters.extend(conditions)
                return self

            def first(self):
                return self.result

            def delete(self):
                session_filter = next(
                    condition
                    for condition in self.filters
                    if getattr(getattr(condition, "left", None), "key", None)
                    == "session_id"
                )
                target_session = session_filter.right.value
                before = len(self.database.messages)
                self.database.messages[:] = [
                    message
                    for message in self.database.messages
                    if message.session_id != target_session
                ]
                return before - len(self.database.messages)

        class ResetDatabase:
            def __init__(self, session, messages):
                self.session = session
                self.messages = messages

            def query(self, model):
                if model is ChatSession:
                    return ResetQuery(self, self.session)
                if model is ChatMessage:
                    return ResetQuery(self, self.messages)
                raise AssertionError(f"Unexpected model: {model}")

            def commit(self):
                pass

            def rollback(self):
                raise AssertionError("Unexpected rollback")

            def close(self):
                pass

        for path in ("/api/chat/reset", "/api/chat"):
            with self.subTest(path=path):
                session_id = self._new_session()
                session = conversation_manager.sessions[session_id]
                session["user_profile"] = {"occupation": "farmer", "state": "Goa"}
                session["pending_question"] = "ASK_INCOME"
                session["pending_flow"] = "ELIGIBILITY_FLOW"
                session["history"] = [{"role": "user", "text": "old transcript"}]
                db_session = SimpleNamespace(
                    id=session_id,
                    client_id=session["client_id"],
                    title="Old conversation",
                    context_json={
                        "user_profile": {"occupation": "farmer", "state": "Goa"},
                        "pending_question": "ASK_INCOME",
                        "pending_flow": "ELIGIBILITY_FLOW",
                    },
                    updated_at=None,
                )
                messages = [
                    SimpleNamespace(session_id=session_id),
                    SimpleNamespace(session_id=session_id),
                    SimpleNamespace(session_id="another-session"),
                ]
                reset_db = ResetDatabase(db_session, messages)

                with patch(
                    "pipeline.conversation_manager.SessionLocal",
                    return_value=reset_db,
                ):
                    if path == "/api/chat/reset":
                        response = self.client.post(
                            path,
                            json={"session_id": session_id},
                        )
                    else:
                        response = self.client.post(
                            path,
                            json={
                                "session_id": session_id,
                                "message": "reset",
                                "language": "en",
                            },
                        )

                self.assertEqual(response.status_code, 200)
                self.assertEqual(
                    [message.session_id for message in messages],
                    ["another-session"],
                )
                reset_session = conversation_manager.sessions[session_id]
                self.assertEqual(reset_session["user_profile"], {})
                self.assertIsNone(reset_session["pending_question"])
                self.assertIsNone(reset_session["pending_flow"])
                self.assertEqual(reset_session["history"], [])
                self.assertEqual(
                    set(db_session.context_json),
                    {"context_started_at"},
                )

    def test_agriculture_question_does_not_infer_farmer_occupation(self):
        intent, _, _ = intent_recognizer.classify_intent(
            "What agriculture schemes are available?"
        )
        self.assertNotEqual(intent, "FARMER_INTRO")

        session_id = self._new_session()
        no_match = {
            "is_sufficient": False,
            "top_similarity": 0.0,
            "chunks": [],
        }
        with patch.object(rag_pipeline, "retrieve", return_value=no_match):
            response = self.client.post(
                "/api/chat",
                json={
                    "session_id": session_id,
                    "message": "What agriculture schemes are available?",
                    "language": "en",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn(
            "occupation",
            conversation_manager.sessions[session_id]["user_profile"],
        )

    def test_occupation_question_accepts_farmer_followup_and_advances_eligibility(self):
        scheme = make_scheme(
            16,
            "Verified Farmer Scheme",
            "Applicants must be farmers.",
            "Verified benefit description.",
            "Use the official scheme portal.",
            {"occupation": ["farmer"]},
        )
        session_id = self._new_session()
        session = conversation_manager.sessions[session_id]
        session["last_discussed_scheme"] = chat_router._scheme_followup_context(
            scheme,
        )

        response = self.client.post(
            "/api/chat",
            json={
                "session_id": session_id,
                "message": "Am I eligible for this scheme?",
                "language": "en",
            },
        )
        self.assertEqual(response.json()["eligibility_result"]["status"], "UNKNOWN")
        self.assertEqual(session["pending_question"], "ASK_OCCUPATION")

        response = self.client.post(
            "/api/chat",
            json={
                "session_id": session_id,
                "message": "farmer",
                "language": "en",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(session["user_profile"]["occupation"], "farmer")
        self.assertEqual(response.json()["eligibility_result"]["status"], "MATCHED")

    def test_eligibility_unknown_overrides_false_llm_claim(self):
        scheme = make_scheme(
            17,
            "Verified Age-Restricted Scheme",
            "Minimum age applies.",
            "Verified benefit description.",
            "Use the official scheme portal.",
            {"min_age": 18},
        )
        result = {
            "is_sufficient": True,
            "top_similarity": 0.82,
            "chunks": [make_chunk(scheme, 68, "Eligibility")],
        }
        session_id = self._new_session()
        conversation_manager.sessions[session_id]["user_profile"]["occupation"] = "student"
        with patch.object(rag_pipeline, "retrieve", return_value=result), patch.object(
            llm_engine,
            "generate_response",
            return_value="You are eligible for this scheme.",
        ), patch.object(
            chat_router.answer_validator,
            "validate",
            return_value=(
                True,
                "You are eligible for this scheme.",
                {},
            ),
        ):
            response = self.client.post(
                "/api/chat",
                json={
                    "session_id": session_id,
                    "message": "Tell me about this scheme.",
                    "language": "en",
                },
            )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["eligibility_result"]["status"], "UNKNOWN")
        self.assertIn("can’t determine your eligibility", data["answer"])
        self.assertIn("How old are you?", data["answer"])
        self.assertNotIn("you are eligible", data["answer"].casefold())
        self.assertNotIn("you are not eligible", data["answer"].casefold())

    def test_ambiguous_income_benefit_amount_is_not_saved_as_personal_income(self):
        scheme = make_scheme(
            18,
            "Verified Income-Limited Scheme",
            "Family income limit applies.",
            "Verified benefit description.",
            "Use the official scheme portal.",
            {"max_family_income": 100000},
        )
        session_id = self._new_session()
        session = conversation_manager.sessions[session_id]
        session["last_discussed_scheme"] = chat_router._scheme_followup_context(
            scheme,
        )

        response = self.client.post(
            "/api/chat",
            json={
                "session_id": session_id,
                "message": "Am I eligible for this scheme?",
                "language": "en",
            },
        )
        self.assertEqual(response.json()["eligibility_result"]["status"], "UNKNOWN")
        self.assertEqual(session["pending_question"], "ASK_INCOME")

        response = self.client.post(
            "/api/chat",
            json={
                "session_id": session_id,
                "message": "The scheme offers ₹50,000 per year.",
                "language": "en",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("couldn’t tell", response.json()["answer"])
        self.assertNotIn("income", session["user_profile"])
        self.assertEqual(session["pending_question"], "ASK_INCOME")

        response = self.client.post(
            "/api/chat",
            json={
                "session_id": session_id,
                "message": "₹40,000",
                "language": "en",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(session["user_profile"]["income"], 40000)
        self.assertEqual(response.json()["eligibility_result"]["status"], "MATCHED")

    def test_eligibility_followup_asks_for_missing_detail_then_uses_prior_context(self):
        session_id = self._new_session()
        session = conversation_manager.sessions[session_id]
        session["user_profile"]["occupation"] = "student"
        session["last_discussed_scheme"] = chat_router._scheme_followup_context(
            self.vidya,
        )

        response = self.client.post(
            "/api/chat",
            json={
                "session_id": session_id,
                "message": "Am I eligible for this scheme?",
                "language": "en",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["eligibility_result"]["status"], "UNKNOWN")
        self.assertIn("What level or course are you studying?", response.json()["answer"])
        self.assertEqual(session["pending_flow"], "ELIGIBILITY_FLOW")

        response = self.client.post(
            "/api/chat",
            json={
                "session_id": session_id,
                "message": "I am in college.",
                "language": "en",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["eligibility_result"]["status"], "MATCHED")
        self.assertIn("match the structured rules", response.json()["answer"])

    def test_missing_gender_and_crop_are_asked_one_at_a_time_in_all_languages(self):
        self.assertEqual(
            chat_router._eligibility_pending_question({
                "status": "UNKNOWN",
                "missing_criteria": ["Income Tax paying status (Yes/No)"],
            }),
            "ASK_TAXPAYER",
        )
        self.assertEqual(
            chat_router._eligibility_pending_question({
                "status": "UNKNOWN",
                "missing_criteria": ["Gender"],
            }),
            "ASK_GENDER",
        )
        self.assertEqual(
            chat_router._eligibility_pending_question({
                "status": "UNKNOWN",
                "missing_criteria": [
                    "Whether your crop is notified for this scheme",
                ],
            }),
            "ASK_CROP",
        )
        self.assertIsNone(
            chat_router._eligibility_pending_question({
                "status": "MATCHED",
                "missing_criteria": ["Gender"],
            })
        )

        language_prompts = {
            "en": ("What is your gender", "Is your crop notified"),
            "kn": ("ನಿಮ್ಮ ಲಿಂಗ", "ನಿಮ್ಮ ಬೆಳೆ ಅಧಿಸೂಚಿತ"),
            "hi": ("आपका लिंग", "आपकी फसल"),
            "ta": ("உங்கள் பாலினம்", "உங்கள் பயிர்"),
        }
        for language, prompts in language_prompts.items():
            with self.subTest(language=language):
                gender_question = chat_router._eligibility_question_text(
                    "ASK_GENDER",
                    language,
                )
                crop_question = chat_router._eligibility_question_text(
                    "ASK_CROP",
                    language,
                )
                self.assertIn(prompts[0], gender_question)
                self.assertIn(prompts[1], crop_question)

        scheme = make_scheme(
            15,
            "Verified Gender and Crop Scheme",
            "Gender and notified-crop conditions apply.",
            "Verified benefit description.",
            "Use the official scheme portal.",
            {
                "gender": "female",
                "notified_crop_required": True,
            },
        )
        session_id = self._new_session()
        session = conversation_manager.sessions[session_id]
        session["last_discussed_scheme"] = chat_router._scheme_followup_context(
            scheme,
        )

        response = self.client.post(
            "/api/chat",
            json={
                "session_id": session_id,
                "message": "Am I eligible for this scheme?",
                "language": "en",
            },
        )
        self.assertEqual(response.json()["eligibility_result"]["status"], "UNKNOWN")
        self.assertEqual(session["pending_question"], "ASK_GENDER")
        self.assertIn("What is your gender", response.json()["answer"])
        self.assertNotIn("Is your crop notified", response.json()["answer"])

        response = self.client.post(
            "/api/chat",
            json={
                "session_id": session_id,
                "message": "female",
                "language": "en",
            },
        )
        self.assertEqual(response.json()["eligibility_result"]["status"], "UNKNOWN")
        self.assertEqual(session["pending_question"], "ASK_CROP")
        self.assertEqual(session["user_profile"]["gender"], "female")
        self.assertIn("Is your crop notified", response.json()["answer"])

        response = self.client.post(
            "/api/chat",
            json={
                "session_id": session_id,
                "message": "yes",
                "language": "en",
            },
        )
        self.assertEqual(response.json()["eligibility_result"]["status"], "MATCHED")
        self.assertTrue(session["user_profile"]["has_notified_crop"])

    def test_future_age_guidance_uses_only_the_scheme_minimum_age_rule(self):
        age_scheme = make_scheme(
            12,
            "Verified Age-Based Scheme",
            "Minimum age condition applies.",
            "Verified benefit description.",
            "Use the official scheme portal.",
            {"min_age": 18, "max_age": 60},
        )
        session_id = self._new_session()
        session = conversation_manager.sessions[session_id]
        session["user_profile"]["age"] = 16
        session["last_discussed_scheme"] = chat_router._scheme_followup_context(
            age_scheme,
        )

        response = self.client.post(
            "/api/chat",
            json={
                "session_id": session_id,
                "message": "Am I eligible for this scheme?",
                "language": "en",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["eligibility_result"]["status"], "NOT_MATCHED")
        self.assertIn("when you turn 18", response.json()["answer"])
        self.assertNotIn("you are eligible", response.json()["answer"].casefold())

    def test_alternative_scheme_search_excludes_current_scheme(self):
        session_id = self._new_session()
        session = conversation_manager.sessions[session_id]
        session["user_profile"]["occupation"] = "student"
        session["last_discussed_scheme"] = chat_router._scheme_followup_context(
            self.post_matric,
        )
        result = {
            "is_sufficient": True,
            "top_similarity": 0.82,
            "chunks": [make_chunk(self.vidya, 67, "Benefits")],
        }
        with patch.object(rag_pipeline, "retrieve", return_value=result) as retrieve, patch.object(
            llm_engine,
            "generate_response",
            return_value="A verified alternative is available.",
        ) as generate, patch.object(
            chat_router.answer_validator,
            "validate",
            return_value=(True, "A verified alternative is available.", {}),
        ):
            response = self.client.post(
                "/api/chat",
                json={
                    "session_id": session_id,
                    "message": "I am not eligible. Is there another scheme?",
                    "language": "en",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            retrieve.call_args.kwargs["exclude_scheme_ids"],
            [self.post_matric.id],
        )
        self.assertIn(
            self.post_matric.name,
            retrieve.call_args.kwargs["exclude_scheme_names"],
        )
        self.assertTrue(generate.call_args.kwargs["is_alternative"])
        self.assertIn(
            self.post_matric.name,
            generate.call_args.kwargs["excluded_schemes"],
        )

    def test_selected_language_is_preserved_for_personal_updates(self):
        languages = {
            "kn": r"[\u0C80-\u0CFF]",
            "hi": r"[\u0900-\u097F]",
            "ta": r"[\u0B80-\u0BFF]",
        }
        for language, script in languages.items():
            with self.subTest(language=language):
                clarification = chat_router.conversational_templates.get_template(
                    "eligibility_income_clarification",
                    language,
                )
                self.assertRegex(clarification, re.compile(script))
                session_id = self._new_session()
                response = self.client.post(
                    "/api/chat",
                    json={
                        "session_id": session_id,
                        "message": "I am 40 years old.",
                        "language": language,
                    },
                )
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["language"], language)
                self.assertRegex(response.json()["answer"], re.compile(script))

        self.assertEqual(
            chat_router._reply_language("ನಾನು ಮಹಿಳೆ", "en"),
            "en",
        )
        self.assertEqual(
            chat_router._reply_language("I am 40 years old.", "kn"),
            "kn",
        )

        language_ages = {
            "ನನಗೆ 40 ವರ್ಷ": 40,
            "मेरी उम्र 40 साल": 40,
            "எனக்கு 40 வயது": 40,
        }
        for utterance, expected_age in language_ages.items():
            with self.subTest(utterance=utterance):
                profile = conversation_manager.extract_profile_from_text(
                    utterance,
                    {},
                )
                self.assertEqual(profile["age"], expected_age)

    def test_chat_keeps_selected_language_when_translation_is_incomplete(self):
        scheme = make_scheme(
            18,
            "Verified Gender Requirement Scheme",
            "Applicants must meet the gender rule.",
            "Verified benefit description.",
            "Use the official scheme portal.",
            {"gender": "female"},
        )
        session_id = self._new_session()
        session = conversation_manager.sessions[session_id]
        session["last_discussed_scheme"] = chat_router._scheme_followup_context(
            scheme,
        )

        with patch.object(
            chat_router.translator,
            "translate_from_english_with_status",
            side_effect=lambda text, _language: SimpleNamespace(
                text=text,
                complete=False,
            ),
        ):
            response = self.client.post(
                "/api/chat",
                json={
                    "session_id": session_id,
                    "message": "Am I eligible for this scheme?",
                    "language": "kn",
                },
            )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["language"], "kn")
        self.assertEqual(data["eligibility_result"]["status"], "UNKNOWN")
        self.assertIn("ನಿಮ್ಮ ಲಿಂಗ", data["answer"])
        self.assertTrue(data["translation_warnings"])

    def test_unverified_scheme_query_abstains_without_generating_a_claim(self):
        session_id = self._new_session()
        no_match = {
            "is_sufficient": False,
            "top_similarity": 0.0,
            "chunks": [],
        }
        with patch.object(rag_pipeline, "retrieve", return_value=no_match), patch.object(
            llm_engine,
            "generate_response",
        ) as generate:
            response = self.client.post(
                "/api/chat",
                json={
                    "session_id": session_id,
                    "message": "Tell me about the fictional Citizen SuperGrant scheme.",
                    "language": "en",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["retrieval_sufficient"])
        self.assertIn("Verified government information is currently unavailable", response.json()["answer"])
        self.assertNotIn("Citizen SuperGrant", response.json()["answer"])
        generate.assert_not_called()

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
        response = self.client.post(
            "/api/chat",
            json={
                "session_id": session_id,
                "message": "I am studying in college",
                "language": "en",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("Which state", response.json()["answer"])
        self.assertEqual(
            conversation_manager.sessions[session_id]["pending_flow"],
            "STUDENT_AWAITING_STATE",
        )

        result = {
            "is_sufficient": True,
            "top_similarity": 0.82,
            "chunks": [make_chunk(self.post_matric, 60, "Eligibility")],
        }
        with patch.object(rag_pipeline, "retrieve", return_value=result) as retrieve, patch.object(
            llm_engine,
            "generate_response",
            return_value="You are eligible for this scholarship.",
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
        self.assertIn("I am studying in college", call["query"])
        self.assertIn("Maharashtra", call["query"])
        self.assertNotIn("Post-Matric Scholarship Scheme", call["query"])
        self.assertEqual(call["user_profile"]["state"], "Maharashtra")
        self.assertEqual(call["threshold"], 0.60)
        self.assertEqual(response.json()["eligibility_result"]["status"], "UNKNOWN")
        self.assertNotIn(
            "you are eligible",
            response.json()["answer"].casefold(),
        )
        self.assertIn("mode=", log_output.output[0])
        self.assertIn("threshold=0.60", log_output.output[0])
        self.assertIn("top_score=0.820", log_output.output[0])
        self.assertIn("chunk_ids=[60]", log_output.output[0])
        self.assertIn("scheme_ids=[6]", log_output.output[0])
        self.assertIn("abstained=False", log_output.output[0])
        self.assertNotIn("Help me find a scholarship", log_output.output[0])

    def test_student_scheme_query_asks_course_when_state_is_known_and_resumes(self):
        session_id = self._new_session()
        response = self.client.post(
            "/api/chat",
            json={
                "session_id": session_id,
                "message": "I live in Delhi",
                "language": "en",
            },
        )
        self.assertEqual(response.status_code, 200)
        session = conversation_manager.sessions[session_id]
        self.assertEqual(session["user_profile"]["state"], "Delhi")

        with patch.object(rag_pipeline, "retrieve") as retrieve:
            response = self.client.post(
                "/api/chat",
                json={
                    "session_id": session_id,
                    "message": "i am student which schemes apply",
                    "language": "en",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["intent"], "clarify")
        self.assertIn("school", response.json()["answer"].casefold())
        self.assertEqual(session["pending_question"], "ASK_EDUCATION")
        self.assertEqual(session["pending_flow"], "STUDENT_AWAITING_COURSE")
        retrieve.assert_not_called()

        result = {
            "is_sufficient": True,
            "top_similarity": 0.82,
            "chunks": [make_chunk(self.post_matric, 66, "Eligibility")],
        }
        generated_answer = (
            "These verified schemes may be relevant to your studies. "
            "I need a few details to check eligibility."
        )
        with patch.object(
            rag_pipeline,
            "retrieve",
            return_value=result,
        ) as retrieve, patch.object(
            llm_engine,
            "generate_response",
            return_value=generated_answer,
        ), patch.object(
            chat_router.answer_validator,
            "validate",
            return_value=(True, generated_answer, {}),
        ):
            response = self.client.post(
                "/api/chat",
                json={
                    "session_id": session_id,
                    "message": "class 12",
                    "language": "en",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["retrieval_sufficient"])
        self.assertEqual(
            response.json()["eligibility_result"]["status"],
            "UNKNOWN",
        )
        self.assertIn(
            "Which social category",
            response.json()["answer"],
        )
        self.assertEqual(
            session["user_profile"]["education_status"],
            ["school"],
        )
        self.assertEqual(
            session["user_profile"]["education_level"],
            "class_12",
        )
        self.assertIn(
            "i am student which schemes apply class 12",
            retrieve.call_args.kwargs["query"].casefold(),
        )
        self.assertEqual(
            retrieve.call_args.kwargs["user_profile"]["state"],
            "Delhi",
        )

    def test_puc_answer_to_student_course_question_is_saved(self):
        extracted = conversation_manager.extract_profile_from_text(
            "PUC",
            {},
            pending_question="ASK_EDUCATION",
        )

        self.assertEqual(extracted["education_status"], ["school"])
        self.assertEqual(extracted["education_level"], "pu")
        self.assertEqual(extracted["course"], "PUC")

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
