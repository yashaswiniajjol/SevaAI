from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List
from sqlalchemy.orm import Session
from datetime import datetime, timezone
import hashlib
import ipaddress
from urllib.parse import urlparse

from database.database import get_db
from database.models import Scheme, SchemeChunk, SourceIngestion
from pipeline.source_extractor import source_extractor
from pipeline.rag import rag_pipeline
from services.admin_auth import (
    admin_signup_enabled,
    authenticate_admin,
    change_admin_password,
    clear_admin_session,
    create_admin_session,
    register_admin,
    require_admin,
)
from starlette.requests import Request

router = APIRouter(prefix="/api/admin", tags=["Admin Source Ingestion"])

class IngestURLRequest(BaseModel):
    url: str

class ApproveSchemeRequest(BaseModel):
    ingestion_id: int
    name: str
    department: str
    category: str
    description: str
    eligibility: str
    eligibility_rules: Optional[Dict[str, Any]] = None
    benefits: str
    documents: List[str]
    application_steps: str
    application_mode: Optional[str] = "Online & Offline"
    application_location: Optional[str] = ""

class ActionIngestionRequest(BaseModel):
    ingestion_id: int
    action: str # "approve", "reject", "refresh"
    rejection_reason: Optional[str] = None

class UpdateSchemeRequest(BaseModel):
    name: Optional[str] = None
    department: Optional[str] = None
    category: Optional[str] = None
    description: Optional[str] = None
    eligibility: Optional[str] = None
    benefits: Optional[str] = None
    documents: Optional[List[str]] = None
    application_steps: Optional[str] = None


class AdminLoginRequest(BaseModel):
    username: str
    password: str


class AdminPasswordChangeRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=12, max_length=256)


class AdminSignupRequest(BaseModel):
    username: str = Field(min_length=1, max_length=128)
    password: str = Field(min_length=12, max_length=256)
    confirm_password: str = Field(min_length=12, max_length=256)


def _scheme_chunk_definitions(scheme: Scheme):
    documents = [
        doc.strip()
        for doc in (scheme.documents or [])
        if isinstance(doc, str) and doc.strip()
    ] if isinstance(scheme.documents, list) else []
    return [
        ("Overview", f"Scheme Name: {scheme.name}\nDepartment: {scheme.department}\nCategory: {scheme.category}\nDescription: {scheme.description}"),
        ("Eligibility", f"Scheme Name: {scheme.name}\nEligibility Criteria: {scheme.eligibility}"),
        ("Benefits", f"Scheme Name: {scheme.name}\nBenefits & Financial Assistance: {scheme.benefits}"),
        ("Documents", f"Scheme Name: {scheme.name}\nDocuments listed in scheme information:\n" + "\n".join(f"- {doc}" for doc in documents)),
        ("Application Procedure", f"Scheme Name: {scheme.name}\nApplication Procedure & Steps:\n{scheme.application_steps}\nApplication Mode: {scheme.application_mode}")
    ]


def _rebuild_scheme_chunks(db: Session, scheme: Scheme) -> None:
    db.query(SchemeChunk).filter(
        SchemeChunk.scheme_id == scheme.id
    ).delete()

    for section, text_content in _scheme_chunk_definitions(scheme):

        chunk = SchemeChunk(
            scheme_id=scheme.id,
            section=section,
            content=text_content,
            source_url=scheme.official_source_url,
            verification_status=scheme.verification_status or "pending",

            # Save embeddings only when SentenceTransformer is enabled.
            # In fallback mode, retrieval calculates embeddings in memory.
            embedding=(
                rag_pipeline.compute_embedding(text_content)
                if rag_pipeline.model is not None
                else None
            )
        )

        db.add(chunk)


def _admin_scheme_payload(scheme: Scheme) -> Dict[str, Any]:
    return {
        "id": scheme.id,
        "name": scheme.name,
        "department": scheme.department,
        "category": scheme.category,
        "description": scheme.description,
        "eligibility": scheme.eligibility,
        "benefits": scheme.benefits,
        "documents": scheme.documents,
        "application_steps": scheme.application_steps,
        "verification_status": scheme.verification_status,
        "active_status": scheme.active_status,
    }


def _is_local_signup_request(request: Request) -> bool:
    client_host = request.client.host if request.client else ""
    try:
        if not ipaddress.ip_address(client_host).is_loopback:
            return False
    except ValueError:
        return False

    origin = request.headers.get("origin")
    if not origin:
        return False
    parsed_origin = urlparse(origin)
    return (
        parsed_origin.scheme in {"http", "https"}
        and parsed_origin.hostname in {"localhost", "127.0.0.1", "::1"}
    )


@router.post("/auth/login")
def login_admin(
    req: AdminLoginRequest,
    response: Response,
    db: Session = Depends(get_db),
):
    authenticate_admin(req.username, req.password, db)
    create_admin_session(response, req.username)
    return {"authenticated": True}


@router.post("/auth/change-password")
def update_admin_password(
    req: AdminPasswordChangeRequest,
    _: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    if req.current_password == req.new_password:
        raise HTTPException(status_code=422, detail="Choose a different password.")
    change_admin_password(req.current_password, req.new_password, db)
    return {"password_changed": True}


@router.get("/auth/setup")
def get_admin_setup(request: Request):
    return {"signup_enabled": admin_signup_enabled() and _is_local_signup_request(request)}


@router.post("/auth/signup")
def signup_admin(req: AdminSignupRequest, request: Request):
    if not _is_local_signup_request(request):
        raise HTTPException(status_code=403, detail="Admin sign-up is only available locally.")
    if req.password != req.confirm_password:
        raise HTTPException(status_code=422, detail="Passwords do not match.")
    username = req.username.strip()
    if not username:
        raise HTTPException(status_code=422, detail="Username cannot be empty.")

    register_admin(username, req.password)
    return {"registered": True}


@router.get("/auth/session")
def get_admin_session(_: str = Depends(require_admin)):
    return {"authenticated": True}


@router.post("/auth/logout")
def logout_admin(response: Response):
    clear_admin_session(response)
    return {"authenticated": False}


@router.get("/schemes")
def list_admin_schemes(
    db: Session = Depends(get_db),
    _: str = Depends(require_admin),
):
    schemes = db.query(Scheme).order_by(Scheme.id.asc()).all()
    return [_admin_scheme_payload(scheme) for scheme in schemes]


@router.put("/schemes/{scheme_id}")
def update_admin_scheme(
    scheme_id: int,
    req: UpdateSchemeRequest,
    db: Session = Depends(get_db),
    _: str = Depends(require_admin),
):
    scheme = db.query(Scheme).filter(Scheme.id == scheme_id).first()
    if not scheme:
        raise HTTPException(status_code=404, detail="Scheme not found.")

    updates = req.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(status_code=400, detail="No scheme fields were provided.")

    required_text_fields = {
        "name", "department", "category", "description",
        "eligibility", "benefits", "application_steps"
    }
    for field in required_text_fields.intersection(updates):
        value = updates[field]
        if not isinstance(value, str) or not value.strip():
            raise HTTPException(status_code=422, detail=f"{field} cannot be empty.")
        updates[field] = value.strip()
    if "documents" in updates:
        if updates["documents"] is None:
            raise HTTPException(status_code=422, detail="documents must be a list.")
        updates["documents"] = [
            document.strip()
            for document in updates["documents"]
            if isinstance(document, str) and document.strip()
        ]

    try:
        for field, value in updates.items():
            setattr(scheme, field, value)
        _rebuild_scheme_chunks(db, scheme)
        db.commit()
        db.refresh(scheme)
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail="Failed to update scheme.") from exc

    return {
        "message": f"Scheme '{scheme.name}' was updated.",
        "scheme": _admin_scheme_payload(scheme),
    }


@router.delete("/schemes/{scheme_id}")
def deactivate_admin_scheme(
    scheme_id: int,
    db: Session = Depends(get_db),
    _: str = Depends(require_admin),
):
    scheme = db.query(Scheme).filter(Scheme.id == scheme_id).first()
    if not scheme:
        raise HTTPException(status_code=404, detail="Scheme not found.")

    scheme.active_status = False
    try:
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail="Failed to deactivate scheme.") from exc

    return {
        "message": f"Scheme '{scheme.name}' was deactivated and is hidden from public listings.",
        "scheme_id": scheme.id,
        "active_status": scheme.active_status,
    }


@router.post("/schemes/{scheme_id}/restore")
def restore_admin_scheme(
    scheme_id: int,
    db: Session = Depends(get_db),
    _: str = Depends(require_admin),
):
    scheme = db.query(Scheme).filter(Scheme.id == scheme_id).first()
    if not scheme:
        raise HTTPException(status_code=404, detail="Scheme not found.")

    scheme.active_status = True
    try:
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail="Failed to restore scheme.") from exc

    return {
        "message": f"Scheme '{scheme.name}' was restored.",
        "scheme_id": scheme.id,
        "active_status": scheme.active_status,
    }


@router.post("/sources/ingest")
async def ingest_official_source(
    req: IngestURLRequest,
    db: Session = Depends(get_db),
    _: str = Depends(require_admin),
):
    if not req.url:
        raise HTTPException(status_code=400, detail="URL cannot be empty.")

    # Check if already ingested
    existing = db.query(SourceIngestion).filter(SourceIngestion.url == req.url).first()

    success, extracted_data, msg = await source_extractor.fetch_and_extract(req.url)

    if not success:
        if existing:
            existing.status = "failed"
            existing.rejection_reason = msg
            db.commit()
        raise HTTPException(status_code=400, detail=msg)

    if existing:
        existing.status = "extracted"
        existing.extracted_title = extracted_data["title"]
        existing.extracted_data = extracted_data
        existing.content_hash = extracted_data["content_hash"]
        existing.source_published_at = extracted_data.get("source_published_at")
        existing.last_fetched_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(existing)
        ingestion = existing
    else:
        ingestion = SourceIngestion(
            url=req.url,
            domain=extracted_data["domain"],
            status="extracted",
            extracted_title=extracted_data["title"],
            extracted_data=extracted_data,
            content_hash=extracted_data["content_hash"],
            source_published_at=extracted_data.get("source_published_at"),
            last_fetched_at=datetime.now(timezone.utc)
        )
        db.add(ingestion)
        db.commit()
        db.refresh(ingestion)

    return {
        "message": "Official government source page fetched and extracted successfully.",
        "ingestion_id": ingestion.id,
        "url": ingestion.url,
        "domain": ingestion.domain,
        "status": ingestion.status,
        "extracted_data": extracted_data
    }

@router.get("/sources")
def list_ingested_sources(
    db: Session = Depends(get_db),
    _: str = Depends(require_admin),
):
    sources = db.query(SourceIngestion).order_by(SourceIngestion.id.desc()).all()
    return sources

@router.post("/sources/approve")
def approve_and_publish_scheme(
    req: ApproveSchemeRequest,
    db: Session = Depends(get_db),
    _: str = Depends(require_admin),
):
    ingestion = db.query(SourceIngestion).filter(SourceIngestion.id == req.ingestion_id).first()
    if not ingestion:
        raise HTTPException(status_code=404, detail="Ingestion record not found.")

    # Create or update Scheme record
    existing_scheme = db.query(Scheme).filter(Scheme.official_source_url == ingestion.url).first()

    if existing_scheme:
        existing_scheme.name = req.name
        existing_scheme.department = req.department
        existing_scheme.category = req.category
        existing_scheme.description = req.description
        existing_scheme.eligibility = req.eligibility
        if req.eligibility_rules is not None:
            existing_scheme.eligibility_rules = req.eligibility_rules
        existing_scheme.benefits = req.benefits
        existing_scheme.documents = req.documents
        existing_scheme.application_steps = req.application_steps
        existing_scheme.application_mode = req.application_mode or "Online & Offline"
        existing_scheme.application_location = req.application_location
        existing_scheme.source_published_at = ingestion.source_published_at
        existing_scheme.date_provenance = "live_ingestion"
        existing_scheme.last_fetched_at = ingestion.last_fetched_at or datetime.now(timezone.utc)
        existing_scheme.last_verified_at = datetime.now(timezone.utc)
        existing_scheme.verification_status = "approved"
        existing_scheme.is_demo_data = False
        scheme = existing_scheme
    else:
        scheme = Scheme(
            name=req.name,
            department=req.department,
            category=req.category,
            description=req.description,
            eligibility=req.eligibility,
            eligibility_rules=(
                req.eligibility_rules
                if req.eligibility_rules is not None
                else {}
            ),
            benefits=req.benefits,
            documents=req.documents,
            application_steps=req.application_steps,
            application_mode=req.application_mode or "Online & Offline",
            application_location=req.application_location,
            official_source_url=ingestion.url,
            source_domain=ingestion.domain,
            content_hash=ingestion.content_hash,
            source_published_at=ingestion.source_published_at,
            date_provenance="live_ingestion",
            last_fetched_at=ingestion.last_fetched_at or datetime.now(timezone.utc),
            last_verified_at=datetime.now(timezone.utc),
            verification_status="approved",
            is_demo_data=False,
            active_status=True
        )
        db.add(scheme)
        db.commit()
        db.refresh(scheme)

    _rebuild_scheme_chunks(db, scheme)

    ingestion.status = "approved"
    ingestion.last_verified_at = datetime.now(timezone.utc)
    db.commit()

    return {
        "message": f"Scheme '{scheme.name}' has been approved and published to RAG vector index.",
        "scheme_id": scheme.id,
        "verification_status": "approved"
    }

@router.post("/sources/action")
async def action_source(
    req: ActionIngestionRequest,
    db: Session = Depends(get_db),
    _: str = Depends(require_admin),
):
    ingestion = db.query(SourceIngestion).filter(SourceIngestion.id == req.ingestion_id).first()
    if not ingestion:
        raise HTTPException(status_code=404, detail="Ingestion record not found.")

    if req.action == "reject":
        ingestion.status = "rejected"
        ingestion.rejection_reason = req.rejection_reason or "Rejected by Administrator"
        db.commit()
        return {"message": "Source rejected."}

    elif req.action == "refresh":
        success, extracted_data, msg = await source_extractor.fetch_and_extract(ingestion.url)
        if not success:
            return {"message": f"Refresh failed: {msg}"}

        old_hash = ingestion.content_hash
        new_hash = extracted_data["content_hash"]

        ingestion.last_fetched_at = datetime.now(timezone.utc)
        ingestion.source_published_at = extracted_data.get("source_published_at")
        ingestion.extracted_data = extracted_data

        if old_hash != new_hash:
            ingestion.status = "extracted" # Flag for re-verification if website content changed
            ingestion.content_hash = new_hash
            db.commit()
            return {"message": "Website content changed! Source marked for re-verification.", "changed": True}
        else:
            db.commit()
            return {"message": "Website content unchanged. Source is up to date.", "changed": False}

    raise HTTPException(status_code=400, detail="Invalid action.")
