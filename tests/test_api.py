from fastapi.testclient import TestClient

from clause_assist.api import app


def test_health_and_components():
    with TestClient(app) as client:
        assert client.get("/api/health").status_code == 200
        assert "parser" in client.get("/api/components").json()


def test_field_schema_endpoint_exposes_authoritative_controls():
    with TestClient(app) as client:
        schema = client.get("/api/field-schema").json()
        assert schema["version"] == 1
        assert "claim_context_fields" in schema
        assert "cost_sharing_fields" in schema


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


def test_audit_note_contains_the_same_retrieved_evidence_excerpts():
    with TestClient(app) as client:
        session = client.post("/api/session").json()["session_id"]
        response = client.post("/api/ask", json={
            "session_id": session,
            "doc_id": "policy:synthetic-audited-001",
            "question": "What are the conditions?",
            "mode": "clause_lookup",
        })

        assert response.status_code == 200
        data = response.json()
        note = data["audit_note"]
        assert all(item["excerpt"] in note for item in data["evidence"])
        assert all(f'[{item["alias"]}]' in note for item in data["evidence"])
        assert "Synthetic audited fixture." not in note
        assert "Final claim decision remains with the TPA and insurer." in note


def test_claim_triage_requires_schema_fields_and_rejects_identifiers():
    with TestClient(app) as client:
        session = client.post("/api/session").json()["session_id"]
        incomplete = client.post("/api/ask", json={
            "session_id": session,
            "doc_id": "policy:synthetic-audited-001",
            "question": "What are the conditions?",
            "mode": "claim_triage",
            "claim_context": {},
        })
        assert incomplete.status_code == 400
        assert incomplete.json()["detail"]["code"] == "CLAIM_CONTEXT_INCOMPLETE"

        identifier = client.post("/api/ask", json={
            "session_id": session,
            "doc_id": "policy:synthetic-audited-001",
            "question": "What are the conditions?",
            "mode": "clause_lookup",
            "claim_context": {"diagnosis_or_procedure": "patient@example.com"},
        })
        assert identifier.status_code == 400
        assert identifier.json()["detail"]["code"] == "IDENTIFIER_DETECTED"


def test_generator_switch_dispatches_and_missing_model_is_explicit(monkeypatch):
    monkeypatch.setenv("CLAUSE_ASSIST_GENERATOR", "mock")
    with TestClient(app) as client:
        health = client.get("/api/health").json()
        assert health["generator_mode"] == "mock"
        assert health["generator_configured"] is True
        session = client.post("/api/session").json()["session_id"]
        response = client.post("/api/ask", json={
            "session_id": session,
            "doc_id": "policy:synthetic-audited-001",
            "question": "What are the conditions?",
        })
        assert response.status_code == 200
        assert response.json()["generator_mode"] == "mock"
        assert response.json()["citations"] == ["P1", "R1"]


def test_llama_generator_missing_model_returns_structured_error(monkeypatch):
    monkeypatch.setenv("CLAUSE_ASSIST_GENERATOR", "exact_sompoa_gguf")
    monkeypatch.delenv("CLAUSE_ASSIST_GGUF_PATH", raising=False)
    with TestClient(app) as client:
        session = client.post("/api/session").json()["session_id"]
        response = client.post("/api/ask", json={
            "session_id": session,
            "doc_id": "policy:synthetic-audited-001",
            "question": "What are the conditions?",
        })
        assert response.status_code == 503
        assert response.json()["detail"]["code"] == "GENERATOR_NOT_READY"


def test_health_reports_generator_not_ready_when_model_missing(monkeypatch):
    monkeypatch.setenv("CLAUSE_ASSIST_GENERATOR", "exact_sompoa_gguf")
    monkeypatch.delenv("CLAUSE_ASSIST_GGUF_PATH", raising=False)
    with TestClient(app) as client:
        health = client.get("/api/health").json()
        assert health["generator_configured"] is False
        assert health["generator_ready"] is False
        assert health["generator_readiness_reason"] == "model_path_missing"


def test_active_config_uses_selected_generator_without_exposing_model_paths(monkeypatch):
    monkeypatch.setenv("CLAUSE_ASSIST_GENERATOR", "mock")
    with TestClient(app) as client:
        config = client.get("/api/config/active")
        assert config.status_code == 200
        assert config.json()["resolved"]["generator"]["type"] == "mock"
        assert "model_path" not in config.json()["resolved"]["generator"]
