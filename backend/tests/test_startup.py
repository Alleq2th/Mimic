from unittest.mock import MagicMock
from backend.app.db.session import get_db as get_db_backend
try:
    from app.db.session import get_db as get_db_app
except ImportError:
    get_db_app = None

from backend.main import app


def test_health_endpoints(client):
    # Test /health
    r1 = client.get("/health")
    assert r1.status_code == 200
    data1 = r1.json()
    assert data1["status"] == "online"
    assert "version" in data1
    assert "ffmpeg" in data1

    # Test /api/health
    r2 = client.get("/api/health")
    assert r2.status_code == 200
    assert r2.json()["status"] == "online"


def test_readiness_probe(client):
    res = client.get("/api/ready")
    assert res.status_code == 200
    data = res.json()
    assert "checks" in data
    assert data["checks"]["database"] is True
    assert data["checks"]["storage"] is True


def test_static_files_served(client):
    res = client.get("/")
    assert res.status_code == 200
    assert "MIMIC" in res.text or "Mimic" in res.text or "<html" in res.text.lower()


def test_readiness_probe_returns_503_when_dependency_fails(client):
    """Proves /api/ready returns real HTTP 503 and sanitizes error without leaking internal details."""
    mock_db = MagicMock()
    mock_db.execute.side_effect = Exception("FATAL: password authentication failed for user=admin password=supersecretpass at postgres.internal:5432")

    if get_db_app:
        app.dependency_overrides[get_db_app] = lambda: mock_db
    app.dependency_overrides[get_db_backend] = lambda: mock_db

    try:
        res = client.get("/api/ready")
        assert res.status_code == 503
        data = res.json()
        assert data["ready"] is False
        assert data["checks"]["database"] is False
        assert data["checks"]["database_error"] == "Database connection failed"
        # Ensure credentials and internal hosts are NEVER leaked
        assert "supersecretpass" not in res.text
        assert "postgres.internal" not in res.text
    finally:
        if get_db_app:
            app.dependency_overrides.pop(get_db_app, None)
        app.dependency_overrides.pop(get_db_backend, None)
