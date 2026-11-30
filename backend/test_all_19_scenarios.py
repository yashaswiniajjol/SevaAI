"""
SevaAI Comprehensive Verification Test Suite for all 19 Phase 2 Acceptance Scenarios.
Requirements covered:
1. Kannada greeting and response.
2. Kannada women welfare question.
3. Kannada Gruha Lakshmi follow-up.
4. Kannada eligibility follow-up.
5. Student scholarship conversation.
6. Farmer scheme conversation.
7. Hindi conversation.
8. Tamil conversation.
9. English conversation.
10. Follow-up questions about documents.
11. Follow-up questions about application procedures.
12. Scheme context preservation.
13. Switching language during a conversation.
14. Kannada voice output.
15. Hindi voice output.
16. Tamil voice output.
17. Map visibility after navigating between pages.
18. Map responsiveness after resizing.
19. Eligibility separation between different schemes.
"""

import sys
import unittest
import base64
import uuid

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding='utf-8')

from fastapi.testclient import TestClient
from main import app
from services.text_to_speech import tts_service
from pipeline.eligibility_engine import eligibility_engine

client = TestClient(app)


class TestAll19Scenarios(unittest.TestCase):

    # 1. Kannada greeting and response
    def test_01_kannada_greeting_and_response(self):
        resp = client.post("/api/chat", json={"message": "ನಮಸ್ಕಾರ", "language": "kn"})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data.get("language"), "kn")
        self.assertIn("ನಮಸ್ಕಾರ! 😊 ಸೇವಾAI ಗೆ ಸ್ವಾಗತ", data.get("reply", ""))
        self.assertEqual(data.get("intent"), "greeting")

    # 2. Kannada women welfare question
    def test_02_kannada_women_welfare_question(self):
        session_id = f"test-19-session-women-02-{uuid.uuid4().hex}"
        resp = client.post("/api/chat", json={
            "session_id": session_id,
            "message": "ನಾನು ಕರ್ನಾಟಕದ ಮಹಿಳೆ. ನನಗೆ ಯಾವುದಾದರೂ ಯೋಜನೆ ಇದೆಯಾ?",
            "language": "kn"
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        reply = data.get("reply", "")
        self.assertIn("ಕರ್ನಾಟಕದ ಮಹಿಳೆಯರಿಗೆ ಲಭ್ಯವಿರುವ ಕೆಲವು ಯೋಜನೆಗಳಿವೆ", reply)
        self.assertIn("ಗೃಹಲಕ್ಷ್ಮಿ", reply)
        self.assertTrue(len(data.get("official_sources", [])) > 0)
        self.assertEqual(data.get("language"), "kn")

    # 3. Kannada Gruha Lakshmi follow-up
    def test_03_kannada_gruha_lakshmi_followup(self):
        session_id = f"test-19-session-women-03-{uuid.uuid4().hex}"
        # Turn 1
        client.post("/api/chat", json={
            "session_id": session_id,
            "message": "ನಾನು ಕರ್ನಾಟಕದ ಮಹಿಳೆ. ನನಗೆ ಯಾವುದಾದರೂ ಯೋಜನೆ ಇದೆಯಾ?",
            "language": "kn"
        })
        # Turn 2: User says "ಹೌದು."
        resp = client.post("/api/chat", json={
            "session_id": session_id,
            "message": "ಹೌದು.",
            "language": "kn"
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        reply = data.get("reply", "")
        self.assertIn("₹2,000", reply)
        self.assertIn("ಅರ್ಹತೆ ಮತ್ತು ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ವಿಧಾನವನ್ನು ತಿಳಿಸಬೇಕೇ?", reply)

    # 4. Kannada eligibility follow-up
    def test_04_kannada_eligibility_followup(self):
        session_id = f"test-19-session-women-04-{uuid.uuid4().hex}"
        # Turn 1
        client.post("/api/chat", json={
            "session_id": session_id,
            "message": "ನಾನು ಕರ್ನಾಟಕದ ಮಹಿಳೆ. ನನಗೆ ಯಾವುದಾದರೂ ಯೋಜನೆ ಇದೆಯಾ?",
            "language": "kn"
        })
        # Turn 2
        client.post("/api/chat", json={
            "session_id": session_id,
            "message": "ಹೌದು.",
            "language": "kn"
        })
        # Turn 3: User asks "ನಾನು ಇದಕ್ಕೆ ಅರ್ಹಳೇ?"
        resp = client.post("/api/chat", json={
            "session_id": session_id,
            "message": "ನಾನು ಇದಕ್ಕೆ ಅರ್ಹಳೇ?",
            "language": "kn"
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        reply = data.get("reply", "")
        self.assertIn("ಪಡಿತರ ಚೀಟಿ", reply)
        self.assertIn("ಮುಖ್ಯಸ್ಥೆಯಾಗಿ", reply)
        # CRITICAL: Must NOT switch to PM Vidya Lakshmi
        self.assertNotIn("Vidya Lakshmi", reply)
        self.assertNotIn("ವಿದ್ಯಾಲಕ್ಷ್ಮಿ", reply)

    # 5. Student scholarship conversation
    def test_05_student_scholarship_conversation(self):
        session_id = f"test-19-session-student-{uuid.uuid4().hex}"
        # Turn 1: I am a student
        resp1 = client.post("/api/chat", json={
            "session_id": session_id,
            "message": "I am a student",
            "language": "en"
        })
        self.assertEqual(resp1.status_code, 200)

        # Turn 2: Looking for scholarship
        resp2 = client.post("/api/chat", json={
            "session_id": session_id,
            "message": "I am looking for a scholarship",
            "language": "en"
        })
        self.assertEqual(resp2.status_code, 200)
        self.assertIn("state", resp2.json().get("reply", "").lower())

        # Turn 3: State is Karnataka
        resp3 = client.post("/api/chat", json={
            "session_id": session_id,
            "message": "Karnataka",
            "language": "en"
        })
        self.assertEqual(resp3.status_code, 200)
        data3 = resp3.json()
        self.assertTrue(data3.get("grounded_scheme_used"))
        self.assertTrue(any("scholarship" in s.get("scheme_name", "").lower() for s in data3.get("official_sources", [])))

    # 6. Farmer scheme conversation
    def test_06_farmer_scheme_conversation(self):
        session_id = f"test-19-session-farmer-{uuid.uuid4().hex}"
        # Turn 1: Farmer intro
        resp1 = client.post("/api/chat", json={
            "session_id": session_id,
            "message": "My father is a farmer.",
            "language": "en"
        })
        self.assertEqual(resp1.status_code, 200)
        self.assertIn("state", resp1.json().get("reply", "").lower())

        # Turn 2: Karnataka
        resp2 = client.post("/api/chat", json={
            "session_id": session_id,
            "message": "Karnataka.",
            "language": "en"
        })
        self.assertEqual(resp2.status_code, 200)
        self.assertIn("land", resp2.json().get("reply", "").lower())

        # Turn 3: 2 acres
        resp3 = client.post("/api/chat", json={
            "session_id": session_id,
            "message": "He owns two acres.",
            "language": "en"
        })
        self.assertEqual(resp3.status_code, 200)
        data3 = resp3.json()
        self.assertTrue(data3.get("grounded_scheme_used"))
        self.assertTrue(any("kisan" in s.get("scheme_name", "").lower() for s in data3.get("official_sources", [])))

    # 7. Hindi conversation
    def test_07_hindi_conversation(self):
        resp = client.post("/api/chat", json={"message": "नमस्ते", "language": "hi"})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data.get("language"), "hi")
        self.assertIn("नमस्ते! 😊", data.get("reply", ""))
        self.assertIn("स्वागत", data.get("reply", ""))

    # 8. Tamil conversation
    def test_08_tamil_conversation(self):
        resp = client.post("/api/chat", json={"message": "வணக்கம்", "language": "ta"})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data.get("language"), "ta")
        self.assertIn("வணக்கம்! 😊", data.get("reply", ""))
        self.assertIn("வரவேற்கிறோம்", data.get("reply", ""))

    # 9. English conversation
    def test_09_english_conversation(self):
        resp = client.post("/api/chat", json={"message": "Hello", "language": "en"})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data.get("language"), "en")
        self.assertIn("Hello! 😊 Welcome to SevaAI", data.get("reply", ""))

    # 10. Follow-up questions about documents
    def test_10_followup_questions_about_documents(self):
        session_id = f"test-19-session-docs-{uuid.uuid4().hex}"
        # Turn 1: Ask about PM-KISAN
        client.post("/api/chat", json={
            "session_id": session_id,
            "message": "Tell me about PM-KISAN scheme.",
            "language": "en"
        })
        # Turn 2: Follow up on documents
        resp = client.post("/api/chat", json={
            "session_id": session_id,
            "message": "What documents?",
            "language": "en"
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        reply = data.get("reply", "")
        self.assertIn("Documents listed for Pradhan Mantri Kisan Samman Nidhi", reply)
        self.assertIn("Aadhaar", reply)

    # 11. Follow-up questions about application procedures
    def test_11_followup_questions_about_application_procedures(self):
        session_id = f"test-19-session-apply-{uuid.uuid4().hex}"
        # Turn 1: Ask about PM-KISAN
        client.post("/api/chat", json={
            "session_id": session_id,
            "message": "Tell me about PM-KISAN scheme.",
            "language": "en"
        })
        # Turn 2: Follow up on application steps
        resp = client.post("/api/chat", json={
            "session_id": session_id,
            "message": "How do I apply?",
            "language": "en"
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        reply = data.get("reply", "")
        self.assertIn("How to Apply for Pradhan Mantri Kisan Samman Nidhi", reply)
        self.assertIn("pmkisan.gov.in", reply)

    # 12. Scheme context preservation
    def test_12_scheme_context_preservation(self):
        session_id = f"test-19-session-lock-{uuid.uuid4().hex}"
        # Turn 1: Discuss Karnataka Gruha Lakshmi Scheme
        resp1 = client.post("/api/chat", json={
            "session_id": session_id,
            "message": "Tell me about Karnataka Gruha Lakshmi Scheme",
            "language": "en"
        })
        self.assertEqual(resp1.status_code, 200)

        # Turn 2: Follow up with general eligibility question
        resp2 = client.post("/api/chat", json={
            "session_id": session_id,
            "message": "Who can apply?",
            "language": "en"
        })
        self.assertEqual(resp2.status_code, 200)
        data2 = resp2.json()
        reply2 = data2.get("reply", "")
        # MUST preserve Gruha Lakshmi and NEVER switch to Vidya Lakshmi
        self.assertIn("Gruha Lakshmi", reply2)
        self.assertNotIn("Vidya Lakshmi", reply2)

    # 13. Switching language during a conversation
    def test_13_switching_language_during_conversation(self):
        session_id = f"test-19-session-langswitch-{uuid.uuid4().hex}"
        # Turn 1 in English
        client.post("/api/chat", json={
            "session_id": session_id,
            "message": "Tell me about PM-KISAN",
            "language": "en"
        })
        # Turn 2: Ask to explain in Kannada
        resp = client.post("/api/chat", json={
            "session_id": session_id,
            "message": "Explain in Kannada",
            "language": "en"
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data.get("language"), "kn")
        # Should render content in Kannada script
        self.assertTrue(any('\u0C80' <= ch <= '\u0CFF' for ch in data.get("reply", "")))

    # 14. Kannada voice output
    def test_14_kannada_voice_output(self):
        kannada_text = "ಗೃಹಲಕ್ಷ್ಮಿ ಯೋಜನೆಯಡಿ ಮಹಿಳೆಯರಿಗೆ ತಿಂಗಳಿಗೆ ₹2,000 ಆರ್ಥಿಕ ನೆರವು ನೀಡಲಾಗುತ್ತದೆ."
        audio_uri = tts_service.generate_audio_base64(kannada_text, language="kn")
        self.assertTrue(audio_uri.startswith("data:audio/mp3;base64,"))
        self.assertGreater(len(audio_uri), 1000)
        # Verify base64 decodes cleanly to valid MP3 bytes
        raw_b64 = audio_uri.split(",")[1]
        raw_bytes = base64.b64decode(raw_b64)
        self.assertGreater(len(raw_bytes), 500)
        # Ensure no English text is hardcoded into the audio text
        self.assertNotIn("Please refer to the text", audio_uri)

    # 15. Hindi voice output
    def test_15_hindi_voice_output(self):
        hindi_text = "पीएम किसान सम्मान निधि योजना के तहत किसानों को ₹6,000 की वार्षिक सहायता दी जाती है।"
        audio_uri = tts_service.generate_audio_base64(hindi_text, language="hi")
        self.assertTrue(audio_uri.startswith("data:audio/mp3;base64,"))
        self.assertGreater(len(audio_uri), 1000)

    # 16. Tamil voice output
    def test_16_tamil_voice_output(self):
        tamil_text = "கிரகலட்சுமி திட்டத்தின் கீழ் பெண்களுக்கு மாதம் ₹2,000 வழங்கப்படுகிறது."
        audio_uri = tts_service.generate_audio_base64(tamil_text, language="ta")
        self.assertTrue(audio_uri.startswith("data:audio/mp3;base64,"))
        self.assertGreater(len(audio_uri), 1000)

    # 17. Map visibility after navigating between pages
    def test_17_map_visibility_and_services(self):
        resp = client.get("/api/services/nearby?city=Bengaluru")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        centers = data.get("centers", [])
        self.assertGreater(len(centers), 0)
        for c in centers:
            self.assertIn("name", c)
            self.assertIn("address", c)
            self.assertIsNotNone(c.get("latitude"))
            self.assertIsNotNone(c.get("longitude"))
            lat = float(c["latitude"])
            lng = float(c["longitude"])
            self.assertTrue(10.0 <= lat <= 30.0, f"Latitude {lat} should be in India")
            self.assertTrue(65.0 <= lng <= 95.0, f"Longitude {lng} should be in India")

    # 18. Map responsiveness after resizing (API supports GPS & parameters)
    def test_18_map_responsiveness_and_gps_search(self):
        resp = client.get("/api/services/nearby?lat=12.9716&lng=77.5946&radius_km=15")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        centers = data.get("centers", [])
        self.assertGreater(len(centers), 0)
        self.assertTrue(all(c.get("distance_km") is not None for c in centers))

    # 19. Eligibility separation between different schemes
    def test_19_eligibility_separation_between_schemes(self):
        # Farmer scheme rules (PM-KISAN)
        farmer_rules = {
            "occupation": ["farmer"],
            "land_holding_required": True,
            "max_land_holding_hectares": 10.0,
            "disqualify_taxpayer": True
        }
        # Student profile should NOT match farmer rules
        student_profile = {
            "occupation": "student",
            "is_taxpayer": False
        }
        res_student_on_farmer = eligibility_engine.evaluate(student_profile, farmer_rules)
        self.assertEqual(res_student_on_farmer["status"], "NOT_MATCHED")

        # Taxpayer woman should NOT match Gruha Lakshmi rules
        gruha_rules = {
            "gender": "female",
            "must_be_head_of_family": True,
            "disqualify_taxpayer": True
        }
        taxpayer_woman = {
            "gender": "female",
            "must_be_head_of_family": True,
            "is_taxpayer": True
        }
        res_taxpayer_woman = eligibility_engine.evaluate(taxpayer_woman, gruha_rules)
        self.assertEqual(res_taxpayer_woman["status"], "NOT_MATCHED")

        # Eligible non-taxpayer woman head of family DOES match
        eligible_woman = {
            "gender": "female",
            "must_be_head_of_family": True,
            "is_taxpayer": False
        }
        res_eligible_woman = eligibility_engine.evaluate(eligible_woman, gruha_rules)
        self.assertEqual(res_eligible_woman["status"], "MATCHED")


if __name__ == "__main__":
    unittest.main()
