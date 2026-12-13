def test_health(client):
    root = client.get("/health")
    assert root.status_code == 200
    assert root.json() == {"status": "ok"}

    api = client.get("/api/v1/health")
    assert api.status_code == 200
    assert api.json() == {"status": "ok"}
    assert "secret" not in api.text.lower()
    assert "password" not in api.text.lower()
