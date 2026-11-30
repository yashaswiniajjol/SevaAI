import unittest
from unittest.mock import patch

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from database.database import Base
from database.models import Scheme, SchemeChunk, SourceIngestion
from routers.admin import (
    ApproveSchemeRequest,
    UpdateSchemeRequest,
    approve_and_publish_scheme,
    deactivate_admin_scheme,
    list_admin_schemes,
    restore_admin_scheme,
    update_admin_scheme,
)
from routers.schemes import get_scheme_detail, list_schemes
from pipeline.eligibility_engine import eligibility_engine


class AdminSchemeManagementTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.session_factory = sessionmaker(bind=self.engine)
        self.db = self.session_factory()
        self.scheme = Scheme(
            name="Original scheme",
            description="Original description",
            department="Original department",
            category="Agriculture",
            eligibility="Original eligibility",
            eligibility_rules={"states_allowed": ["Karnataka"]},
            benefits="Original benefit",
            documents=["Original document"],
            application_steps="Original steps",
            application_mode="Online",
            application_location="Original location",
            official_source_url="https://example.gov.in/scheme",
            source_domain="example.gov.in",
            source_published_at="2025-01-01",
            date_provenance="live_ingestion",
            verification_status="approved",
            last_verified_at=None,
            active_status=True,
        )
        self.db.add(self.scheme)
        self.db.flush()
        self.db.add(
            SchemeChunk(
                scheme_id=self.scheme.id,
                section="Overview",
                content="Original chunk",
                source_url=self.scheme.official_source_url,
                verification_status=self.scheme.verification_status,
                embedding=[],
            )
        )
        self.db.commit()
        self.scheme_id = self.scheme.id

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def approve_new_scheme(self, eligibility_rules=None):
        source_url = "https://example.gov.in/new-scheme"
        ingestion = SourceIngestion(
            url=source_url,
            domain="example.gov.in",
            status="extracted",
            extracted_title="New scheme",
            extracted_data={},
            content_hash="new-content-hash",
        )
        self.db.add(ingestion)
        self.db.commit()
        self.db.refresh(ingestion)

        request = ApproveSchemeRequest(
            ingestion_id=ingestion.id,
            name="New scheme",
            department="Example Department",
            category="Education",
            description="Scheme description",
            eligibility="Eligibility from the official source",
            eligibility_rules=eligibility_rules,
            benefits="Benefits from the official source",
            documents=[],
            application_steps="Application steps from the official source",
        )
        with patch("routers.admin._rebuild_scheme_chunks"):
            approve_and_publish_scheme(request, self.db, "owner")
        return self.db.query(Scheme).filter(Scheme.official_source_url == source_url).one()

    def test_new_scheme_without_structured_rules_stays_unknown(self):
        scheme = self.approve_new_scheme()

        self.assertEqual(scheme.eligibility_rules, {})
        self.assertEqual(
            eligibility_engine.evaluate({"state": "Karnataka"}, scheme.eligibility_rules)["status"],
            "UNKNOWN",
        )

    def test_new_scheme_uses_only_admin_supplied_structured_rules(self):
        rules = {"occupation": ["student"], "max_income": 50000}
        scheme = self.approve_new_scheme(rules)

        self.assertEqual(scheme.eligibility_rules, rules)
        self.assertEqual(
            eligibility_engine.evaluate(
                {"occupation": "student", "income": 0},
                scheme.eligibility_rules,
            )["status"],
            "MATCHED",
        )

    def test_edit_updates_content_and_rebuilds_chunks_without_changing_protected_fields(self):
        with patch("routers.admin.rag_pipeline.compute_embedding", return_value=[0.1]):
            response = update_admin_scheme(
                self.scheme_id,
                UpdateSchemeRequest(benefits="Updated benefit"),
                self.db,
            )

        updated = self.db.query(Scheme).filter(Scheme.id == self.scheme_id).one()
        chunks = self.db.query(SchemeChunk).filter(SchemeChunk.scheme_id == self.scheme_id).all()

        self.assertEqual(response["scheme"]["benefits"], "Updated benefit")
        self.assertEqual(len(chunks), 5)
        self.assertTrue(all(chunk.embedding == [0.1] for chunk in chunks))
        self.assertEqual(updated.eligibility_rules, {"states_allowed": ["Karnataka"]})
        self.assertEqual(updated.verification_status, "approved")
        self.assertTrue(updated.active_status)
        self.assertEqual(updated.official_source_url, "https://example.gov.in/scheme")
        self.assertEqual(updated.source_published_at, "2025-01-01")
        self.assertEqual(updated.date_provenance, "live_ingestion")
        self.assertEqual(updated.application_mode, "Online")
        self.assertEqual(updated.application_location, "Original location")

    def test_documents_null_is_rejected_without_changing_scheme(self):
        with self.assertRaises(HTTPException) as raised:
            update_admin_scheme(
                self.scheme_id,
                UpdateSchemeRequest(documents=None),
                self.db,
            )

        self.assertEqual(raised.exception.status_code, 422)
        self.db.refresh(self.scheme)
        self.assertEqual(self.scheme.documents, ["Original document"])

    def test_chunk_rebuild_failure_rolls_back_scheme_edit(self):
        with patch("routers.admin.rag_pipeline.compute_embedding", side_effect=RuntimeError("test failure")):
            with self.assertRaises(HTTPException) as raised:
                update_admin_scheme(
                    self.scheme_id,
                    UpdateSchemeRequest(benefits="Uncommitted benefit"),
                    self.db,
                )

        self.assertEqual(raised.exception.status_code, 500)
        self.db.expire_all()
        scheme = self.db.query(Scheme).filter(Scheme.id == self.scheme_id).one()
        chunks = self.db.query(SchemeChunk).filter(SchemeChunk.scheme_id == self.scheme_id).all()
        self.assertEqual(scheme.benefits, "Original benefit")
        self.assertEqual([chunk.content for chunk in chunks], ["Original chunk"])

    def test_soft_delete_retains_scheme_and_chunks_and_restore_reactivates(self):
        deactivate_admin_scheme(self.scheme_id, self.db)

        inactive_scheme = self.db.query(Scheme).filter(Scheme.id == self.scheme_id).one()
        chunks = self.db.query(SchemeChunk).filter(SchemeChunk.scheme_id == self.scheme_id).all()
        self.assertFalse(inactive_scheme.active_status)
        self.assertEqual(len(chunks), 1)
        self.assertEqual(len(list_admin_schemes(self.db)), 1)
        self.assertEqual(list_schemes(db=self.db), [])
        with self.assertRaises(HTTPException) as raised:
            get_scheme_detail(self.scheme_id, db=self.db)
        self.assertEqual(raised.exception.status_code, 404)

        restore_admin_scheme(self.scheme_id, self.db)

        restored_scheme = self.db.query(Scheme).filter(Scheme.id == self.scheme_id).one()
        self.assertTrue(restored_scheme.active_status)
        self.assertEqual(
            len(self.db.query(SchemeChunk).filter(SchemeChunk.scheme_id == self.scheme_id).all()),
            1,
        )
        self.assertEqual(len(list_schemes(db=self.db)), 1)


if __name__ == "__main__":
    unittest.main()
