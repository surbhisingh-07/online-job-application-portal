import os
import secrets
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    """Application configuration loaded from environment variables."""

    SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)

    MYSQL_HOST = os.environ.get("MYSQL_HOST", "localhost")
    MYSQL_PORT = int(os.environ.get("MYSQL_PORT", "3306"))
    MYSQL_USER = os.environ.get("MYSQL_USER", "")
    MYSQL_PASSWORD = os.environ.get("MYSQL_PASSWORD", "")
    MYSQL_DATABASE = os.environ.get("MYSQL_DATABASE", "jobconnect_db")

    UPLOAD_FOLDER = os.environ.get(
        "UPLOAD_FOLDER", os.path.join(BASE_DIR, "uploads")
    )
    MAX_CONTENT_LENGTH = int(
        os.environ.get("MAX_CONTENT_LENGTH", str(5 * 1024 * 1024))
    )
    ALLOWED_RESUME_EXTENSIONS = {"pdf", "doc", "docx"}

    # Optional test SQLite path when running automated tests without MySQL
    TEST_SQLITE_PATH = os.environ.get("TEST_SQLITE_PATH", "")
    TESTING = False


class TestingConfig(Config):
    """Configuration for automated pytest runs."""

    TESTING = True
    SECRET_KEY = os.environ.get("SECRET_KEY") or "pytest-ephemeral-secret-key"
