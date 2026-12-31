from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Protocol, Sequence

from clause_assist.answering import validate_generator_draft
from clause_assist.augmenter import ContextBuilder, ContextPackage
from clause_assist.chunking import ChunkCandidate, table_aware_rule_chunks
from clause_assist.contracts import ChunkRecord, CorpusDocument, GeneratorDraft
from clause_assist.embeddings import FastEmbedBM25Encoder, QwenTextEncoder
from clause_assist.generation.local_llama import GeneratorInvocationError, GeneratorOutputError
from clause_assist.pdf_loader import PageImageParser, ParserType, PdfExtraction, extract_pdf
from clause_assist.retrieval import RerankedHit
from clause_assist.vector_store import QdrantVectorStore, SearchHit, VectorizedChunk

CHUNKING_VERSION = "clause-exception-table-v1"


class RetrieverPort(Protocol):
    result_limit: int

    def retrieve(
        self,
        question: str,
        *,
        selected_doc_id: str,
    ) -> tuple[list[SearchHit], list[SearchHit]]: ...


class RerankerPort(Protocol):
    def rerank(
        self,
        question: str,
        hits: Sequence[SearchHit],
        *,
        limit: int,
    ) -> list[RerankedHit]: ...


class GeneratorPort(Protocol):
    def generate(self, question: str, context: ContextPackage) -> GeneratorDraft: ...


@dataclass(frozen=True)
class IngestDocumentResult:
    doc_id: str
    page_count: int
    candidate_count: int
    indexed_chunk_count: int
    quarantined_page_count: int
    defect_count: int
    extraction_report_path: str


@dataclass(frozen=True)
class PipelineResult:
    draft: GeneratorDraft
    context: ContextPackage
    policy_retrieved: int
    regulatory_retrieved: int
    policy_reranked: int
    regulatory_reranked: int
    generator_status: str
    fallback_reason: str | None
    elapsed_seconds: float


def corpus_document_from_manifest(entry: Mapping[str, Any]) -> CorpusDocument:
    fields = CorpusDocument.model_fields
    payload = {key: value for key, value in entry.items() if key in fields}
    return CorpusDocument.model_validate(payload)


def _chunk_record(
    candidate: ChunkCandidate,
    document: CorpusDocument,
    *,
    extraction_version: str,
    extraction_method: str = "pdfplumber",
) -> ChunkRecord:
    excerpt_hash = hashlib.sha256(candidate.excerpt_text.encode("utf-8")).hexdigest()
    chunk_id = hashlib.sha256(
        (
            f"{document.doc_id}|{candidate.pdf_page_start}|{candidate.pdf_page_end}|"
            f"{candidate.section_path}|{candidate.clause_id}|{excerpt_hash}"
        ).encode("utf-8")
    ).hexdigest()[:32]
    return ChunkRecord(
        chunk_id=chunk_id,
        doc_id=document.doc_id,
        source_type=document.source_type,
        audit_status=document.audit_status,
        quarantined=document.quarantined,
        document_role=document.document_role or "unclassified",
        lob_applicability=document.lob_applicability,
        product=document.product,
        uin=document.uin,
        wording_version=document.wording_version,
        variant_applicability=document.plan_variants,
        optional_cover=document.optional_covers,
        policy_type_scope=document.policy_type_scope,
        section_path=candidate.section_path,
        clause_id=candidate.clause_id or f"TABLE-P{candidate.pdf_page_start}",
        parent_bundle_id=(
            f"{document.doc_id}:{candidate.parent_bundle_id}"
            if candidate.parent_bundle_id
            else None
        ),
        extraction_method=extraction_method,
        extraction_version=extraction_version,
        chunk_type=candidate.chunk_type,
        pdf_page_start=candidate.pdf_page_start,
        pdf_page_end=candidate.pdf_page_end,
        excerpt_text=candidate.excerpt_text,
        excerpt_hash=excerpt_hash,
        authority_tier=document.authority_tier,
        mandatory_language=document.mandatory_language,
        effective_period=document.effective_period,
        superseded_by=document.superseded_by,
        transitional_rule=document.transitional_rule,
        corpus_version=document.corpus_version,
        chunking_version=CHUNKING_VERSION,
    )


def prepare_chunk_records(
    extraction: PdfExtraction,
    document: CorpusDocument,
    *,
    max_chars: int = 8192,
) -> tuple[list[ChunkRecord], list[dict[str, Any]]]:
    if (
        extraction.doc_id != document.doc_id
        or extraction.sha256 != document.sha256
        or extraction.source_type != document.source_type
    ):
        raise ValueError("PDF extraction identity does not match the manifest document.")
    candidates = table_aware_rule_chunks(extraction.pages, max_chars=max_chars)
    defective_pages = {
        page.pdf_page
        for page in extraction.pages
        if page.cross_check_status != "pass"
    }
    defects = [
        {
            "pdf_page": page.pdf_page,
            "kind": page.cross_check_status,
            "mismatches": list(page.cross_check_mismatches),
        }
        for page in extraction.pages
        if page.cross_check_status != "pass"
    ]
    chunks = []
    for candidate in candidates:
        pages = set(range(candidate.pdf_page_start, candidate.pdf_page_end + 1))
        bad_pages = sorted(pages & defective_pages)
        if bad_pages:
            defects.append(
                {
                    "pdf_page": bad_pages,
                    "kind": "chunk_quarantined_by_page_cross_check",
                    "chunk_parent_bundle_id": candidate.parent_bundle_id,
                }
            )
            continue
        if candidate.oversized:
            defects.append(
                {
                    "pdf_page": [candidate.pdf_page_start, candidate.pdf_page_end],
                    "kind": "oversized_chunk_after_sub_clause_split",
                    "chunk_parent_bundle_id": candidate.parent_bundle_id,
                }
            )
            continue
        chunks.append(
            _chunk_record(
                candidate,
                document,
                extraction_version=extraction.parser_version,
                extraction_method=extraction.parser,
            )
        )
    return chunks, defects


def index_chunks(
    chunks: Sequence[ChunkRecord],
    *,
    dense_encoder: QwenTextEncoder,
    sparse_encoder: FastEmbedBM25Encoder,
    store: QdrantVectorStore,
    batch_size: int = 16,
) -> int:
    if batch_size < 1:
        raise ValueError("batch_size must be positive.")
    indexed = 0
    for start in range(0, len(chunks), batch_size):
        batch = chunks[start : start + batch_size]
        texts = [chunk.excerpt_text for chunk in batch]
        dense_vectors = dense_encoder.encode_documents(texts, batch_size=batch_size)
        sparse_vectors = sparse_encoder.encode_documents(texts)
        if len(dense_vectors) != len(batch) or len(sparse_vectors) != len(batch):
            raise ValueError("An encoder returned a different number of vectors than input chunks.")
        vectorized = []
        for chunk, dense, sparse in zip(batch, dense_vectors, sparse_vectors):
            if len(dense) != 1024:
                raise ValueError(f"{chunk.chunk_id}: expected a 1024-dimensional dense vector.")
            if not sparse.indices or len(sparse.indices) != len(sparse.values):
                raise ValueError(f"{chunk.chunk_id}: invalid sparse BM25 vector.")
            vectorized.append(VectorizedChunk(chunk=chunk, dense=dense, sparse=sparse))
        indexed += store.upsert(vectorized, batch_size=batch_size)
    return indexed


def ingest_pdf(
    *,
    pdf_path: Path,
    document: CorpusDocument,
    dense_encoder: QwenTextEncoder,
    sparse_encoder: FastEmbedBM25Encoder,
    store: QdrantVectorStore,
    report_dir: Path,
    parser_type: ParserType = "pdfplumber",
    page_image_parser: PageImageParser | None = None,
    infinity_render_scale: int = 2,
    max_chunk_chars: int = 8192,
    embedding_batch_size: int = 16,
) -> IngestDocumentResult:
    extraction = extract_pdf(
        pdf_path,
        document,
        parser_type=parser_type,
        page_image_parser=page_image_parser,
        infinity_render_scale=infinity_render_scale,
    )
    chunks, defects = prepare_chunk_records(
        extraction,
        document,
        max_chars=max_chunk_chars,
    )
    indexed_count = index_chunks(
        chunks,
        dense_encoder=dense_encoder,
        sparse_encoder=sparse_encoder,
        store=store,
        batch_size=embedding_batch_size,
    )
    report_dir.mkdir(parents=True, exist_ok=True)
    safe_doc_id = re.sub(r"[^A-Za-z0-9._-]+", "_", document.doc_id)
    report_path = report_dir / f"{safe_doc_id}.json"
    report = extraction.to_dict()
    report["chunking"] = {
        "version": CHUNKING_VERSION,
        "candidate_count": len(table_aware_rule_chunks(extraction.pages, max_chars=max_chunk_chars)),
        "indexed_chunk_count": indexed_count,
        "defects": defects,
    }
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return IngestDocumentResult(
        doc_id=document.doc_id,
        page_count=extraction.page_count,
        candidate_count=report["chunking"]["candidate_count"],
        indexed_chunk_count=indexed_count,
        quarantined_page_count=sum(page.cross_check_status != "pass" for page in extraction.pages),
        defect_count=len(defects),
        extraction_report_path=str(report_path),
    )


class ClauseAssistPipeline:
    def __init__(
        self,
        *,
        documents: Mapping[str, CorpusDocument],
        retriever: RetrieverPort,
        reranker: RerankerPort,
        context_builder: ContextBuilder,
        generator: GeneratorPort,
    ) -> None:
        self.documents = dict(documents)
        self.retriever = retriever
        self.reranker = reranker
        self.context_builder = context_builder
        self.generator = generator

    def ask(self, *, selected_doc_id: str, question: str) -> PipelineResult:
        if not question.strip():
            raise ValueError("question must not be empty.")
        document = self.documents.get(selected_doc_id)
        if document is None:
            raise ValueError("selected_doc_id does not exist in the manifest.")
        if (
            document.source_type != "policy"
            or document.document_role != "base_retail_health"
            or document.line_of_business != "health"
            or document.audit_status != "audited"
            or document.quarantined
            or not document.owner_audit_confirmed
        ):
            raise ValueError(
                "The selected wording is provisional, unaudited, or quarantined; answering is disabled."
            )

        start = time.perf_counter()
        policy_hits, regulatory_hits = self.retriever.retrieve(
            question,
            selected_doc_id=selected_doc_id,
        )
        policy_reranked = self.reranker.rerank(
            question,
            policy_hits,
            limit=self.retriever.result_limit,
        )
        regulatory_reranked = self.reranker.rerank(
            question,
            regulatory_hits,
            limit=self.retriever.result_limit,
        )
        context = self.context_builder.build(policy_reranked, regulatory_reranked)
        generator_status = "generated"
        fallback_reason = None
        try:
            draft = self.generator.generate(question, context)
        except (GeneratorInvocationError, GeneratorOutputError) as error:
            generator_status = "evidence_only_fallback"
            fallback_reason = str(error)
            draft = GeneratorDraft(behavior="EVIDENCE_ONLY")
        else:
            issues = validate_generator_draft(
                draft,
                available_citation_ids=context.citation_ids,
                available_fact_ids=set(),
            )
            if issues:
                generator_status = "evidence_only_fallback"
                fallback_reason = "draft_validation_failed:" + ",".join(
                    issue.code for issue in issues
                )
                draft = GeneratorDraft(behavior="EVIDENCE_ONLY")
        return PipelineResult(
            draft=draft,
            context=context,
            policy_retrieved=len(policy_hits),
            regulatory_retrieved=len(regulatory_hits),
            policy_reranked=len(policy_reranked),
            regulatory_reranked=len(regulatory_reranked),
            generator_status=generator_status,
            fallback_reason=fallback_reason,
            elapsed_seconds=time.perf_counter() - start,
        )
