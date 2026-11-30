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
