import pytest
from backend.app.core.config import Settings
from backend.app.core.errors import ConfigurationError


def test_config_defaults_and_normalization():
    s = Settings(DATABASE_URL="postgres://user:pass@host:5432/db")
    assert s.DATABASE_URL == "postgresql://user:pass@host:5432/db"
    assert "Mimic" in s.APP_NAME


def test_secret_sanitization():
    s = Settings(
        SECRET_KEY="super-secret-key-12345",
        DATABASE_URL="postgresql://user:secretpassword@db.render.com:5432/mimic",
        ELEVENLABS_API_KEY="xi-api-key-test-999"
    )
    sanitized = s.get_sanitized_config()
    assert sanitized["SECRET_KEY"] == "******"
    assert sanitized["ELEVENLABS_API_KEY"] == "******"
    assert "secretpassword" not in sanitized["DATABASE_URL"]


def test_production_startup_rejects_missing_database():
    """Proves production startup strictly rejects unconfigured database instead of falling back to SQLite."""
    s = Settings(
        ENVIRONMENT="production",
        DATABASE_URL=None,
        SECRET_KEY="a-valid-production-secret-key-32chars"
    )
    with pytest.raises(ConfigurationError) as exc_info:
        s.validate_startup()
    assert "Production requires a PostgreSQL database" in str(exc_info.value)


def test_production_startup_rejects_insecure_secret_key():
    """Proves production startup strictly rejects default or missing secret keys."""
    s = Settings(
        ENVIRONMENT="production",
        DATABASE_URL="postgresql://user:pass@host:5432/mimic",
        SECRET_KEY="mimic-default-secret-key-change-in-production"
    )
    with pytest.raises(ConfigurationError) as exc_info:
        s.validate_startup()
    assert "securely configured SECRET_KEY" in str(exc_info.value)


def test_sqlite_remains_usable_in_dev_and_tests():
    """Proves SQLite remains permitted in local development and automated testing environments."""
    s_dev = Settings(ENVIRONMENT="development", DATABASE_URL=None)
    assert s_dev.get_database_url().startswith("sqlite:///")

    s_test = Settings(ENVIRONMENT="test", DATABASE_URL=None)
    assert s_test.get_database_url().startswith("sqlite:///")
