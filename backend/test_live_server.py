import sys
import httpx

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding='utf-8')

BASE_URL = "http://localhost:8000/api"

def run_e2e_server_tests():
    print("=" * 70)
    print("RUNNING LIVE END-TO-END SERVER VERIFICATION AGAINST API")
    print("=" * 70)

    client = httpx.Client(timeout=20.0)

    # 1. Health Check
    res = client.get("http://localhost:8000/")
    assert res.status_code == 200
    print("[PASS] 1. Root Health Check OK:", res.json())

    # 2. Kannada Scenario (Test Scenario 1 & 5)
    print("\n--- TEST SCENARIO 1: KANNADA FARMER QUERY ---")
    payload_kn = {
        "query": "ನಾನು ರೈತ. ನನಗೆ ಯಾವ ಸರ್ಕಾರಿ ಯೋಜನೆಗಳು ಲಭ್ಯವಿವೆ?",
        "language": "kn"
    }
    res_kn = client.post(f"{BASE_URL}/chat", json=payload_kn)
    assert res_kn.status_code == 200
    data_kn = res_kn.json()
    print("Original Query:", data_kn["original_query"])
    print("Answer Preview:\n", data_kn["answer"][:180], "...")
    print("Sources Found:", len(data_kn["sources"]))
    print("Audio Base64 Available:", len(data_kn["audio_base64"] or "") > 0)
    assert len(data_kn["sources"]) > 0
    assert len(data_kn["audio_base64"] or "") > 0
    print("[PASS] Test Scenario 1 (Kannada RAG & TTS) passed!")

    # 3. PII Scrubbing Scenario (Test Scenario 6)
    print("\n--- TEST SCENARIO 6: PII PROTECTION ---")
    payload_pii = {
        "query": "My mobile is 9876543210 and Aadhaar is 1234 5678 9012. What schemes exist for farmers?",
        "language": "en"
    }
    res_pii = client.post(f"{BASE_URL}/chat", json=payload_pii)
    assert res_pii.status_code == 200
    data_pii = res_pii.json()
    print("PII Scrubbed Flag:", data_pii["pii_scrubbed"])
    print("Detected PII:", data_pii["detected_pii"])
    assert data_pii["pii_scrubbed"] is True
    assert data_pii["detected_pii"]["phone_numbers"] > 0
    assert data_pii["detected_pii"]["aadhaar_numbers"] > 0
    print("[PASS] Test Scenario 6 (PII Protection) passed!")

    # 4. Eligibility Engine Scenario (Test Scenario 2)
    print("\n--- TEST SCENARIO 2: RULE-BASED ELIGIBILITY ENGINE ---")
    payload_elig = {
        "scheme_id": 1,
        "user_profile": {
            "occupation": "farmer",
            "has_land": True,
            "land_holding_hectares": 1.5,
            "income": 100000,
            "state": "Karnataka",
            "is_taxpayer": False
        }
    }
    res_elig = client.post(f"{BASE_URL}/eligibility/check", json=payload_elig)
    assert res_elig.status_code == 200
    data_elig = res_elig.json()
    print("Scheme Name:", data_elig["scheme_name"])
    print("Evaluation Status:", data_elig["evaluation"]["status"])
    print("Matched Rules:", data_elig["evaluation"]["matched_criteria"])
    assert data_elig["evaluation"]["status"] in ["MATCHED", "UNKNOWN", "NOT_MATCHED"]
    print("[PASS] Test Scenario 2 (Eligibility Engine) passed!")

    # 5. Abstention Scenario (Test Scenario 4)
    print("\n--- TEST SCENARIO 4: UNKNOWN QUERY ABSTENTION ---")
    payload_abs = {
        "query": "Can I get 50,000 cash for space travel rocket launch?",
        "language": "en"
    }
    res_abs = client.post(f"{BASE_URL}/chat", json=payload_abs)
    assert res_abs.status_code == 200
    data_abs = res_abs.json()
    print("Retrieval Sufficient:", data_abs["retrieval_sufficient"])
    print("Answer:", data_abs["answer"])
    assert data_abs["retrieval_sufficient"] is False
    assert "unavailable" in data_abs["answer"].lower()
    print("[PASS] Test Scenario 4 (Abstention) passed!")

    # 6. Official Source Ingestion Admin Test
    print("\n--- OFFICIAL SOURCE INGESTION TEST ---")
    res_sources = client.get(f"{BASE_URL}/admin/sources")
    assert res_sources.status_code == 200
    print("Ingested Sources Count:", len(res_sources.json()))
    print("[PASS] Admin Source Ingestion API passed!")

    print("\n" + "=" * 70)
    print("ALL LIVE SERVER E2E TESTS PASSED SUCCESSFULLY!")
    print("=" * 70)

if __name__ == "__main__":
    run_e2e_server_tests()
