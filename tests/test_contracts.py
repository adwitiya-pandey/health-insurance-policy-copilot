from __future__ import annotations

import hashlib

import pytest
from pydantic import ValidationError

from clause_assist.contracts import ChunkRecord, CorpusDocument, GeneratorDraft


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
        GeneratorDraft(behavior="APPROVE", short_answer=["Approved"])
