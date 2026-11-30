import math
import re
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from database.models import CivicCenter

class LocationService:
    """
    Finds nearby civic service centers (CSC, Seva Sindhu, Banks, Tehsildar offices)
    by GPS latitude/longitude (using Haversine distance formula), pincode, city, or district.
    """
    SEARCH_ALIASES = {
        "davangere": "davanagere",
    }

    def haversine_distance(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """Calculates distance between two GPS coordinates in kilometers."""
        self._validate_coordinates(lat1, lon1)
        self._validate_coordinates(lat2, lon2)
        R = 6371.0 # Earth radius in km
        dlat = math.radians(lat2 - lat1)
        dlon = math.radians(lon2 - lon1)
        a = (math.sin(dlat / 2) ** 2 +
             math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2)
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
        return round(R * c, 2)

    @staticmethod
    def _validate_coordinates(lat: float, lng: float) -> None:
        if not math.isfinite(lat) or not -90 <= lat <= 90:
            raise ValueError("Latitude must be between -90 and 90 degrees.")
        if not math.isfinite(lng) or not -180 <= lng <= 180:
            raise ValueError("Longitude must be between -180 and 180 degrees.")

    def find_centers(
        self,
        db: Session,
        lat: Optional[float] = None,
        lng: Optional[float] = None,
        pincode: Optional[str] = None,
        city: Optional[str] = None,
        district: Optional[str] = None,
        state: Optional[str] = None,
        query: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        if (lat is None) != (lng is None):
            raise ValueError("Both latitude and longitude must be provided together.")
        if lat is not None and lng is not None:
            self._validate_coordinates(lat, lng)

        cleaned_pin = None
        if pincode is not None:
            cleaned_pin = pincode.strip()
            if not re.fullmatch(r"[0-9]{6}", cleaned_pin):
                raise ValueError("PIN code must contain exactly six digits.")

        all_centers = db.query(CivicCenter).all()
        formatted_list = []

        for c in all_centers:
            center_dict = self._format_center(c)

            # If user provided real GPS coordinates, calculate real distance
            if lat is not None and lng is not None and c.latitude and c.longitude:
                try:
                    c_lat = float(c.latitude)
                    c_lng = float(c.longitude)
                    dist_km = self.haversine_distance(lat, lng, c_lat, c_lng)
                    center_dict["distance_km"] = dist_km
                except (ValueError, TypeError):
                    center_dict["distance_km"] = None
            else:
                center_dict["distance_km"] = None

            formatted_list.append(center_dict)

        # If GPS coordinates provided, sort strictly by distance
        if lat is not None and lng is not None:
            formatted_list.sort(key=lambda x: (x["distance_km"] if x["distance_km"] is not None else 999999))
            return formatted_list

        # Search by general query or specific fields
        search_terms = []
        if query and query.strip():
            search_terms.append(self._normalize_search_term(query))
        if city and city.strip():
            search_terms.append(self._normalize_search_term(city))
        if district and district.strip():
            search_terms.append(self._normalize_search_term(district))
        if state and state.strip():
            search_terms.append(self._normalize_search_term(state))

        if cleaned_pin is not None:
            filtered = [c for c in formatted_list if c["pincode"] == cleaned_pin]
            return filtered

        if search_terms:
            matched = []
            for c in formatted_list:
                searchable = f"{c['name']} {c['city']} {c['district']} {c['state']} {c['address']} {c['type']} {c['pincode']}".lower()
                for term in search_terms:
                    # Clean out common generic words
                    clean_tokens = [t for t in term.replace("district", "").replace("city", "").replace("kendra", "").split() if len(t) > 2]
                    if not clean_tokens:
                        clean_tokens = [term]
                    if any(tok in searchable for tok in clean_tokens):
                        if c not in matched:
                            matched.append(c)
                        break
            return matched

        return formatted_list[:10]

    @classmethod
    def _normalize_search_term(cls, value: str) -> str:
        normalized = value.strip().casefold()
        return cls.SEARCH_ALIASES.get(normalized, normalized)

    def _format_center(self, center: CivicCenter) -> Dict[str, Any]:
        return {
            "id": center.id,
            "name": center.name,
            "type": center.type,
            "address": center.address,
            "city": center.city,
            "district": center.district,
            "state": center.state,
            "pincode": center.pincode,
            "contact_phone": center.contact_phone or "N/A",
            "latitude": center.latitude,
            "longitude": center.longitude
        }

location_service = LocationService()
