from app.config import Settings
from app.db import ensure_database_url_directory


def test_settings_normalize_postgres_urls() -> None:
    assert Settings(database_url="postgresql://example").resolved_database_url == "postgresql+psycopg://example"
    assert Settings(database_url="postgres://example").resolved_database_url == "postgresql+psycopg://example"


def test_ensure_database_url_directory_creates_parent(tmp_path) -> None:
    database_path = tmp_path / "nested" / "care.db"
    ensure_database_url_directory(f"sqlite:///{database_path}")

    assert database_path.parent.exists()
