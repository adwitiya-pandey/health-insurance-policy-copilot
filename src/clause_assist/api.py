from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import yaml

from .experiments import PROJECT_ROOT, config_hash, list_components, load_experiment
from .adapters import (
    create_chunker,
    create_lexical,
    create_vector_store,
    create_generator,
    create_parser,
    EmbeddingAdapter,
    RerankerAdapter,
    augment_evidence,
    hybrid_retrieve,
)
from .privacy import IdentifierDetectedError, require_deidentified_text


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


@app.get("/api/field-schema")
def field_schema():
    schema_path = PROJECT_ROOT / "field_schema.yaml"
    with schema_path.open("r", encoding="utf-8") as stream:
        return yaml.safe_load(stream) or {}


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
    policy_pool = []
    irdai_pool = []
    if policy_allowed:
        config = load_experiment(ACTIVE_CONFIG)
        policy_text = "Clause 3.1. Cashless pre-authorisation requires the exact policy wording and claim context.\n\nException: Emergency cases require follow-up evidence."
        regulatory_text = "IRDAI rule: policy provisions must be read with applicable regulatory requirements."
        chunker = create_chunker(config.chunker["type"])
        policy_chunks = chunker.chunk(policy_text, config.chunker)
        irdai_chunks = chunker.chunk(regulatory_text, config.chunker)
        for index, chunk in enumerate(policy_chunks, 1):
            chunk.update({"source_type": "policy", "doc_id": request.doc_id, "page": 12, "clause_id": "3.1", "excerpt": chunk["text"], "dense_score": 0.91})
            chunk["chunk_id"] = f"synthetic:policy:P{index}"
        for index, chunk in enumerate(irdai_chunks, 1):
            chunk.update({"source_type": "irdai", "doc_id": "irdai:synthetic-001", "page": 4, "clause_id": "IRDAI-1", "excerpt": chunk["text"], "dense_score": 0.88})
            chunk["chunk_id"] = f"synthetic:irdai:R{index}"
        embedder = EmbeddingAdapter("BAAI/bge-small-en-v1.5")
        policy_vectors = embedder.encode([c["text"] for c in policy_chunks], batch_size=16)
        irdai_vectors = embedder.encode([c["text"] for c in irdai_chunks], batch_size=16)
        policy_store = create_vector_store("numpy_exact")
        policy_store.upsert(policy_chunks, policy_vectors, {"namespace": "synthetic-policy"})
        policy_dense = policy_store.search(policy_vectors[0], {"doc_id": request.doc_id, "top_k": 10})
        irdai_store = create_vector_store("numpy_exact")
        irdai_store.upsert(irdai_chunks, irdai_vectors, {"namespace": "synthetic-irdai"})
        irdai_dense = irdai_store.search(irdai_vectors[0], {"top_k": 10})
        lexical = create_lexical("qdrant_bm25")
        policy_sparse = lexical.search(request.question, policy_chunks, {}) if lexical else []
        irdai_sparse = lexical.search(request.question, irdai_chunks, {}) if lexical else []
        policy_dense = hybrid_retrieve(policy_dense, policy_sparse, "hybrid_rrf", {"rrf_k": 60, "final_top_k": 10})
        irdai_dense = hybrid_retrieve(irdai_dense, irdai_sparse, "hybrid_rrf", {"rrf_k": 60, "final_top_k": 10})
        reranker = RerankerAdapter("none")
        policy_dense = reranker.rerank(request.question, policy_dense, top_n=10)
        irdai_dense = reranker.rerank(request.question, irdai_dense, top_n=10)
        policy_aliases = augment_evidence(policy_dense, [], "policy_first", {})
        irdai_aliases = augment_evidence([], irdai_dense, "policy_first", {})
        policy_pool = [dict(item, alias=item["alias"]) for item in policy_aliases]
        irdai_pool = [dict(item, alias=item["alias"]) for item in irdai_aliases]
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
    for key, value in request.claim_context.items():
        if isinstance(value, (str, int, float)):
            try:
                require_deidentified_text(str(value))
            except IdentifierDetectedError as exc:
                raise HTTPException(status_code=400, detail={"code": "IDENTIFIER_DETECTED", "message": str(exc)}) from exc
    if request.mode == "claim_triage":
        with (PROJECT_ROOT / "field_schema.yaml").open("r", encoding="utf-8") as stream:
            schema = yaml.safe_load(stream) or {}
        missing = [
            field["id"] for field in schema.get("claim_context_fields", [])
            if field.get("required_in_claim_triage") and not request.claim_context.get(field["id"])
        ]
        if missing:
            raise HTTPException(status_code=400, detail={
                "code": "CLAIM_CONTEXT_INCOMPLETE",
                "message": "Complete all required claim-triage fields.",
                "missing_fields": missing,
            })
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
