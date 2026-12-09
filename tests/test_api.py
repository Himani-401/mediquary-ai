from fastapi.testclient import TestClient
from app.main import app, store


client = TestClient(app)


def setup_function():
    store.clear_session("test-session")


def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_invalid_extension():
    response = client.post(
        "/api/upload",
        data={"session_id": "test-session"},
        files={"file": ("report.txt", b"hello", "text/plain")},
    )
    assert response.status_code == 400


def test_empty_pdf(monkeypatch):
    monkeypatch.setattr("app.main.extract_pdf", lambda data, filename: ([], 0))
    response = client.post(
        "/api/upload",
        data={"session_id": "test-session"},
        files={"file": ("report.pdf", b"%PDF", "application/pdf")},
    )
    assert response.status_code == 422


def test_chat_missing_document():
    response = client.post(
        "/api/chat",
        json={"session_id": "test-session", "document_ids": ["missing"], "question": "What is hemoglobin?"},
    )
    assert response.status_code == 404
