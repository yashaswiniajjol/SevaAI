import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from database.database import Base
from database.models import Scheme, SchemeChunk
from pipeline.rag import RAGPipeline


class FallbackRAGTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=self.engine)
        self.session_factory = sessionmaker(bind=self.engine)
        self.db = self.session_factory()
        with patch.dict(os.environ, {"RAG_USE_SENTENCE_TRANSFORMER": "false"}):
            self.rag = RAGPipeline()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_fallback_token_normalization_is_exact_and_shared(self):
        source_text = "Farmers, students, schemes, documents."
        normalized_tokens = self.rag._fallback_tokens(source_text)

        self.assertEqual(
            normalized_tokens,
            ["farmer", "student", "scheme", "document"],
        )
        self.assertEqual(
            self.rag.compute_embedding(source_text),
            self.rag.compute_embedding("farmer student scheme document"),
        )

    def test_fallback_embedding_is_stable_across_python_hash_seeds(self):
        code = (
            "import json; "
            "from pipeline.rag import RAGPipeline; "
            "print(json.dumps(RAGPipeline().compute_embedding("
            "'Find schemes for farmers')))"
        )
        vectors = []

        for hash_seed in ("1", "2"):
            env = os.environ.copy()
            env["RAG_USE_SENTENCE_TRANSFORMER"] = "false"
            env["PYTHONHASHSEED"] = hash_seed
            output = subprocess.check_output(
                [sys.executable, "-c", code],
                cwd=str(Path(__file__).resolve().parent),
                env=env,
                text=True,
            )
            vectors.append(json.loads(output.strip().splitlines()[-1]))

        self.assertEqual(vectors[0], vectors[1])

    def _add_scheme(
        self,
        name,
        category,
        content,
        verification_status="approved",
        active_status=True,
        chunk_status="approved",
    ):
        scheme = Scheme(
            name=name,
            description=f"Verified information about {name}.",
            department="Government Department",
            category=category,
            target_beneficiaries="Eligible citizens",
            eligibility="Scheme eligibility conditions apply.",
            eligibility_rules={},
            benefits="Verified assistance information.",
            documents=[],
            application_steps="Use the official application process.",
            official_source_url="https://example.gov.in/",
            source_domain="example.gov.in",
            verification_status=verification_status,
            active_status=active_status,
        )
        self.db.add(scheme)
        self.db.flush()
        self.db.add(
            SchemeChunk(
                scheme_id=scheme.id,
                section="Overview",
                content=content,
                source_url=scheme.official_source_url,
                verification_status=chunk_status,
                embedding=[1.0, 0.0],
            )
        )
        self.db.commit()
        return scheme

    def test_farmer_query_retrieves_verified_pm_kisan_and_pmfby_evidence(self):
        pm_kisan = self._add_scheme(
            "PM-KISAN",
            "Agriculture",
            "Verified agriculture scheme for farmer support.",
        )
        pmfby = self._add_scheme(
            "Pradhan Mantri Fasal Bima Yojana (PMFBY)",
            "Agriculture",
            "Verified crop insurance scheme for farmer support.",
        )

        result = self.rag.retrieve(
            "Find schemes for farmers",
            self.db,
            category="Agriculture",
            threshold=0.60,
        )

        self.assertTrue(result["is_sufficient"])
        self.assertGreaterEqual(result["top_similarity"], 0.60)
        self.assertEqual(
            {chunk["scheme_id"] for chunk in result["chunks"]},
            {pm_kisan.id, pmfby.id},
        )

    def test_student_query_retrieves_verified_education_evidence(self):
        scholarship = self._add_scheme(
            "National Student Scholarship Scheme",
            "Education",
            "Verified education scheme for student support.",
        )

        result = self.rag.retrieve(
            "Find schemes for students",
            self.db,
            category="Education",
            threshold=0.60,
        )

        self.assertTrue(result["is_sufficient"])
        self.assertGreaterEqual(result["top_similarity"], 0.60)
        self.assertEqual(
            {chunk["scheme_id"] for chunk in result["chunks"]},
            {scholarship.id},
        )

    def test_unrelated_weather_query_abstains(self):
        self._add_scheme(
            "PM-KISAN",
            "Agriculture",
            "Verified agriculture scheme for farmer support.",
        )
        self._add_scheme(
            "National Student Scholarship Scheme",
            "Education",
            "Verified education scheme for student support.",
        )

        result = self.rag.retrieve(
            "What will the weather forecast be this weekend?",
            self.db,
            threshold=0.60,
        )

        self.assertFalse(result["is_sufficient"])
        self.assertEqual(result["chunks"], [])

    def test_unapproved_or_inactive_evidence_is_never_returned(self):
        self._add_scheme(
            "Pending Farmer Scheme",
            "Agriculture",
            "Verified agriculture scheme for farmer support.",
            verification_status="pending",
        )
        self._add_scheme(
            "Inactive Farmer Scheme",
            "Agriculture",
            "Verified agriculture scheme for farmer support.",
            active_status=False,
        )
        self._add_scheme(
            "Pending Chunk Farmer Scheme",
            "Agriculture",
            "Verified agriculture scheme for farmer support.",
            chunk_status="pending",
        )

        result = self.rag.retrieve(
            "Find schemes for farmers",
            self.db,
            category="Agriculture",
            threshold=0.60,
        )

        self.assertFalse(result["is_sufficient"])
        self.assertEqual(result["chunks"], [])

    def test_farmer_query_returns_only_approved_active_scheme_evidence(self):
        approved = self._add_scheme(
            "Approved Farmer Scheme",
            "Agriculture",
            "Verified agriculture scheme for farmer support.",
        )
        pending = self._add_scheme(
            "Pending Farmer Scheme",
            "Agriculture",
            "Verified agriculture scheme for farmer support.",
            verification_status="pending",
        )
        inactive = self._add_scheme(
            "Inactive Farmer Scheme",
            "Agriculture",
            "Verified agriculture scheme for farmer support.",
            active_status=False,
        )
        pending_chunk = self._add_scheme(
            "Approved Parent With Pending Chunk",
            "Agriculture",
            "Verified agriculture scheme for farmer support.",
            chunk_status="pending",
        )

        result = self.rag.retrieve(
            "Find schemes for farmers",
            self.db,
            category="Agriculture",
            threshold=0.60,
        )

        returned_scheme_ids = {
            chunk["scheme_id"]
            for chunk in result["chunks"]
        }
        self.assertTrue(result["is_sufficient"])
        self.assertGreaterEqual(result["top_similarity"], 0.60)
        self.assertIn(approved.id, returned_scheme_ids)
        self.assertTrue(
            {pending.id, inactive.id, pending_chunk.id}.isdisjoint(
                returned_scheme_ids
            )
        )

    def test_missing_evidence_abstains(self):
        result = self.rag.retrieve(
            "Find schemes for farmers",
            self.db,
            category="Agriculture",
            threshold=0.60,
        )

        self.assertFalse(result["is_sufficient"])
        self.assertEqual(result["chunks"], [])
        self.assertEqual(result["top_similarity"], 0.0)


if __name__ == "__main__":
    unittest.main()
