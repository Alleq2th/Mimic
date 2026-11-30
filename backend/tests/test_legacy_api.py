def test_legacy_voices_and_metaphors(client):
    r_voices = client.get("/api/voices")
    assert r_voices.status_code == 200
    voices = r_voices.json()["voices"]
    assert len(voices) >= 5
    assert any(v["id"] == "en-US-ChristopherNeural" for v in voices)

    r_metaphors = client.get("/api/metaphors")
    assert r_metaphors.status_code == 200
    metaphors = r_metaphors.json()["metaphors"]
    assert "network" in metaphors
    assert "door" in metaphors


def test_legacy_generate_endpoint(client):
    payload = {
        "topic": "Reverse Engineering Binaries",
        "voice": "en-US-ChristopherNeural",
        "accent_color": "#00F0FF"
    }
    res = client.post("/api/generate", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert "job_id" in data
    assert data["status"] == "queued"
    assert "/api/jobs/" in data["check_status_url"]

    # Poll status
    job_res = client.get(data["check_status_url"])
    assert job_res.status_code == 200
    assert job_res.json()["id"] == data["job_id"]


def test_legacy_generate_rejects_credentials_in_body(client):
    """Proves legacy generate endpoint returns HTTP 422 if client attempts to pass credentials."""
    payload = {
        "topic": "Security Testing",
        "elevenlabs_key": "insecure-xi-key-in-request"
    }
    res = client.post("/api/generate", json=payload)
    assert res.status_code == 422


def test_legacy_preview_voice_rejects_credentials_in_body(client):
    """Proves preview-voice rejects credentials in request body."""
    payload = {
        "text": "Testing voice preview",
        "elevenlabs_key": "insecure-xi-key-in-request"
    }
    res = client.post("/api/preview-voice", json=payload)
    assert res.status_code == 422
