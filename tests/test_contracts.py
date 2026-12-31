from __future__ import annotations

import hashlib

import pytest
from pydantic import ValidationError

from clause_assist.contracts import Answer, ChunkRecord, CorpusDocument, GeneratorDraft


def test_corpus_document_requires_sha256_and_defaults_to_quarantine() -> None:
    document = CorpusDocument(
        doc_id="policy:sample",
        source_type="policy",
        filename="sample.pdf",
        sha256=hashlib.sha256(b"sample").hexdigest(),
        page_count=10,
        corpus_version="corpus-v1.0",
    )
    assert document.audit_status == "pending"
    assert document.quarantined


def test_chunk_requires_qualified_citation_metadata() -> None:
    with pytest.raises(ValidationError):
        ChunkRecord(
            chunk_id="chunk-1",
            doc_id="policy:sample",
            source_type="policy",
            document_role="base_retail_health",
            section_path="",
            clause_id="",
            chunk_type="clause",
            pdf_page_start=1,
            pdf_page_end=1,
            excerpt_text="A clause.",
            excerpt_hash=hashlib.sha256(b"A clause.").hexdigest(),
            corpus_version="corpus-v1.0",
            chunking_version="v1",
        )


def test_generator_draft_rejects_uncontrolled_behavior() -> None:
    with pytest.raises(ValidationError):
        GeneratorDraft.model_validate(
            {"behavior": "APPROVE", "short_answer": ["Approved"]}
        )


def test_answer_enforces_controlled_regulatory_and_clause_position_enums() -> None:
    answer_payload = {
        "behavior": "ANSWERED",
        "reason_code": "synthetic",
        "clause_position": "APPROVE",
        "regulatory_tag": "CLEAR",
        "footer": "The human TPA and insurer decide the claim.",
        "corpus_version": "synthetic",
        "index_version": "synthetic",
        "config_profile": "local_cpu",
        "timestamp": "2026-01-01T00:00:00Z",
    }
    with pytest.raises(ValidationError):
        Answer.model_validate(answer_payload)
    answer_payload["clause_position"] = "CLAUSE_POSITION_SUPPORTED"
    with pytest.raises(ValidationError):
        Answer.model_validate(answer_payload)
