from fastapi.testclient import TestClient

from clause_assist.api import app


def test_health_and_components():
    with TestClient(app) as client:
        assert client.get("/api/health").status_code == 200
        assert "parser" in client.get("/api/components").json()


def test_documents_retrieve_and_clear():
    with TestClient(app) as client:
        documents = client.get("/api/documents").json()["documents"]
        assert len(documents) == 2
        response = client.post("/api/retrieve", json={
            "session_id": "synthetic",
            "doc_id": "policy:synthetic-audited-001",
            "question": "What are the conditions?",
        })
        assert response.status_code == 200
        assert response.json()["policy_pool"][0]["alias"] == "P1"
        assert client.post("/api/session/clear").json()["status"] == "cleared"


def test_quarantine_rejected_and_synthetic_ask_allowed():
    with TestClient(app) as client:
        session = client.post("/api/session").json()["session_id"]
        blocked = client.post("/api/ask", json={
            "session_id": session,
            "doc_id": "policy:synthetic-provisional-001",
            "question": "Is this covered?",
        })
        assert blocked.status_code == 200
        assert blocked.json()["state"] == "blocked"

        allowed = client.post("/api/ask", json={
            "session_id": session,
            "doc_id": "policy:synthetic-audited-001",
            "question": "What are the conditions?",
        })
        assert allowed.status_code == 200
        assert allowed.json()["state"] == "evidence_only"
