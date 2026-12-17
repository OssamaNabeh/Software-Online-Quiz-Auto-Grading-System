"""Application configuration (no business logic)."""
import os
from datetime import timedelta

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

# Optional .env file in the project root (real environment variables win over the file)
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(BASE_DIR, ".env"))
except ImportError:  # python-dotenv is optional
    pass


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", "sqlite:///" + os.path.join(BASE_DIR, "quiz.db")
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Server-side sessions (NFR-02: 30 minutes idle timeout)
    SESSION_TYPE = "filesystem"
    SESSION_FILE_DIR = os.path.join(BASE_DIR, ".flask_session")
    SESSION_PERMANENT = True
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=30)
    IDLE_TIMEOUT_MINUTES = 30
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    # Secure flag must be on behind HTTPS in deployment (set SESSION_COOKIE_SECURE=1)
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "0") == "1"

    # Login lockout (FR-01)
    MAX_FAILED_LOGINS = 5
    LOCK_MINUTES = 15
    RESET_TOKEN_MINUTES = 60
    MIN_PASSWORD_LENGTH = 8

    CSRF_ENABLED = True


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SESSION_TYPE = "filesystem"
    CSRF_ENABLED = False
    MAX_FAILED_LOGINS = 5
