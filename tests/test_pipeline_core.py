from __future__ import annotations

import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from clause_assist.augmenter import ContextBuilder, ContextPackage
from clause_assist.chunking import PageText
from clause_assist.contracts import CorpusDocument
from clause_assist.generation import local_llama
from clause_assist.generation.local_llama import GeneratorInvocationError
from clause_assist.infinity_parser import ParsedPage
from clause_assist.pipeline import ClauseAssistPipeline, prepare_chunk_records
from clause_assist.pdf_loader import PdfExtraction, PdfIdentityMismatchError, extract_pdf
from clause_assist.integrity import sha256_file
from clause_assist.retrieval import RerankedHit
from clause_assist.vector_store import SearchHit


def _document(**overrides) -> CorpusDocument:
    values = {
        "doc_id": "policy:test",
        "source_type": "policy",
        "filename": "test.pdf",
        "sha256": "a" * 64,
        "page_count": 2,
        "corpus_version": "test-v1",
        "audit_status": "pending",
        "quarantined": True,
    }
    return CorpusDocument(**{**values, **overrides})


def test_chunk_preparation_excludes_cross_check_defects() -> None:
    document = _document()
    extraction = PdfExtraction(
        doc_id=document.doc_id,
        filename=document.filename,
        source_type=document.source_type,
        sha256=document.sha256,
        page_count=2,
        parser="pdfplumber",
        parser_version="test",
        extraction_settings_version="test",
        model_revision=None,
        prompt_version=None,
        pages=(
            PageText(1, "BENEFITS\n1.1 Hospitalisation is covered.", cross_check_status="pass"),
            PageText(
                2,
                "1.2 Waiting period is 30 days.",
                cross_check_status="mismatch",
                cross_check_mismatches=("30 days",),
            ),
        ),
    )

    chunks, defects = prepare_chunk_records(extraction, document)

    assert len(chunks) == 1
    assert chunks[0].pdf_page_start == 1
    assert chunks[0].audit_status == "pending"
    assert chunks[0].quarantined is True
    assert chunks[0].parent_bundle_id
    assert any(item["kind"] == "mismatch" for item in defects)


def test_pdf_loader_records_blank_page_as_no_text_layer(tmp_path) -> None:
    from pypdf import PdfWriter

    path = tmp_path / "blank.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    with path.open("wb") as stream:
        writer.write(stream)
    document = _document(
        filename=path.name,
        sha256=sha256_file(path),
        page_count=1,
    )

    extraction = extract_pdf(path, document)

    assert extraction.page_count == 1
    assert extraction.pages[0].cross_check_status == "no_text_layer"
    assert extraction.pages[0].layout_category == "empty"
    assert extraction.pages[0].characters == ()


def test_pdf_loader_rejects_manifest_hash_mismatch(tmp_path) -> None:
    from pypdf import PdfWriter

    path = tmp_path / "blank.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    with path.open("wb") as stream:
        writer.write(stream)

    with pytest.raises(PdfIdentityMismatchError, match="SHA-256"):
        extract_pdf(path, _document(filename=path.name))


def test_infinity_loader_records_provenance_and_keeps_model_output_quarantined_without_text_layer(
    tmp_path,
) -> None:
    from pypdf import PdfWriter

    path = tmp_path / "blank.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    with path.open("wb") as stream:
        writer.write(stream)
    document = _document(
        filename=path.name,
        sha256=sha256_file(path),
        page_count=1,
    )

    class FakeInfinityParser:
        model_revision = "synthetic-revision"
        prompt_version = "synthetic-prompt"
        transformers_version = "synthetic-transformers"
        weights_sha256 = "c" * 64

        def parse_page(self, image):
            assert image.mode == "RGB"
            raw_json = {
                "elements": [
                    {
                        "bbox": [10, 20, 900, 200],
                        "category": "text",
                        "text": "Policy waiting period is 30 days.",
                    }
                ]
            }
            return ParsedPage(
                raw_output=json.dumps(raw_json),
                raw_json=raw_json,
                layout_elements=(
                    {
                        "reading_order": 0,
                        "bbox": [10, 20, 900, 200],
                        "bbox_coordinate_system": "normalized_0_1000",
                        "category": "text",
                        "text": "Policy waiting period is 30 days.",
                    },
                ),
                text="Policy waiting period is 30 days.",
                tables=(),
                table_html=(),
            )

    extraction = extract_pdf(
        path,
        document,
        parser_type="infinity",
        page_image_parser=FakeInfinityParser(),
    )

    page = extraction.pages[0]
    assert extraction.parser == "infinity"
    assert extraction.model_revision == "synthetic-revision"
    assert extraction.prompt_version == "synthetic-prompt"
    assert page.layout_elements[0]["bbox"] == [10, 20, 900, 200]
    raw_parser_output = page.raw_metadata.get("raw_parser_output")
    assert isinstance(raw_parser_output, str)
    assert "30 days" in raw_parser_output
    assert page.raw_metadata["weights_sha256"] == "c" * 64
    assert page.cross_check_status == "no_text_layer"


def test_context_aliases_are_assigned_after_both_pools_are_packed() -> None:
    policy_chunk = _document(
        audit_status="audited",
        quarantined=False,
        owner_audit_confirmed=True,
    )
    from clause_assist.pipeline import _chunk_record
    from clause_assist.chunking import ChunkCandidate

    policy = _chunk_record(
        ChunkCandidate("Benefits", "1.1", 1, 1, "Hospitalisation benefit.", "clause"),
        policy_chunk,
        extraction_version="test",
    )
    regulatory_doc = CorpusDocument(
        doc_id="regulatory:test",
        source_type="regulatory",
        filename="irdai.pdf",
        sha256="b" * 64,
        page_count=1,
        corpus_version="test-v1",
        audit_status="audited",
        quarantined=False,
    )
    regulatory = _chunk_record(
        ChunkCandidate("Health", "3.2", 4, 4, "Insurer shall disclose terms.", "clause"),
        regulatory_doc,
        extraction_version="test",
    )
    package = ContextBuilder(max_context_chars=2000).build(
        [RerankedHit(SearchHit(policy, 0.9), 0.8)],
        [RerankedHit(SearchHit(regulatory, 0.7), 0.6)],
    )

    assert [item.reference.citation_id for item in package.evidence] == ["P1", "R1"]
    assert "policy:test" in package.rendered_context
    assert "regulatory:test" in package.rendered_context


def test_pipeline_blocks_provisional_policy_before_retrieval() -> None:
    class UnusedRetriever:
        result_limit = 1

        def retrieve(self, question, *, selected_doc_id):
            assert question == "What is the waiting period?"
            assert selected_doc_id == "policy:test"
            raise AssertionError("Provisional policy reached retrieval.")

    class UnusedReranker:
        def rerank(self, question, hits, *, limit):
            assert question == "What is the waiting period?"
            assert hits == []
            assert limit == 1
            raise AssertionError("Provisional policy reached reranking.")

    class UnusedGenerator:
        def generate(self, question, context):
            assert question == "What is the waiting period?"
            assert context.rendered_context == ""
            raise AssertionError("Provisional policy reached generation.")

    pipeline = ClauseAssistPipeline(
        documents={"policy:test": _document()},
        retriever=UnusedRetriever(),
        reranker=UnusedReranker(),
        context_builder=ContextBuilder(),
        generator=UnusedGenerator(),
    )

    with pytest.raises(ValueError, match="answering is disabled"):
        pipeline.ask(selected_doc_id="policy:test", question="What is the waiting period?")


def test_pipeline_returns_explicit_evidence_only_fallback_after_one_generator_failure() -> None:
    from clause_assist.chunking import ChunkCandidate
    from clause_assist.pipeline import _chunk_record

    policy_doc = _document(
        document_role="base_retail_health",
        line_of_business="health",
        audit_status="audited",
        quarantined=False,
        owner_audit_confirmed=True,
    )
    regulatory_doc = CorpusDocument(
        doc_id="regulatory:test",
        source_type="regulatory",
        filename="irdai.pdf",
        sha256="b" * 64,
        page_count=1,
        corpus_version="test-v1",
        audit_status="audited",
        quarantined=False,
    )
    policy_chunk = _chunk_record(
        ChunkCandidate("Benefits", "1.1", 1, 1, "Hospitalisation benefit.", "clause"),
        policy_doc,
        extraction_version="test",
    )
    regulatory_chunk = _chunk_record(
        ChunkCandidate("Health", "3.2", 4, 4, "Insurer shall disclose terms.", "clause"),
        regulatory_doc,
        extraction_version="test",
    )

    class Retriever:
        result_limit = 5

        def retrieve(self, question, *, selected_doc_id):
            assert question == "What is covered?"
            assert selected_doc_id == policy_doc.doc_id
            return (
                [SearchHit(policy_chunk, 0.9)],
                [SearchHit(regulatory_chunk, 0.8)],
            )

    class Reranker:
        def rerank(self, question, hits, *, limit):
            assert question == "What is covered?"
            return [RerankedHit(hit=hit, score=hit.score) for hit in hits[:limit]]

    class Generator:
        calls = 0

        def generate(self, question, context):
            assert question == "What is covered?"
            assert context.citation_ids == {"P1", "R1"}
            self.calls += 1
            raise GeneratorInvocationError("llama.cpp exited with status 1.")

    generator = Generator()
    pipeline = ClauseAssistPipeline(
        documents={policy_doc.doc_id: policy_doc},
        retriever=Retriever(),
        reranker=Reranker(),
        context_builder=ContextBuilder(),
        generator=generator,
    )

    result = pipeline.ask(
        selected_doc_id=policy_doc.doc_id,
        question="What is covered?",
    )

    assert generator.calls == 1
    assert result.generator_status == "evidence_only_fallback"
    assert result.draft.behavior == "EVIDENCE_ONLY"
    assert result.fallback_reason == "llama.cpp exited with status 1."
    assert {item.reference.citation_id for item in result.context.evidence} == {"P1", "R1"}


def test_llama_adapter_runs_once_with_closed_stdin_and_schema(tmp_path, monkeypatch) -> None:
    executable = tmp_path / "llama-cli"
    model = tmp_path / "generator.gguf"
    executable.write_bytes(b"binary")
    model.write_bytes(b"model")
    generator = local_llama.LlamaCppGenerator(
        executable=executable,
        model_path=model,
        threads=2,
        context_size=2048,
        max_tokens=64,
        timeout_seconds=5,
    )
    calls = []

    def fake_run(command, **kwargs):
        calls.append((command, kwargs))
        prompt = Path(command[command.index("--file") + 1]).read_text(encoding="utf-8")
        schema = json.loads(
            Path(command[command.index("--json-schema-file") + 1]).read_text(encoding="utf-8")
        )
        assert "What is covered?" in prompt
        assert schema["type"] == "object"
        assert kwargs["stdin"] is subprocess.DEVNULL
        return SimpleNamespace(
            returncode=0,
            stdout='{"behavior":"EVIDENCE_ONLY"}',
            stderr="",
        )

    monkeypatch.setattr(local_llama.subprocess, "run", fake_run)
    result = generator.generate(
        "What is covered?",
        ContextPackage(evidence=(), rendered_context="[P1] Benefits"),
    )

    assert result.behavior == "EVIDENCE_ONLY"
    assert len(calls) == 1
    assert "--reasoning" in calls[0][0]
    assert calls[0][1]["timeout"] == 5
