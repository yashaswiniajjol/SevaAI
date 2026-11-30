import json
import unittest
from pathlib import Path

from pipeline.eligibility_engine import eligibility_engine


class TestEligibilityEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        schemes_path = Path(__file__).with_name("data") / "schemes.json"
        with schemes_path.open(encoding="utf-8") as schemes_file:
            schemes = json.load(schemes_file)
        cls.rules_by_id = {
            scheme["id"]: scheme["eligibility_rules"]
            for scheme in schemes
        }

    def evaluate(self, scheme_id, profile):
        return eligibility_engine.evaluate(profile, self.rules_by_id[scheme_id])

    def test_karnataka_specific_scheme_matches_karnataka_profile(self):
        profile = {
            "state": "Karnataka",
            "gender": "female",
            "is_taxpayer": False,
            "must_be_head_of_family": True,
            "age": 25,
        }
        self.assertEqual(self.evaluate(4, profile)["status"], "MATCHED")

    def test_karnataka_specific_scheme_rejects_another_state(self):
        profile = {
            "state": "Tamil Nadu",
            "gender": "female",
            "is_taxpayer": False,
            "must_be_head_of_family": True,
            "age": 25,
        }
        self.assertEqual(self.evaluate(4, profile)["status"], "NOT_MATCHED")

    def test_states_allowed_accepts_list_and_rejects_outside_state(self):
        rules = {"states_allowed": ["Karnataka", "Tamil Nadu"]}
        self.assertEqual(
            eligibility_engine.evaluate({"state": "Tamil Nadu"}, rules)["status"],
            "MATCHED",
        )
        self.assertEqual(
            eligibility_engine.evaluate({"state": "Delhi"}, rules)["status"],
            "NOT_MATCHED",
        )

    def test_all_india_is_unknown_for_state_specific_scheme(self):
        profile = {
            "state": "All India",
            "gender": "female",
            "is_taxpayer": False,
            "must_be_head_of_family": True,
            "age": 25,
        }
        self.assertEqual(self.evaluate(4, profile)["status"], "UNKNOWN")

    def test_zero_income_is_a_valid_income(self):
        self.assertEqual(self.evaluate(5, {"income": 0})["status"], "MATCHED")

    def test_missing_income_is_unknown(self):
        self.assertEqual(self.evaluate(5, {})["status"], "UNKNOWN")

    def test_no_land_ownership_does_not_match(self):
        profile = {
            "occupation": "farmer",
            "has_land": False,
            "is_taxpayer": False,
            "age": 35,
        }
        self.assertEqual(self.evaluate(1, profile)["status"], "NOT_MATCHED")

    def test_zero_land_area_does_not_imply_land_ownership(self):
        profile = {
            "occupation": "farmer",
            "has_land": None,
            "land_holding_hectares": 0,
            "is_taxpayer": False,
            "age": 35,
        }
        self.assertEqual(self.evaluate(1, profile)["status"], "UNKNOWN")

    def test_missing_land_information_is_unknown(self):
        profile = {
            "occupation": "farmer",
            "is_taxpayer": False,
            "age": 35,
        }
        self.assertEqual(self.evaluate(1, profile)["status"], "UNKNOWN")

    def test_missing_notified_crop_is_unknown(self):
        self.assertEqual(
            self.evaluate(2, {"occupation": "farmer"})["status"],
            "UNKNOWN",
        )

    def test_notified_crop_match_and_mismatch(self):
        matching = self.evaluate(
            2,
            {"occupation": "farmer", "has_notified_crop": True},
        )
        nonmatching = self.evaluate(
            2,
            {"occupation": "farmer", "has_notified_crop": False},
        )
        self.assertEqual(matching["status"], "MATCHED")
        self.assertEqual(nonmatching["status"], "NOT_MATCHED")

    def test_missing_education_status_is_unknown(self):
        profile = {"occupation": "student", "age": 20}
        self.assertEqual(self.evaluate(3, profile)["status"], "UNKNOWN")

    def test_education_status_match_and_mismatch(self):
        matching = self.evaluate(
            3,
            {
                "occupation": "student",
                "age": 20,
                "education_status": "higher_education",
            },
        )
        nonmatching = self.evaluate(
            3,
            {
                "occupation": "student",
                "age": 20,
                "education_status": "primary_school",
            },
        )
        self.assertEqual(matching["status"], "MATCHED")
        self.assertEqual(nonmatching["status"], "NOT_MATCHED")

    def test_missing_required_profile_information_never_matches(self):
        profile = {
            "state": "Karnataka",
            "gender": "female",
            "is_taxpayer": False,
            "age": 25,
        }
        result = self.evaluate(4, profile)
        self.assertEqual(result["status"], "UNKNOWN")
        self.assertTrue(result["missing_criteria"])


if __name__ == "__main__":
    unittest.main()
