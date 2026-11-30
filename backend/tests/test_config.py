from backend.app.core.config import Settings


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
