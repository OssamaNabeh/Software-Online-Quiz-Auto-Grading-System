"""Application configuration hierarchy for the Flask Application Factory (Bonus 1B).

Supports isolated environment profiles:
  - development : local SQLite/MySQL with debug mode enabled
  - testing     : in-memory SQLite, CSRF disabled for automated tests
  - production  : debug disabled, hardened cookie defaults
"""
import os
from datetime import timedelta

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(BASE_DIR, ".env"))
except ImportError:
    pass


class Config:
    """Base configuration shared across all environments."""
    ENV_NAME = "base"
    DEBUG = False
    TESTING = False
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", "sqlite:///" + os.path.join(BASE_DIR, "quiz.db")
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    SESSION_TYPE = "filesystem"
    SESSION_FILE_DIR = os.path.join(BASE_DIR, ".flask_session")
    SESSION_PERMANENT = True
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=30)
    IDLE_TIMEOUT_MINUTES = 30
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "0") == "1"

    MAX_FAILED_LOGINS = 5
    LOCK_MINUTES = 15
    RESET_TOKEN_MINUTES = 60
    MIN_PASSWORD_LENGTH = 8

    CSRF_ENABLED = True


class DevelopmentConfig(Config):
    """Local developer environment."""
    ENV_NAME = "development"
    DEBUG = True


class TestingConfig(Config):
    """Isolated in-memory test environment for pytest & app.test_client()."""
    ENV_NAME = "testing"
    TESTING = True
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SESSION_TYPE = "filesystem"
    CSRF_ENABLED = False
    MAX_FAILED_LOGINS = 5


class ProductionConfig(Config):
    """Hardened production environment (Docker / Gunicorn)."""
    ENV_NAME = "production"
    DEBUG = False
    TESTING = False
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "1") == "1"


# Backwards-compatible alias used by baseline Phase 4/5 tests
TestConfig = TestingConfig

CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}


def resolve_config(config_name=None):
    """Resolve a config name ('development'/'testing'/'production') or class."""
    if config_name is None:
        env = (os.environ.get("APP_CONFIG") or os.environ.get("FLASK_ENV") or "development").strip().lower()
        return CONFIG_MAP.get(env, Config)
    if isinstance(config_name, str):
        key = config_name.strip().lower()
        if key not in CONFIG_MAP:
            raise ValueError(f"Unknown configuration name: {config_name!r}. Expected one of {sorted(CONFIG_MAP)}.")
        return CONFIG_MAP[key]
    return config_name
