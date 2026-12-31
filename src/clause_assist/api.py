from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .experiments import PROJECT_ROOT, config_hash, list_components, load_experiment


ACTIVE_CONFIG = PROJECT_ROOT / "configs" / "experiments" / "evidence_only.yaml"

DOCUMENTS = {
    "policy:synthetic-audited-001": {
        "doc_id": "policy:synthetic-audited-001",
        "product": "Synthetic Retail Health",
        "uin": "SYN-001",
        "wording_version": "v1",
        "effective_period": "2027-01-01 to 2027-12-31",
        "audit_status": "audited",
        "quarantine_status": "clear",
        "answering_enabled": True,
    },
    "policy:synthetic-provisional-001": {
        "doc_id": "policy:synthetic-provisional-001",
        "product": "Synthetic Retail Health",
        "uin": "SYN-002",
        "wording_version": "provisional",
        "effective_period": "unverified",
        "audit_status": "pending",
        "quarantine_status": "quarantined",
        "answering_enabled": False,
    },
}

SESSIONS: dict[str, dict] = {}


class AskRequest(BaseModel):
    session_id: str
    doc_id: str
    question: str = Field(min_length=1)
    mode: str = "clause_lookup"
    claim_context: dict = Field(default_factory=dict)


class RetrieveRequest(BaseModel):
    session_id: str
    doc_id: str
    question: str = Field(min_length=1)


app = FastAPI(title="Cashless Pre-authorisation Clause Assist")


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "active_profile": "local_cpu",
        "qdrant_reachable": False,
        "generator_mode": "evidence_only",
        "answering_enabled": True,
    }


@app.get("/api/components")
def components():
    return list_components()


@app.get("/api/config/active")
def active_config():
    config = load_experiment(ACTIVE_CONFIG)
    resolved = config.model_dump()
    for stage in ("parser", "embedder", "reranker", "generator"):
        value = resolved.get(stage)
        if isinstance(value, dict):
            for key in ("path", "model_path"):
                if key in value:
                    value[key] = "<redacted>"
    return {"name": config.name, "config_hash": config_hash(config), "resolved": resolved}


@app.get("/api/documents")
def documents():
    return {"documents": list(DOCUMENTS.values())}


@app.post("/api/session")
def create_session():
    session_id = str(uuid4())
    SESSIONS[session_id] = {"turns": []}
    return {"session_id": session_id}


@app.post("/api/retrieve")
def retrieve(request: RetrieveRequest):
    document = DOCUMENTS.get(request.doc_id)
    if not document:
        raise HTTPException(status_code=404, detail={"code": "UNKNOWN_DOC_ID", "message": "Exact document not found"})
    policy_allowed = document["answering_enabled"]
    policy_pool = [{
        "alias": "P1",
        "chunk_id": "synthetic:policy:P1",
        "doc_id": request.doc_id,
        "page": 12,
        "clause_id": "3.1",
        "excerpt": "Synthetic policy evidence for UI smoke testing.",
        "dense_score": 0.91,
        "rerank_score": None,
    }] if policy_allowed else []
    irdai_pool = [{
        "alias": "R1",
        "chunk_id": "synthetic:irdai:R1",
        "doc_id": "irdai:synthetic-001",
        "page": 4,
        "clause_id": "IRDAI-1",
        "excerpt": "Synthetic regulatory evidence for UI smoke testing.",
        "dense_score": 0.88,
        "rerank_score": None,
    }] if policy_allowed else []
    return {
        "policy_pool": policy_pool,
        "irdai_pool": irdai_pool,
        "config_hash": config_hash(load_experiment(ACTIVE_CONFIG)),
        "latency_ms": {"retrieval": 0},
    }


@app.post("/api/ask")
def ask(request: AskRequest):
    document = DOCUMENTS.get(request.doc_id)
    if not document:
        raise HTTPException(status_code=404, detail={"code": "UNKNOWN_DOC_ID", "message": "Exact document not found"})
    if not document["answering_enabled"]:
        return {
            "state": "blocked",
            "answer": "Answering is disabled until this policy wording receives owner audit.",
            "reason_code": "PROVISIONAL_OR_QUARANTINED",
            "citations": [],
            "evidence": [],
        }
    evidence = retrieve(RetrieveRequest(session_id=request.session_id, doc_id=request.doc_id, question=request.question))
    return {
        "state": "evidence_only",
        "answer": "The synthetic evidence-only position is available; no claim decision is made.",
        "conditions": ["Audit status: audited"],
        "exceptions": [],
        "irdai_position": "Synthetic regulatory evidence is separate and non-decisional.",
        "citations": ["P1", "R1"],
        "evidence": evidence["policy_pool"] + evidence["irdai_pool"],
        "audit_note": "Synthetic audited fixture. Human TPA agent and insurer retain the claim decision.",
    }


@app.post("/api/session/clear")
def clear_session():
    SESSIONS.clear()
    return {"status": "cleared"}


DIST_DIR = PROJECT_ROOT / "dist"
if DIST_DIR.exists():
    app.mount("/assets", StaticFiles(directory=DIST_DIR / "assets"), name="assets")

    @app.get("/{path:path}")
    def spa_fallback(path: str):
        if path.startswith("api/"):
            raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "API route not found"})
        index = DIST_DIR / "index.html"
        return FileResponse(index) if index.exists() else HTTPException(status_code=404)
