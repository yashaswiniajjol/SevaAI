import os
from dotenv import load_dotenv

load_dotenv()

try:
    from pydantic_settings import BaseSettings
    class Settings(BaseSettings):
        LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "gemini")
        LLM_API_KEY: str = os.getenv("LLM_API_KEY", "")
        LLM_MODEL: str = os.getenv("LLM_MODEL", "gemini-1.5-flash")
        EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
        SIMILARITY_THRESHOLD: float = float(os.getenv("SIMILARITY_THRESHOLD", "0.48"))
        TOP_K: int = int(os.getenv("TOP_K", "4"))
        DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./sevaai.db")
        ADMIN_USERNAME: str = os.getenv("ADMIN_USERNAME", "")
        ADMIN_PASSWORD: str = os.getenv("ADMIN_PASSWORD", "")
        ADMIN_SESSION_SECRET: str = os.getenv("ADMIN_SESSION_SECRET", "")
        ADMIN_SIGNUP_ENABLED: bool = os.getenv("ADMIN_SIGNUP_ENABLED", "false").lower() == "true"
        ADMIN_SESSION_TTL_SECONDS: int = int(os.getenv("ADMIN_SESSION_TTL_SECONDS", "28800"))
        ADMIN_COOKIE_SECURE: bool = os.getenv("ADMIN_COOKIE_SECURE", "true").lower() == "true"
        SESSION_OWNER_COOKIE_SECURE: bool = os.getenv("SESSION_OWNER_COOKIE_SECURE", "false").lower() == "true"
        FRONTEND_ORIGINS: list = os.getenv(
            "FRONTEND_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173"
        ).split(",")
        ALLOWED_DOMAINS: list = os.getenv(
            "ALLOWED_DOMAINS",
            "gov.in,nic.in,gov,myscheme.gov.in,pmkisan.gov.in,pmfby.gov.in,karnataka.gov.in,tn.gov.in,scholarships.gov.in,pmjay.gov.in,vidyalakshmi.co.in"
        ).split(",")
except ImportError:
    class Settings:
        LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "gemini")
        LLM_API_KEY: str = os.getenv("LLM_API_KEY", "")
        LLM_MODEL: str = os.getenv("LLM_MODEL", "gemini-1.5-flash")
        EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
        SIMILARITY_THRESHOLD: float = float(os.getenv("SIMILARITY_THRESHOLD", "0.48"))
        TOP_K: int = int(os.getenv("TOP_K", "4"))
        DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./sevaai.db")
        ADMIN_USERNAME: str = os.getenv("ADMIN_USERNAME", "")
        ADMIN_PASSWORD: str = os.getenv("ADMIN_PASSWORD", "")
        ADMIN_SESSION_SECRET: str = os.getenv("ADMIN_SESSION_SECRET", "")
        ADMIN_SIGNUP_ENABLED: bool = os.getenv("ADMIN_SIGNUP_ENABLED", "false").lower() == "true"
        ADMIN_SESSION_TTL_SECONDS: int = int(os.getenv("ADMIN_SESSION_TTL_SECONDS", "28800"))
        ADMIN_COOKIE_SECURE: bool = os.getenv("ADMIN_COOKIE_SECURE", "true").lower() == "true"
        SESSION_OWNER_COOKIE_SECURE: bool = os.getenv("SESSION_OWNER_COOKIE_SECURE", "false").lower() == "true"
        FRONTEND_ORIGINS: list = os.getenv(
            "FRONTEND_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173"
        ).split(",")
        ALLOWED_DOMAINS: list = os.getenv(
            "ALLOWED_DOMAINS",
            "gov.in,nic.in,gov,myscheme.gov.in,pmkisan.gov.in,pmfby.gov.in,karnataka.gov.in,tn.gov.in,scholarships.gov.in,pmjay.gov.in,vidyalakshmi.co.in"
        ).split(",")

settings = Settings()
