from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from database.database import Base

class Scheme(Base):
    __tablename__ = "schemes"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)

    name = Column(String(255), nullable=False, index=True)
    description = Column(Text, nullable=False)
    department = Column(String(255), nullable=False)
    category = Column(String(100), nullable=False, index=True) # Agriculture, Education, Women, Health, Housing, Social Safety
    target_beneficiaries = Column(Text, nullable=True)
    eligibility = Column(Text, nullable=False) # Human readable narrative
    eligibility_rules = Column(JSON, nullable=True) # Structured JSON for Rule Engine
    benefits = Column(Text, nullable=False)
    documents = Column(JSON, nullable=False) # List of string doc names
    application_steps = Column(Text, nullable=False)
    application_mode = Column(String(50), default="Online & Offline")
    application_location = Column(Text, nullable=True)
    official_source_url = Column(String(500), nullable=False)
    source_domain = Column(String(150), nullable=False)
    source_content = Column(Text, nullable=True)
    source_published_at = Column(String(100), nullable=True) # Real publication/modified date from official source if available
    date_provenance = Column(String(100), default="seed_snapshot") # seed_snapshot, live_ingestion
    last_fetched_at = Column(DateTime, nullable=True)
    last_verified_at = Column(DateTime, nullable=True)
    content_hash = Column(String(64), nullable=True)
    verification_status = Column(String(50), default="pending", index=True) # approved, pending, rejected
    is_demo_data = Column(Boolean, default=False)
    active_status = Column(Boolean, default=True)

    chunks = relationship("SchemeChunk", back_populates="scheme", cascade="all, delete-orphan")

class SchemeChunk(Base):
    __tablename__ = "scheme_chunks"

    id = Column(Integer, primary_key=True, index=True)
    scheme_id = Column(Integer, ForeignKey("schemes.id"), nullable=False)
    section = Column(String(100), nullable=False) # Overview, Eligibility, Benefits, Documents, Application Steps
    content = Column(Text, nullable=False)
    source_url = Column(String(500), nullable=False)
    verification_status = Column(String(50), default="pending")
    embedding = Column(JSON, nullable=True) # Vector float list

    scheme = relationship("Scheme", back_populates="chunks")

class SourceIngestion(Base):
    __tablename__ = "source_ingestions"

    id = Column(Integer, primary_key=True, index=True)
    url = Column(String(500), nullable=False, unique=True)
    domain = Column(String(150), nullable=False)
    status = Column(String(50), default="pending") # pending, extracted, approved, rejected, failed
    extracted_title = Column(String(255), nullable=True)
    extracted_data = Column(JSON, nullable=True)
    content_hash = Column(String(64), nullable=True)
    source_published_at = Column(String(100), nullable=True)
    last_fetched_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    last_verified_at = Column(DateTime, nullable=True)
    rejection_reason = Column(Text, nullable=True)

class AdminCredential(Base):
    __tablename__ = "admin_credentials"

    id = Column(Integer, primary_key=True, default=1)
    password_hash = Column(String(256), nullable=False)
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id = Column(String(100), primary_key=True, index=True)
    client_id = Column(String(120), nullable=False, index=True, default="default")
    title = Column(String(255), nullable=False, default="New Conversation")
    language = Column(String(10), nullable=False, default="en")
    category = Column(String(100), nullable=False, default="all")
    context_json = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    messages = relationship("ChatMessage", back_populates="session", cascade="all, delete-orphan", order_by="ChatMessage.id")

class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    session_id = Column(String(100), ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    client_message_id = Column(String(100), nullable=True, index=True)
    sender = Column(String(20), nullable=False) # user | bot
    text = Column(Text, nullable=False) # Always PII-scrubbed
    language = Column(String(10), nullable=False, default="en")
    intent = Column(String(100), nullable=True)
    sources_json = Column(JSON, nullable=True)
    eligibility_json = Column(JSON, nullable=True)
    followup_suggestions_json = Column(JSON, nullable=True)
    retrieval_sufficient = Column(Boolean, default=True)
    top_similarity = Column(String(20), nullable=True)
    generation_mode = Column(String(50), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    session = relationship("ChatSession", back_populates="messages")

class CivicCenter(Base):
    __tablename__ = "civic_centers"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    type = Column(String(100), nullable=False) # Common Service Center (CSC), Seva Sindhu, Bank, Tehsildar Office
    address = Column(Text, nullable=False)
    city = Column(String(100), nullable=False, index=True)
    district = Column(String(100), nullable=False, index=True)
    state = Column(String(100), nullable=False, index=True)
    pincode = Column(String(10), nullable=False, index=True)
    contact_phone = Column(String(50), nullable=True)
    latitude = Column(String(50), nullable=True)
    longitude = Column(String(50), nullable=True)
