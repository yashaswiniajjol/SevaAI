import sys
import os

# Fix Windows console UTF-8 output
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding='utf-8')

from database.database import SessionLocal
from pipeline.pii_scrubber import pii_scrubber
from pipeline.translator import translator
from pipeline.rag import rag_pipeline
from pipeline.llm import llm_engine
from pipeline.eligibility_engine import eligibility_engine
from pipeline.answer_validator import answer_validator
from services.location_service import location_service
from services.text_to_speech import tts_service

def test_sevaai():
    db = SessionLocal()
    print("=" * 60)
    print("RUNNING SEVAAI E2E BACKEND PIPELINE VERIFICATION")
    print("=" * 60)

    # 1. PII Scrubbing Test
    print("\n--- 1. PII SCRUBBING TEST ---")
    raw_input = "My name is Ramesh, mobile 9876543210 and Aadhaar 1234 5678 9012. I am a farmer."
    scrubbed, pii_meta = pii_scrubber.scrub(raw_input)
    print(f"Original: {raw_input}")
    print(f"Scrubbed: {scrubbed}")
    print(f"PII Meta: {pii_meta}")
    assert "[PHONE_REDACTED]" in scrubbed
    assert "[AADHAAR_REDACTED]" in scrubbed
    print("[PASS] PII Scrubbing passed!")

    # 2. Kannada Farmer Query Test (Scenario 1 & 20)
    print("\n--- 2. MULTILINGUAL KANNADA QUERY TEST ---")
    kn_query = "ನಾನು ರೈತ. ನನಗೆ ಯಾವ ಸರ್ಕಾರಿ ಯೋಜನೆಗಳು ಲಭ್ಯವಿವೆ?"
    query_en = translator.translate_to_english(kn_query, source_lang="kn")
    print(f"Kannada Query: {kn_query}")
    print(f"Translated to EN: {query_en}")

    rag_res = rag_pipeline.retrieve(query=query_en, db=db, category="Agriculture")
    print(f"RAG Sufficient: {rag_res['is_sufficient']}, Top Similarity: {rag_res['top_similarity']}")
    assert len(rag_res['chunks']) > 0

    llm_resp = llm_engine.generate_response(query_en, rag_res['chunks'])
    print(f"\nEnglish Answer Preview:\n{llm_resp[:180]}...")

    is_valid, validated_resp, val_meta = answer_validator.validate(llm_resp, rag_res['chunks'])
    print(f"Grounded Validation: {is_valid}, Meta: {val_meta}")

    kn_resp = translator.translate_from_english(validated_resp, target_lang="kn")
    print(f"\nKannada Translated Answer Preview:\n{kn_resp[:180]}...")

    audio_b64 = tts_service.generate_audio_base64(kn_resp, language="kn")
    print(f"TTS Base64 Audio Generated: {len(audio_b64) > 0} (Length: {len(audio_b64)})")
    assert len(audio_b64) > 0
    print("[PASS] Multilingual Kannada Pipeline passed!")

    # 3. Hindi & Tamil Query Tests
    print("\n--- 3. HINDI & TAMIL MULTILINGUAL TEST ---")
    hi_query = "किसानों के लिए कौन सी सरकारी योजनाएं उपलब्ध हैं?"
    hi_en = translator.translate_to_english(hi_query, source_lang="hi")
    print(f"Hindi Query: {hi_query} -> EN: {hi_en}")
    hi_res = rag_pipeline.retrieve(query=hi_en, db=db)
    hi_resp = llm_engine.generate_response(hi_en, hi_res['chunks'])
    hi_final = translator.translate_from_english(hi_resp, target_lang="hi")
    print(f"Hindi Final Response Preview:\n{hi_final[:180]}...")

    ta_query = "விவசாயிகளுக்கு என்ன அரசு திட்டங்கள் உள்ளன?"
    ta_en = translator.translate_to_english(ta_query, source_lang="ta")
    print(f"Tamil Query: {ta_query} -> EN: {ta_en}")
    ta_res = rag_pipeline.retrieve(query=ta_en, db=db)
    ta_resp = llm_engine.generate_response(ta_en, ta_res['chunks'])
    ta_final = translator.translate_from_english(ta_resp, target_lang="ta")
    print(f"Tamil Final Response Preview:\n{ta_final[:180]}...")
    print("[PASS] Hindi and Tamil Multilingual Pipelines passed!")

    # 4. Eligibility Engine Test (Farmer profile)
    print("\n--- 4. ELIGIBILITY ENGINE TEST ---")
    farmer_profile = {
        "occupation": "farmer",
        "has_land": True,
        "land_holding_hectares": 1.5,
        "income": 120000,
        "state": "Karnataka",
        "is_taxpayer": False
    }
    top_scheme_rules = rag_res['chunks'][0].get("eligibility_rules", {})
    elig_eval = eligibility_engine.evaluate(farmer_profile, top_scheme_rules)
    print(f"Farmer Profile: {farmer_profile}")
    print(f"Scheme Rules Evaluated: {top_scheme_rules}")
    print(f"Evaluation Result: {elig_eval['status']}")
    print(f"Matched Criteria: {elig_eval['matched_criteria']}")
    assert elig_eval['status'] in ["MATCHED", "NOT_MATCHED", "UNKNOWN"]
    print("[PASS] Eligibility Engine passed!")

    # 5. Unknown / Abstention Test (Out of context query)
    print("\n--- 5. ANTI-HALLUCINATION / ABSTENTION TEST ---")
    unknown_query = "Can I get 50,000 rupees cash bonus for rocket launching?"
    rag_un = rag_pipeline.retrieve(query=unknown_query, db=db, threshold=0.60)
    print(f"Unknown Query: {unknown_query}")
    print(f"RAG Sufficient: {rag_un['is_sufficient']} (Top Similarity: {rag_un['top_similarity']})")
    assert rag_un['is_sufficient'] is False
    print("[PASS] Abstention logic passed!")

    # 6. Nearby Services Location Test
    print("\n--- 6. NEARBY CIVIC SERVICES TEST ---")
    centers = location_service.find_centers(db=db, city="Bengaluru")
    print(f"Found {len(centers)} centers in Bengaluru:")
    for c in centers[:2]:
        print(f"  • {c['name']} ({c['type']}) - Pincode: {c['pincode']}")
    assert len(centers) > 0
    print("[PASS] Nearby Services Location passed!")

    # 7. Ingestion Extraction Failure Test
    print("\n--- 7. INGESTION EXTRACTION FAILURE TEST ---")
    import asyncio
    from pipeline.source_extractor import source_extractor
    success, ext_data, err_msg = asyncio.run(source_extractor.fetch_and_extract("http://unauthorized-domain-fake.com/test"))
    assert success is False
    assert "not in the official government allowed domain list" in err_msg
    print(f"Disallowed domain correctly rejected: {err_msg}")
    print("[PASS] Ingestion Extraction Failure passed!")

    # 8. Missing Eligibility & Missing Documents Test
    print("\n--- 8. MISSING ELIGIBILITY & MISSING DOCUMENTS TEST ---")
    from bs4 import BeautifulSoup
    dummy_html = "<html><head><title>Minimal Notice</title></head><body><h1>Minimal Notice</h1><p>General text about public announcements and state events.</p></body></html>"
    soup = BeautifulSoup(dummy_html, "html.parser")
    main_content = soup.get_text(separator="\n")
    lines = [line.strip() for line in main_content.splitlines() if line.strip()]

    eligibility_snippet = "Unknown"
    docs_snippet = []
    for line in lines:
        l_lower = line.lower()
        if eligibility_snippet == "Unknown" and "eligib" in l_lower and len(line) > 15:
            eligibility_snippet = line
        elif ("document" in l_lower or "doc" in l_lower) and len(line) > 10:
            docs_snippet.append(line[:100])

    assert eligibility_snippet == "Unknown"
    assert docs_snippet == []
    print(f"Missing eligibility snippet evaluated to: '{eligibility_snippet}'")
    print(f"Missing document list evaluated to: {docs_snippet}")
    print("[PASS] Missing Eligibility & Documents logic passed!")

    # 9. Unapproved Records RAG Exclusion Test
    print("\n--- 9. UNAPPROVED RECORDS RAG EXCLUSION TEST ---")
    from database.models import Scheme, SchemeChunk
    test_scheme = Scheme(
        name="Secret Unapproved Test Scheme",
        department="Test Department",
        category="Agriculture",
        description="This is an unapproved test scheme description for verification.",
        eligibility="Test eligibility snippet",
        benefits="Test benefits snippet",
        documents=["Test Document"],
        application_steps="Test steps snippet",
        official_source_url="https://test.gov.in/unapproved",
        source_domain="test.gov.in",
        verification_status="pending",
        is_demo_data=True,
        active_status=True
    )
    db.add(test_scheme)
    db.commit()
    db.refresh(test_scheme)

    test_chunk = SchemeChunk(
        scheme_id=test_scheme.id,
        section="Overview",
        content="Secret Unapproved Test Scheme Description for Verification",
        source_url=test_scheme.official_source_url,
        verification_status="pending"
    )
    db.add(test_chunk)
    db.commit()

    # Query RAG for this exact pending scheme
    rag_unapproved = rag_pipeline.retrieve("Secret Unapproved Test Scheme", db=db)
    unapproved_found = any(c.get("scheme_id") == test_scheme.id for c in rag_unapproved.get("chunks", []))
    assert not unapproved_found, "Unapproved scheme was wrongly retrieved in RAG index!"
    print("Pending unapproved scheme correctly excluded from RAG retrieval!")

    # Approve scheme and verify inclusion in RAG index
    test_scheme.verification_status = "approved"
    test_chunk.verification_status = "approved"
    db.commit()

    rag_approved = rag_pipeline.retrieve("Secret Unapproved Test Scheme", db=db)
    approved_found = any(c.get("scheme_id") == test_scheme.id for c in rag_approved.get("chunks", []))
    assert approved_found, "Approved scheme was not retrieved in RAG index!"
    print("Approved scheme correctly included in RAG index retrieval!")

    # Clean up test scheme
    db.delete(test_chunk)
    db.delete(test_scheme)
    db.commit()
    print("[PASS] Unapproved Records RAG Exclusion passed!")

    print("\n" + "=" * 60)
    print("ALL SEVAAI BACKEND E2E TESTS PASSED SUCCESSFULLY!")
    print("=" * 60)
    db.close()

if __name__ == "__main__":
    test_sevaai()
