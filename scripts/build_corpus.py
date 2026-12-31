from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pdfplumber
from pydantic import ValidationError

from clause_assist.chunking import PageText, table_aware_rule_chunks
from clause_assist.contracts import ChunkRecord

ROOT = Path(__file__).resolve().parents[1]
CHUNKING_VERSION = "clause-exception-bundle-v1"
MAX_RETRIEVABLE_CHUNK_CHARS = 8192


def extract_approved(manifest: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    chunks = []
    defects = []
    counts = {}
    for document in manifest["documents"]:
        counts[document["doc_id"]] = 0
        if document["audit_status"] != "audited" or document["quarantined"]:
            continue
        folder = "irdai" if document["source_type"] == "regulatory" else "hdfc-ergo"
        pdf_path = ROOT / "data" / "raw" / folder / document["filename"]
        pages = []
        with pdfplumber.open(pdf_path) as pdf:
            for page_number, page in enumerate(pdf.pages, start=1):
                try:
                    tables = []
                    for table in page.extract_tables() or []:
                        tables.append(
                            "\n".join(
                                " | ".join(str(cell or "").strip() for cell in row)
                                for row in table
                            )
                        )
                    pages.append(PageText(page_number, page.extract_text() or "", tuple(tables)))
                except Exception as exc:
                    defects.append({
                        "doc_id": document["doc_id"],
                        "pdf_page": page_number,
                        "defect": f"{type(exc).__name__}: {exc}"[:300],
                    })
        for number, candidate in enumerate(table_aware_rule_chunks(pages), start=1):
            if not candidate.clause_id or candidate.section_path == "Unqualified section":
                defects.append({
                    "doc_id": document["doc_id"],
                    "pdf_page": candidate.pdf_page_start,
                    "defect": "unqualified_clause_or_section_metadata",
                })
                continue
            if len(candidate.excerpt_text) > MAX_RETRIEVABLE_CHUNK_CHARS:
                defects.append({
                    "doc_id": document["doc_id"],
                    "pdf_page": candidate.pdf_page_start,
                    "defect": "oversized_chunk_requires_rule_aware_split",
                })
                continue
            role = document.get("document_role")
            if not role:
                defects.append({
                    "doc_id": document["doc_id"],
                    "pdf_page": candidate.pdf_page_start,
                    "defect": "audited_document_role_missing",
                })
                continue
            excerpt_hash = hashlib.sha256(candidate.excerpt_text.encode("utf-8")).hexdigest()
            chunk = {
                    "chunk_id": f"{document['doc_id']}:{candidate.clause_id}:{candidate.pdf_page_start}-{candidate.pdf_page_end}:{number}",
                    "doc_id": document["doc_id"],
                    "source_type": document["source_type"],
                    "document_role": role,
                    "lob_applicability": document.get("lob_applicability"),
                    "product": document.get("product"),
                    "uin": document.get("uin"),
                    "wording_version": document.get("wording_version"),
                    "section_path": candidate.section_path,
                    "clause_id": candidate.clause_id,
                    "chunk_type": candidate.chunk_type,
                    "pdf_page_start": candidate.pdf_page_start,
                    "pdf_page_end": candidate.pdf_page_end,
                    "excerpt_text": candidate.excerpt_text,
                    "excerpt_hash": excerpt_hash,
                    "chunking_version": CHUNKING_VERSION,
                    "corpus_version": manifest["corpus_version"],
                }
            try:
                chunks.append(ChunkRecord.model_validate(chunk).model_dump(mode="json"))
            except ValidationError as exc:
                defects.append({
                    "doc_id": document["doc_id"],
                    "pdf_page": candidate.pdf_page_start,
                    "defect": f"chunk_contract_validation_failed: {exc.errors(include_input=False)}",
                })
                continue
            counts[document["doc_id"]] += 1
    return chunks, {
        "per_doc_chunk_counts": counts,
        "defect_counts": dict(Counter(item["defect"] for item in defects)),
        "defects": defects,
        "approved_documents": sum(
            item["audit_status"] == "audited" and not item["quarantined"]
            for item in manifest["documents"]
        ),
    }


def write_extraction(manifest_path: Path, chunks_path: Path, report_path: Path) -> dict[str, Any]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    chunks, summary = extract_approved(manifest)
    chunks_path.parent.mkdir(parents=True, exist_ok=True)
    chunks_path.write_text(
        "".join(json.dumps(chunk, ensure_ascii=False) + "\n" for chunk in chunks),
        encoding="utf-8",
    )
    report = {
        "stage": "extraction_and_chunking",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "corpus_version": manifest["corpus_version"],
        "chunking_version": CHUNKING_VERSION,
        "max_retrievable_chunk_chars": MAX_RETRIEVABLE_CHUNK_CHARS,
        "source_manifest_hash": manifest["dataset_hash"],
        "chunk_count": len(chunks),
        "status": "blocked_no_audited_documents" if not summary["approved_documents"] else "complete_with_review_required",
        "extraction_assessed": bool(summary["approved_documents"]),
        "inventory_pages_without_text_layer": sum(
            item["page_count"] - item["text_pages"] for item in manifest["documents"]
        ),
        **summary,
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    markdown = [
        "# Extraction and Chunk Report",
        "",
        f"Status: `{report['status']}`",
        f"Audited non-quarantined documents: {summary['approved_documents']}",
        f"Retrievable chunks: {len(chunks)}",
        "",
        "## Per-document chunk counts",
        "",
        "| doc_id | chunks |",
        "| --- | ---: |",
    ]
    markdown.extend(f"| {doc_id} | {count} |" for doc_id, count in summary["per_doc_chunk_counts"].items())
    markdown.extend(["", "## Defects", ""])
    markdown.extend(f"- `{name}`: {count}" for name, count in summary["defect_counts"].items())
    if not summary["approved_documents"]:
        markdown.append("- Not assessed: no approved, non-quarantined documents were processed.")
    elif not summary["defect_counts"]:
        markdown.append("- None observed for processed, audited documents.")
    markdown.append("")
    report_path.with_suffix(".md").write_text("\n".join(markdown), encoding="utf-8")
    return report


def build_index(chunks_path: Path, index_path: Path, pointer_path: Path) -> dict[str, Any]:
    chunks = [
        json.loads(line)
        for line in chunks_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ] if chunks_path.exists() else []
    required = ("doc_id", "source_type", "section_path", "clause_id", "pdf_page_start", "pdf_page_end")
    for chunk in chunks:
        missing = [field for field in required if not chunk.get(field)]
        if missing:
            raise ValueError(f"{chunk.get('chunk_id', '<unknown>')} missing citation fields: {missing}")
    index_path.parent.mkdir(parents=True, exist_ok=True)
    if index_path.exists():
        index_path.unlink()
    conn = sqlite3.connect(index_path)
    try:
        conn.execute(
            "CREATE VIRTUAL TABLE chunks_fts USING fts5("
            "chunk_id UNINDEXED, doc_id UNINDEXED, source_type UNINDEXED, "
            "section_path UNINDEXED, clause_id UNINDEXED, pdf_page_start UNINDEXED, "
            "pdf_page_end UNINDEXED, excerpt_text, tokenize='unicode61')"
        )
        conn.executemany(
            "INSERT INTO chunks_fts VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    chunk["chunk_id"],
                    chunk["doc_id"],
                    chunk["source_type"],
                    chunk["section_path"],
                    chunk["clause_id"],
                    str(chunk["pdf_page_start"]),
                    str(chunk["pdf_page_end"]),
                    chunk["excerpt_text"],
                )
                for chunk in chunks
            ],
        )
        conn.commit()
        conn.execute("INSERT INTO chunks_fts(chunks_fts) VALUES ('integrity-check')")
        integrity = "pass"
    finally:
        conn.close()
    pointer = {
        "profile": "local_cpu",
        "status": "ready" if chunks else "blocked_no_audited_chunks",
        "corpus_version": "corpus-v1.0",
        "chunking_version": CHUNKING_VERSION,
        "embedding_revision": None,
        "lexical_configuration": "sqlite_fts5:unicode61",
        "reranker_revision": None,
        "index_path": str(index_path.relative_to(ROOT)),
        "chunk_count": len(chunks),
        "integrity_check": integrity,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    pointer_path.parent.mkdir(parents=True, exist_ok=True)
    pointer_path.write_text(json.dumps(pointer, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return pointer


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["extract", "index"])
    parser.add_argument("--manifest", type=Path, default=ROOT / "reports" / "corpus" / "manifest.json")
    parser.add_argument("--chunks", type=Path, default=ROOT / "artifacts" / "corpus" / "chunks.jsonl")
    parser.add_argument("--index", type=Path, default=ROOT / "artifacts" / "indexes" / "local_cpu.sqlite")
    parser.add_argument("--pointer", type=Path, default=ROOT / "artifacts" / "indexes" / "current_local_cpu.json")
    parser.add_argument("--report", type=Path, default=ROOT / "reports" / "corpus" / "extraction.json")
    args = parser.parse_args()
    for field in ("manifest", "chunks", "index", "pointer", "report"):
        path = getattr(args, field)
        if not path.is_absolute():
            setattr(args, field, ROOT / path)
    if args.stage == "extract":
        result = write_extraction(args.manifest, args.chunks, args.report)
    else:
        result = build_index(args.chunks, args.index, args.pointer)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
