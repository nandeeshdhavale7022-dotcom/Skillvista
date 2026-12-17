import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

job_dataset_path = Path(
    os.environ.get(
        "JOB_QUALIFICATIONS_CSV",
        str(BASE_DIR / "dataset" / "engineering_fresher_job_qualifications.csv"),
    )
).expanduser()
if not job_dataset_path.is_absolute():
    job_dataset_path = BASE_DIR / job_dataset_path


def _database_uri_from_env() -> str:
    """Use a managed PostgreSQL URL in deployments and SQLite for local development."""
    database_url = os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL")
    if database_url:
        if database_url.startswith("postgres://"):
            return "postgresql+psycopg://" + database_url[len("postgres://") :]
        if database_url.startswith("postgresql://"):
            return "postgresql+psycopg://" + database_url[len("postgresql://") :]
        return database_url

    if os.environ.get("VERCEL") == "1":
        raise RuntimeError(
            "Set DATABASE_URL or POSTGRES_URL to a managed PostgreSQL database on Vercel."
        )

    return f"sqlite:///{(BASE_DIR / 'placement_analyzer.db').as_posix()}"


class Config:
    """Base application configuration."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-change-this-secret-key-in-production")

    # Database configuration (SQLite initially)
    SQLALCHEMY_DATABASE_URI = _database_uri_from_env()
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Upload configuration
    UPLOAD_FOLDER = str(BASE_DIR / "uploads")
    DATASET_FOLDER = str(BASE_DIR / "dataset")
    ESSENTIAL_SKILLS_CSV = str(
        BASE_DIR / "dataset" / "essential_skills_standardized.csv"
    )
    JOB_QUALIFICATIONS_CSV = str(job_dataset_path.resolve())
    IMPORT_JOB_QUALIFICATIONS = (
        os.environ.get("IMPORT_JOB_QUALIFICATIONS", "true").strip().lower()
        in {"1", "true", "yes", "on"}
    )
    LOAD_BUNDLED_ANALYTICS_DATASET = (
        os.environ.get("LOAD_BUNDLED_ANALYTICS_DATASET", "true").strip().lower()
        in {"1", "true", "yes", "on"}
    )
    VITE_DEV_SERVER = os.environ.get("VITE_DEV_SERVER", "").strip().rstrip("/")
    MAX_CONTENT_LENGTH = 15 * 1024 * 1024  # 15 MB global request cap
    MAX_RESUME_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB limit for resume uploads
    MAX_DATASET_SIZE_BYTES = 15 * 1024 * 1024  # 15 MB limit for CSV datasets
    ALLOWED_RESUME_EXTENSIONS = {"pdf", "docx"}
    ALLOWED_DATASET_EXTENSIONS = {"csv"}

    # Comma-separated administrator emails (can also be granted via `flask make-admin <email>`)
    ADMIN_EMAILS = {
        email.strip().lower()
        for email in os.environ.get("ADMIN_EMAILS", "").split(",")
        if email.strip()
    }

    # Session security & CSRF configuration
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("FLASK_ENV") == "production"
    PERMANENT_SESSION_LIFETIME = timedelta(days=7)
    WTF_CSRF_ENABLED = True

    # Optional outbound email settings (for password recovery)
    MAIL_SERVER = os.environ.get("MAIL_SERVER", "")
    MAIL_PORT = int(os.environ.get("MAIL_PORT", 587))
    MAIL_USE_TLS = os.environ.get("MAIL_USE_TLS", "true").lower() == "true"
    MAIL_USERNAME = os.environ.get("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD", "")
    MAIL_DEFAULT_SENDER = os.environ.get("MAIL_DEFAULT_SENDER", "")

    # Optional LLM provider keys for enhanced chat responses
    GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip()
    OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "").strip()
    OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini").strip()

    # Application metadata
    APP_NAME = "AI-Powered Placement Skill Gap Analyzer & Career Readiness Recommendation System"
    APP_SHORT_NAME = "SkillVista"


class DevelopmentConfig(Config):
    """Development environment configuration."""

    DEBUG = True


class TestingConfig(Config):
    """Testing environment configuration."""

    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = False
    IMPORT_JOB_QUALIFICATIONS = False
    LOAD_BUNDLED_ANALYTICS_DATASET = False


class ProductionConfig(Config):
    """Production environment configuration."""

    DEBUG = False
    SESSION_COOKIE_SECURE = True


config_by_name = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
    "default": DevelopmentConfig,
}
