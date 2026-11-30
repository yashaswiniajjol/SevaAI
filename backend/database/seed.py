import os
import sys
import json
from datetime import datetime, timezone

# Ensure root backend dir is in sys.path
backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from database.database import engine, SessionLocal, Base, ensure_schema_migrations
from database.models import Scheme, SchemeChunk, SourceIngestion, CivicCenter
from pipeline.document_utils import normalize_document_names

def seed_database():
    Base.metadata.create_all(bind=engine)
    ensure_schema_migrations()
    db = SessionLocal()

    try:
        # 1. Seed or synchronize civic centers
        civic_centers = [
            {
                "name": "Grama One Civic Service Kendra - PB Road Davanagere",
                "type": "Grama One (Seva Sindhu)",
                "address": "PB Road, Near MCC B Block, Davanagere",
                "city": "Davanagere",
                "district": "Davanagere",
                "state": "Karnataka",
                "pincode": "577004",
                "contact_phone": "080-22230280 (Grama One Helpline)",
                "latitude": "14.4385",
                "longitude": "75.9180"
            },
            {
                "name": "Karnataka One Citizen Service Kendra - Vidyanagar",
                "type": "Karnataka One (CSC)",
                "address": "Main Road, Vidyanagar, Davanagere",
                "city": "Davanagere",
                "district": "Davanagere",
                "state": "Karnataka",
                "pincode": "577005",
                "contact_phone": "080-22230282 (Karnataka One Helpline)",
                "latitude": "14.4420",
                "longitude": "75.9250"
            },
            {
                "name": "Tehsildar Office & Civic Administrative Complex - Davanagere",
                "type": "Tehsildar Office",
                "address": "DC Office Road, Karur Industrial Area, Davanagere",
                "city": "Davanagere",
                "district": "Davanagere",
                "state": "Karnataka",
                "pincode": "577006",
                "contact_phone": "08192-220011",
                "latitude": "14.4310",
                "longitude": "75.9050"
            },
            {
                "name": "Bangalore One Civic Service Center - Jayanagar",
                "type": "Bangalore One (CSC)",
                "address": "4th Block, Near Complex Bus Stop, Jayanagar",
                "city": "Bengaluru",
                "district": "Bengaluru Urban",
                "state": "Karnataka",
                "pincode": "560011",
                "contact_phone": "080-22221188",
                "latitude": "12.9250",
                "longitude": "77.5938"
            },
            {
                "name": "Seva Sindhu Kendra - Indiranagar",
                "type": "Seva Sindhu",
                "address": "100 Feet Road, HAL 2nd Stage, Indiranagar",
                "city": "Bengaluru",
                "district": "Bengaluru Urban",
                "state": "Karnataka",
                "pincode": "560038",
                "contact_phone": "080-22230282 (Seva Sindhu Helpline)",
                "latitude": "12.9784",
                "longitude": "77.6408"
            },
            {
                "name": "Tehsildar Office & Civic Kendra - Mysuru",
                "type": "Tehsildar Office",
                "address": "DC Office Complex, Krishnaraja Boulevard",
                "city": "Mysuru",
                "district": "Mysuru",
                "state": "Karnataka",
                "pincode": "570005",
                "contact_phone": "0821-2422100",
                "latitude": "12.3052",
                "longitude": "76.6552"
            },
            {
                "name": "Tamil Nadu e-Seva Centre - T. Nagar",
                "type": "e-Seva Center (TNeGA)",
                "address": "Usman Road, T. Nagar",
                "city": "Chennai",
                "district": "Chennai",
                "state": "Tamil Nadu",
                "pincode": "600017",
                "contact_phone": "1100 (TNeGA Helpline)",
                "latitude": "13.0418",
                "longitude": "80.2341"
            },
            {
                "name": "CSC e-Governance Services Center - Connaught Place",
                "type": "Common Service Center (CSC)",
                "address": "Block B, Inner Circle, Connaught Place",
                "city": "New Delhi",
                "district": "New Delhi",
                "state": "Delhi",
                "pincode": "110001",
                "contact_phone": "14599 (National CSC Helpline)",
                "latitude": "28.6315",
                "longitude": "77.2167"
            }
        ]

        for cc in civic_centers:
            existing = db.query(CivicCenter).filter(CivicCenter.name == cc["name"]).first()
            if not existing:
                center = CivicCenter(**cc)
                db.add(center)
            else:
                for k, v in cc.items():
                    setattr(existing, k, v)
        db.commit()

        # 2. Insert schemes from data/schemes.json without overwriting managed records.
        json_path = os.path.join(backend_dir, "data", "schemes.json")
        if os.path.exists(json_path):
            with open(json_path, "r", encoding="utf-8") as f:
                schemes_data = json.load(f)

            for s_data in schemes_data:
                scheme = db.query(Scheme).filter(Scheme.id == s_data["id"]).first()
                is_new_scheme = scheme is None

                if is_new_scheme:
                    fetched_at = datetime.fromisoformat(s_data["last_fetched_at"].replace("Z", "+00:00")) if s_data.get("last_fetched_at") else None
                    verified_at = datetime.fromisoformat(s_data["last_verified_at"].replace("Z", "+00:00")) if s_data.get("last_verified_at") else None
                    scheme = Scheme(
                        id=s_data["id"],
                        name=s_data["name"],
                        department=s_data["department"],
                        category=s_data["category"],
                        description=s_data["description"],
                        target_beneficiaries=s_data.get("target_beneficiaries", ""),
                        eligibility=s_data["eligibility"],
                        eligibility_rules=s_data.get("eligibility_rules", {}),
                        benefits=s_data["benefits"],
                        documents=s_data["documents"],
                        application_steps=s_data["application_steps"],
                        application_mode=s_data.get("application_mode", "Online & Offline"),
                        application_location=s_data.get("application_location", ""),
                        official_source_url=s_data["official_source_url"],
                        source_domain=s_data["source_domain"],
                        content_hash=s_data.get("content_hash"),
                        source_published_at=s_data.get("source_published_at"),
                        date_provenance=s_data.get("date_provenance", "seed_snapshot"),
                        last_fetched_at=fetched_at,
                        last_verified_at=verified_at,
                        verification_status=s_data.get("verification_status", "approved"),
                        is_demo_data=s_data.get("is_demo_data", False),
                        active_status=s_data.get("active_status", True)
                    )
                    db.add(scheme)
                    db.flush()

                chunks_exist = db.query(SchemeChunk).filter(
                    SchemeChunk.scheme_id == scheme.id
                ).first() is not None
                if not is_new_scheme and chunks_exist:
                    continue

                doc_items, _ = normalize_document_names(scheme.documents)
                doc_str = "\n".join(f"- {doc}" for doc in doc_items)

                chunks_def = [
                    ("Overview", f"Scheme Name: {scheme.name}\nDepartment: {scheme.department}\nCategory: {scheme.category}\nDescription: {scheme.description}\nTarget Beneficiaries: {scheme.target_beneficiaries}"),
                    ("Eligibility", f"Scheme Name: {scheme.name}\nEligibility Criteria: {scheme.eligibility}\nTarget Beneficiaries: {scheme.target_beneficiaries}"),
                    ("Benefits", f"Scheme Name: {scheme.name}\nBenefits & Financial Assistance: {scheme.benefits}"),
                    ("Documents", f"Scheme Name: {scheme.name}\nDocuments listed in scheme information:\n{doc_str}"),
                    ("Application Procedure", f"Scheme Name: {scheme.name}\nApplication Procedure & Steps:\n{scheme.application_steps}\nApplication Mode: {scheme.application_mode}\nPortal / Location: {scheme.application_location}")
                ]

                for section, text_content in chunks_def:
                    chunk = SchemeChunk(
                        scheme_id=scheme.id,
                        section=section,
                        content=text_content,
                        source_url=scheme.official_source_url,
                        verification_status=scheme.verification_status,
                        embedding=None
                    )
                    db.add(chunk)
            db.commit()

        print("[Seed] Successfully initialized schemes and synchronized civic service centers.")

    except Exception as e:
        db.rollback()
        print(f"[Seed] Database seeding failed ({type(e).__name__})")
    finally:
        db.close()

if __name__ == "__main__":
    seed_database()
