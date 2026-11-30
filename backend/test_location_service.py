import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock

from fastapi import HTTPException
from unittest.mock import patch

from routers.services import get_nearby_services
from pipeline.translator import TranslationOutcome, translator
from services.location_service import LocationService


def make_center(center_id, name, pincode, latitude=None, longitude=None):
    return SimpleNamespace(
        id=center_id,
        name=name,
        type="Service Centre",
        address="Test address",
        city="Test City",
        district="Test District",
        state="Karnataka",
        pincode=pincode,
        contact_phone=None,
        latitude=latitude,
        longitude=longitude,
    )


def make_db(centers):
    db = MagicMock()
    db.query.return_value.all.return_value = centers
    return db


class LocationServiceTests(unittest.TestCase):
    def setUp(self):
        self.location_service = LocationService()

    def test_six_digit_pin_matches_exactly_when_prefix_is_shared(self):
        db = make_db([
            make_center(1, "PIN one", "560001"),
            make_center(2, "PIN two", "560002"),
        ])

        result = self.location_service.find_centers(db, pincode="560001")

        self.assertEqual([center["name"] for center in result], ["PIN one"])

    def test_invalid_pin_is_rejected_by_service_and_api(self):
        db = make_db([make_center(1, "PIN one", "560001")])

        for pincode in ("56001", "5600012", "56A001", ""):
            with self.subTest(pincode=pincode):
                with self.assertRaises(ValueError):
                    self.location_service.find_centers(db, pincode=pincode)

        with self.assertRaises(HTTPException) as raised:
            get_nearby_services(
                lat=None,
                lng=None,
                pincode="56001",
                city=None,
                district=None,
                state=None,
                query=None,
                db=db,
            )
        self.assertEqual(raised.exception.status_code, 422)
        self.assertIn("exactly six digits", raised.exception.detail)

    def test_haversine_returns_straight_line_distance_in_kilometers(self):
        distance = self.location_service.haversine_distance(0, 0, 0, 1)

        self.assertEqual(distance, 111.19)

    def test_invalid_latitude_and_longitude_are_rejected(self):
        db = make_db([make_center(1, "PIN one", "560001", "0", "0")])

        for lat, lng in ((90.1, 0), (-90.1, 0), (0, 180.1), (0, -180.1), (float("nan"), 0)):
            with self.subTest(lat=lat, lng=lng):
                with self.assertRaises(ValueError):
                    self.location_service.find_centers(db, lat=lat, lng=lng)

        with self.assertRaises(HTTPException) as raised:
            get_nearby_services(
                lat=91,
                lng=0,
                pincode=None,
                city=None,
                district=None,
                state=None,
                query=None,
                db=db,
            )
        self.assertEqual(raised.exception.status_code, 422)
        self.assertIn("Latitude", raised.exception.detail)

    def test_latitude_and_longitude_must_be_provided_together(self):
        with self.assertRaises(ValueError):
            self.location_service.find_centers(make_db([]), lat=12.9)

    def test_empty_results_and_centers_without_coordinates_are_safe(self):
        self.assertEqual(
            self.location_service.find_centers(make_db([]), lat=12.9, lng=77.6),
            [],
        )

        result = self.location_service.find_centers(
            make_db([make_center(1, "No coordinates", "560001")]),
            lat=12.9,
            lng=77.6,
        )
        self.assertEqual(len(result), 1)
        self.assertIsNone(result[0]["distance_km"])

    def test_davangere_spelling_alias_matches_davanagere_record(self):
        center = make_center(1, "Davanagere Centre", "577001")
        center.city = "Davanagere"

        result = self.location_service.find_centers(
            make_db([center]),
            query="davangere",
        )

        self.assertEqual([item["name"] for item in result], ["Davanagere Centre"])

    def test_new_language_service_fields_translate_without_mutating_source_values(self):
        db = make_db([make_center(1, "Service Centre", "560001")])

        with patch.object(
            translator,
            "translate_from_english_with_status",
            return_value=TranslationOutcome("తెలుగు", True),
        ):
            response = get_nearby_services(
                lat=None,
                lng=None,
                pincode=None,
                city=None,
                district=None,
                state=None,
                query=None,
                language="te",
                db=db,
            )

        center = response["centers"][0]
        self.assertEqual(center["name"], "Service Centre")
        self.assertEqual(center["display_name"], "తెలుగు")
        self.assertEqual(center["display_state"], "తెలుగు")
        self.assertNotIn("translation_warnings", response)

    def test_api_response_shape_is_unchanged_for_empty_results(self):
        response = get_nearby_services(
            lat=None,
            lng=None,
            pincode=None,
            city=None,
            district=None,
            state=None,
            query=None,
            db=make_db([]),
        )

        self.assertEqual(response, {
            "count": 0,
            "user_lat": None,
            "user_lng": None,
            "centers": [],
        })


if __name__ == "__main__":
    unittest.main()
