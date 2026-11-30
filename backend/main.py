import os
import sys
import logging
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
from sqlalchemy.exc import SQLAlchemyError

from database.database import engine, Base
from database.seed import seed_database
from config import settings
from routers import chat, schemes, eligibility, admin, speech, services, translations

logger = logging.getLogger("SevaAI.Database")

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize DB & Seed Data
    print("[Startup] Initializing database tables and seed records...")
    Base.metadata.create_all(bind=engine)
    seed_database()
    print("[Startup] SevaAI Backend Engine is ready.")
    yield
    print("[Shutdown] Shutting down SevaAI Backend.")

app = FastAPI(
    title="SevaAI API - Multilingual Civic Services Copilot",
    description="Backend AI API powering SevaAI / NagrikAI civic copilot using RAG, LLM grounding, multilingual translation, speech, and official government ingestion.",
    version="1.0.0",
    lifespan=lifespan
)

@app.exception_handler(SQLAlchemyError)
async def handle_database_error(_request: Request, exc: SQLAlchemyError):
    logger.error("Database operation failed (%s)", type(exc).__name__)
    return JSONResponse(
        status_code=503,
        content={"detail": "Database temporarily unavailable."},
    )

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.FRONTEND_ORIGINS if origin.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include Routers
app.include_router(chat.router)
app.include_router(schemes.router)
app.include_router(eligibility.router)
app.include_router(admin.router)
app.include_router(speech.router)
app.include_router(services.router)
app.include_router(translations.router)

@app.get("/")
def read_root():
    return {
        "status": "online",
        "app": "SevaAI - Multilingual Civic Services Copilot",
        "version": "1.0.0",
        "docs_url": "/docs"
    }

if __name__ == "__main__":
    import uvicorn
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8001"))
    uvicorn.run("main:app", host=host, port=port, reload=True)
