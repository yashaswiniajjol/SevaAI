import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, declarative_base
from config import settings


engine = create_engine(
    settings.DATABASE_URL,
    connect_args={"check_same_thread": False} if settings.DATABASE_URL.startswith("sqlite") else {}
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def ensure_schema_migrations():
    """Safely adds new columns to existing SQLite tables without losing data."""
    if not settings.DATABASE_URL.startswith("sqlite"):
        return
    with engine.begin() as conn:
        scheme_cols = {row[1] for row in conn.execute(text("PRAGMA table_info(schemes)")).fetchall()}
        if scheme_cols:
            if "source_published_at" not in scheme_cols:
                conn.execute(text("ALTER TABLE schemes ADD COLUMN source_published_at VARCHAR(100)"))
            if "date_provenance" not in scheme_cols:
                conn.execute(text("ALTER TABLE schemes ADD COLUMN date_provenance VARCHAR(100) DEFAULT 'seed_snapshot'"))

        ing_cols = {row[1] for row in conn.execute(text("PRAGMA table_info(source_ingestions)")).fetchall()}
        if ing_cols and "source_published_at" not in ing_cols:
            conn.execute(text("ALTER TABLE source_ingestions ADD COLUMN source_published_at VARCHAR(100)"))

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
