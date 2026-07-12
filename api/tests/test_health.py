from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_returns_ok() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "brandflow-api"
    assert body["version"]


def test_docs_available_outside_production() -> None:
    response = client.get("/docs")

    assert response.status_code == 200
