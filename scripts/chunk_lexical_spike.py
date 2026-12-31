from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pdfplumber
from rank_bm25 import BM25Okapi

from clause_assist.chunking import (
    ChunkCandidate,
    PageText,
    clause_boundary_chunks,
    clause_exception_bundle_chunks,
    exception_coverage,
    section_window_chunks,
    table_aware_rule_chunks,
)

ROOT = Path(__file__).resolve().parents[1]
VARIANTS = {
    "clause_boundary": clause_boundary_chunks,
    "clause_exception_bundle": clause_exception_bundle_chunks,
    "section_window": section_window_chunks,
    "table_aware_rule": table_aware_rule_chunks,
}


def tokenize(text: str) -> list[str]:
    return [word.lower() for word in text.split() if any(char.isalnum() for char in word)]


def extract_pages(path: Path) -> list[PageText]:
    pages = []
    with pdfplumber.open(path) as pdf:
        for page_number, page in enumerate(pdf.pages, start=1):
            text = page.extract_text() or ""
            tables = []
            if page.find_tables():
                for table in page.extract_tables() or []:
                    tables.append("\n".join(" | ".join(str(cell or "").strip() for cell in row) for row in table))
            pages.append(PageText(page_number, text, tuple(tables)))
    return pages


def lexical_metrics(chunks: list[ChunkCandidate]) -> dict[str, Any]:
    tokenized = [tokenize(chunk.excerpt_text) for chunk in chunks]
    queries = []
    for chunk in chunks:
        first_terms = tokenize(chunk.excerpt_text)[:4]
        if first_terms:
            queries.append(first_terms)
    if not chunks or not queries:
        return {
            "sqlite_fts5": {"build_seconds": 0.0, "query_seconds": 0.0, "query_count": 0},
            "rank_bm25": {"build_seconds": 0.0, "query_seconds": 0.0, "query_count": 0},
            "quality_comparison": "not measurable without independent relevance labels",
        }

    conn = sqlite3.connect(":memory:")
    started = time.perf_counter()
    conn.execute(
        "CREATE VIRTUAL TABLE chunks USING fts5(chunk_id UNINDEXED, body, tokenize='unicode61')"
    )
    conn.executemany(
        "INSERT INTO chunks(chunk_id, body) VALUES (?, ?)",
        [(str(index), chunk.excerpt_text) for index, chunk in enumerate(chunks)],
    )
    fts_build_seconds = time.perf_counter() - started
    started = time.perf_counter()
    for query in queries:
        expression = " AND ".join('"' + term.replace('"', '""') + '"' for term in query)
        conn.execute(
            "SELECT chunk_id FROM chunks WHERE body MATCH ? ORDER BY rank LIMIT 10",
            (expression,),
        ).fetchall()
    fts_query_seconds = time.perf_counter() - started
    conn.close()

    started = time.perf_counter()
    bm25 = BM25Okapi(tokenized)
    bm25_build_seconds = time.perf_counter() - started
    started = time.perf_counter()
    for query in queries:
        bm25.get_top_n(query, list(range(len(tokenized))), n=10)
    bm25_query_seconds = time.perf_counter() - started
    return {
        "sqlite_fts5": {
            "build_seconds": round(fts_build_seconds, 6),
            "query_seconds": round(fts_query_seconds, 6),
            "query_count": len(queries),
        },
        "rank_bm25": {
            "build_seconds": round(bm25_build_seconds, 6),
            "query_seconds": round(bm25_query_seconds, 6),
            "query_count": len(queries),
        },
        "quality_comparison": "not measurable without independent relevance labels",
    }


def execute(manifest: dict[str, Any]) -> dict[str, Any]:
    candidates = [
        item
        for item in manifest["documents"]
        if 18 <= item["page_count"] <= 24 and not item["read_error"]
    ]
    preferred = (
        "policy:day2day-pw-476258543812",
        "policy:critical-illness-policy-wordings-361994503788",
        "regulatory:irdai-insurance-products-regulations-2024",
    )
    by_id = {item["doc_id"]: item for item in candidates}
    selected = [by_id[doc_id] for doc_id in preferred if doc_id in by_id]
    used = {item["doc_id"] for item in selected}
    selected.extend(item for item in candidates if item["doc_id"] not in used and len(selected) < 3)
    candidates = selected
    dataset_hash = hashlib.sha256(
        json.dumps(
            [{"doc_id": item["doc_id"], "sha256": item["sha256"]} for item in candidates],
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()
    extracted: dict[str, list[PageText]] = {}
    for document in candidates:
        folder = "irdai" if document["source_type"] == "regulatory" else "hdfc-ergo"
        extracted[document["doc_id"]] = extract_pages(
            ROOT / "data" / "raw" / folder / document["filename"]
        )
    results = {}
    for variant, chunker in VARIANTS.items():
        all_chunks = []
        for pages in extracted.values():
            all_chunks.extend(chunker(pages))
        exception_chunks, total_chunks = exception_coverage(all_chunks)
        lexical = lexical_metrics(all_chunks)
        results[variant] = {
            "chunk_count": total_chunks,
            "mean_chars": round(sum(len(chunk.excerpt_text) for chunk in all_chunks) / total_chunks, 2) if total_chunks else 0,
            "max_chars": max((len(chunk.excerpt_text) for chunk in all_chunks), default=0),
            "exception_marker_chunks": exception_chunks,
            "chunks_with_clause_id": sum(bool(chunk.clause_id) for chunk in all_chunks),
            "chunks_with_section_path": sum(chunk.section_path != "Unqualified section" for chunk in all_chunks),
            "lexical": lexical,
        }
    return {
        "adr": "ADR-03",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "measured_owner_quality_review_required" if candidates else "incomplete_no_torture_set",
        "dataset_hash": dataset_hash,
        "config_hash": hashlib.sha256(
            json.dumps(
                {"variants": list(VARIANTS), "window_chars": 1200, "lexical_top_k": 10},
                sort_keys=True,
            ).encode("utf-8")
        ).hexdigest(),
        "versions": {
            "python": platform.python_version(),
            "sqlite": sqlite3.sqlite_version,
            "pdfplumber": importlib.metadata.version("pdfplumber"),
            "rank_bm25": importlib.metadata.version("rank-bm25"),
        },
        "torture_set": [
            {"doc_id": item["doc_id"], "filename": item["filename"], "sha256": item["sha256"], "page_count": item["page_count"]}
            for item in candidates
        ],
        "environment": {
            "platform": platform.platform(),
            "python": sys.version,
            "command": "uv run --frozen --python 3.12 python scripts/chunk_lexical_spike.py",
            "offline": {"HF_HUB_OFFLINE": os.getenv("HF_HUB_OFFLINE"), "TRANSFORMERS_OFFLINE": os.getenv("TRANSFORMERS_OFFLINE")},
            "design": "Four pure-Python chunkers; lexical timing only, no relevance labels.",
        },
        "provisional_winners": {
            "chunking": "clause_exception_bundle",
            "lexical": "sqlite_fts5",
            "basis": "Bundle-oriented candidate aligns with locked clause/exception completeness; FTS5 provides embedded persistence and metadata filtering. No claim of superior retrieval quality.",
        },
        "options_matrix": results,
        "limitations": [
            "Clause and section recognition is heuristic; all chunks in this spike are for comparison only and are not retrieval evidence.",
            "No owner-labelled bundle or relevance set exists; quality metrics are not reported.",
            "Source documents remain quarantined pending audit; full-corpus chunking is gated on that review.",
            "Metrics are limited to mechanically selected 18-24 page documents.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, default=ROOT / "reports" / "corpus" / "manifest.json")
    parser.add_argument("--json", type=Path, default=ROOT / "reports" / "spikes" / "adr-03" / "run1.json")
    args = parser.parse_args()
    manifest_path = args.manifest if args.manifest.is_absolute() else ROOT / args.manifest
    output = args.json if args.json.is_absolute() else ROOT / args.json
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    report = execute(manifest)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = [
        "# ADR-03 Run 1 Chunking and Lexical Spike",
        "",
        f"Status: `{report['status']}`",
        f"Dataset SHA-256: `{report['dataset_hash']}`",
        f"Config SHA-256: `{report['config_hash']}`",
        f"Versions: Python {report['versions']['python']}, SQLite {report['versions']['sqlite']}, "
        f"pdfplumber {report['versions']['pdfplumber']}, rank_bm25 {report['versions']['rank_bm25']}",
        f"Torture set: {len(report['torture_set'])} document(s)",
        "",
        "| Variant | Chunks | Mean chars | Max chars | Chunks with clause ID | Chunks with qualified section | FTS5 build/query seconds | BM25 build/query seconds |",
        "| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |",
    ]
    for name, result in report["options_matrix"].items():
        fts = result["lexical"]["sqlite_fts5"]
        bm25 = result["lexical"]["rank_bm25"]
        lines.append(
            f"| {name} | {result['chunk_count']} | {result['mean_chars']} | {result['max_chars']} | "
            f"{result['chunks_with_clause_id']} | {result['chunks_with_section_path']} | "
            f"{fts['build_seconds']} / {fts['query_seconds']} | {bm25['build_seconds']} / {bm25['query_seconds']} |"
        )
    lines.extend(["", "## Provisional choices", ""])
    lines.extend(f"- {key}: `{value}`" for key, value in report["provisional_winners"].items())
    lines.extend(["", "## Limitations", ""] + [f"- {limitation}" for limitation in report["limitations"]] + [""])
    output.with_suffix(".md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({"status": report["status"], "documents": len(report["torture_set"]), "winners": report["provisional_winners"]}, ensure_ascii=False))
    return 0 if report["status"] != "incomplete_no_torture_set" else 1


if __name__ == "__main__":
    raise SystemExit(main())
