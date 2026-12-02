import os
from datetime import timedelta
from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))


class Config:
    """Base application configuration."""

    SECRET_KEY = os.environ.get("SECRET_KEY") or "dev-smart-wall-paint-visualizer-key-2026"
    INSTANCE_DIR = os.path.join(BASE_DIR, "instance")
    os.makedirs(INSTANCE_DIR, exist_ok=True)

    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL") or (
        f"sqlite:///{os.path.join(INSTANCE_DIR, 'smart_wall_visualizer.db')}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Secure private storage outside static/ so room photos are never publicly exposed
    PRIVATE_UPLOAD_ROOT = os.path.join(INSTANCE_DIR, "private_uploads")
    ORIGINALS_DIR = os.path.join(PRIVATE_UPLOAD_ROOT, "originals")
    MASKS_DIR = os.path.join(PRIVATE_UPLOAD_ROOT, "masks")
    RENDERS_DIR = os.path.join(PRIVATE_UPLOAD_ROOT, "renders")

    # Public static asset paths (curated patterns & sample showcases)
    PATTERNS_DIR = os.path.join(BASE_DIR, "app", "static", "patterns")
    IMAGES_DIR = os.path.join(BASE_DIR, "app", "static", "images")

    MAX_UPLOAD_MB = int(os.environ.get("MAX_UPLOAD_MB", 12))
    MAX_CONTENT_LENGTH = MAX_UPLOAD_MB * 1024 * 1024
    ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png"}

    WTF_CSRF_ENABLED = True
    REMEMBER_COOKIE_DURATION = timedelta(days=14)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"

    # Admin bootstrap credentials from environment
    ADMIN_FULL_NAME = os.environ.get("ADMIN_FULL_NAME", "Studio Administrator")
    ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@smartwallvisualizer.com")
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "Admin@Visual2026!")


class TestConfig(Config):
    """Testing configuration using isolated in-memory/temp storage."""

    TESTING = True
    WTF_CSRF_ENABLED = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
