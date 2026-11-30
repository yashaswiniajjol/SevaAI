from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional, List
from database.database import get_db
from services.location_service import location_service
from pipeline.translator import translator

router = APIRouter(prefix="/api/services", tags=["Civic Services"])

@router.get("/nearby")
def get_nearby_services(
    lat: Optional[float] = Query(None),
    lng: Optional[float] = Query(None),
    pincode: Optional[str] = Query(None),
    city: Optional[str] = Query(None),
    district: Optional[str] = Query(None),
    state: Optional[str] = Query(None),
    query: Optional[str] = Query(None),
    language: Optional[str] = Query("en"),
    db: Session = Depends(get_db)
):
    try:
        centers = location_service.find_centers(
            db=db,
            lat=lat,
            lng=lng,
            pincode=pincode,
            city=city,
            district=district,
            state=state,
            query=query
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    translation_warnings: List[str] = []
    if language in translator.SUPPORTED_LANGUAGES and language != "en":
        for center in centers:
            for source_field, display_field in (
                ("name", "display_name"),
                ("type", "display_type"),
                ("address", "display_address"),
                ("city", "display_city"),
                ("district", "display_district"),
                ("state", "display_state"),
            ):
                value = center.get(source_field)
                if not isinstance(value, str) or not value.strip():
                    center[display_field] = value
                    continue
                outcome = translator.translate_from_english_with_status(value, language)
                center[display_field] = outcome.text
                if not outcome.complete:
                    translator.add_translation_warning(translation_warnings, language)

    response = {
        "count": len(centers),
        "user_lat": lat,
        "user_lng": lng,
        "centers": centers
    }
    if translation_warnings:
        response["translation_warnings"] = translation_warnings
    return response
