from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import pdfplumber
import pypdfium2
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
OPTIONS = {
    "pdfplumber_thin_border": {
        "library": "pdfplumber",
        "description": "Default text plus explicit line-based table detection",
        "settings": {"vertical_strategy": "lines", "horizontal_strategy": "lines"},
    },
    "pdfplumber_default": {
        "library": "pdfplumber",
        "description": "Default pdfplumber page text extraction",
        "settings": {},
    },
    "pypdf": {"library": "pypdf", "description": "Page text extraction", "settings": {}},
    "pypdfium2": {"library": "pypdfium2", "description": "Native PDFium text extraction", "settings": {}},
}


def version_and_license(package: str) -> dict[str, str | None]:
    dist = importlib.metadata.distribution(package)
    metadata = dist.metadata
    classifiers = [
        value.removeprefix("License :: ")
        for value in metadata.get_all("Classifier", [])
        if value.startswith("License :: ")
    ]
    return {
        "version": dist.version,
        "license_metadata": metadata.get("License-Expression") or metadata.get("License"),
        "license_classifiers": classifiers,
        "license_source": "installed distribution metadata; primary-source verification remains an owner review item",
    }


def run_pdfplumber(path: Path, thin_border: bool) -> dict[str, Any]:
    total_chars = 0
    nonempty_pages = 0
    table_count = 0
    cell_count = 0
    errors = []
    with pdfplumber.open(path) as pdf:
        page_count = len(pdf.pages)
        for page_number, page in enumerate(pdf.pages, start=1):
            try:
                text = page.extract_text() or ""
                total_chars += len(text)
                nonempty_pages += bool(text.strip())
                if thin_border:
                    tables = page.find_tables(
                        table_settings={
                            "vertical_strategy": "lines",
                            "horizontal_strategy": "lines",
                        }
                    )
                    table_count += len(tables)
                    cell_count += sum(
                        1
                        for table in tables
                        for row in (table.extract() or [])
                        for cell in row
                        if cell is not None and str(cell).strip()
                    )
            except Exception as exc:
                errors.append({"pdf_page": page_number, "error": f"{type(exc).__name__}: {exc}"[:300]})
    return {"page_count": page_count, "nonempty_pages": nonempty_pages, "extracted_characters": total_chars, "table_count": table_count, "table_cells": cell_count, "errors": errors}


def run_pypdf(path: Path) -> dict[str, Any]:
    reader = PdfReader(str(path), strict=False)
    total_chars = 0
    nonempty_pages = 0
    errors = []
    for page_number, page in enumerate(reader.pages, start=1):
        try:
            text = page.extract_text() or ""
            total_chars += len(text)
            nonempty_pages += bool(text.strip())
        except Exception as exc:
            errors.append({"pdf_page": page_number, "error": f"{type(exc).__name__}: {exc}"[:300]})
    return {"page_count": len(reader.pages), "nonempty_pages": nonempty_pages, "extracted_characters": total_chars, "table_count": None, "table_cells": None, "errors": errors}


def run_pdfium(path: Path) -> dict[str, Any]:
    document = pypdfium2.PdfDocument(str(path))
    page_count = len(document)
    total_chars = 0
    nonempty_pages = 0
    errors = []
    try:
        for page_number in range(page_count):
            page = document[page_number]
            text_page = None
            try:
                text_page = page.get_textpage()
                text = text_page.get_text_range(index=0, count=-1) or ""
                total_chars += len(text)
                nonempty_pages += bool(text.strip())
            except Exception as exc:
                errors.append({"pdf_page": page_number + 1, "error": f"{type(exc).__name__}: {exc}"[:300]})
            finally:
                if text_page is not None:
                    text_page.close()
                page.close()
    finally:
        document.close()
    return {"page_count": page_count, "nonempty_pages": nonempty_pages, "extracted_characters": total_chars, "table_count": None, "table_cells": None, "errors": errors}


RUNNERS: dict[str, Callable[[Path], dict[str, Any]]] = {
    "pdfplumber_thin_border": lambda path: run_pdfplumber(path, thin_border=True),
    "pdfplumber_default": lambda path: run_pdfplumber(path, thin_border=False),
    "pypdf": run_pypdf,
    "pypdfium2": run_pdfium,
}


def sha256_json(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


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
    torture_docs = [by_id[doc_id] for doc_id in preferred if doc_id in by_id]
    if len(torture_docs) < len(preferred):
        used = {item["doc_id"] for item in torture_docs}
        torture_docs.extend(item for item in candidates if item["doc_id"] not in used and len(torture_docs) < 3)
    metrics: dict[str, Any] = {}
    empirical_failures = []
    for option in OPTIONS:
        rows = []
        for document in torture_docs:
            path = ROOT / "data" / "raw" / ("irdai" if document["source_type"] == "regulatory" else "hdfc-ergo") / document["filename"]
            started = time.perf_counter()
            try:
                result = RUNNERS[option](path)
                result["elapsed_seconds"] = round(time.perf_counter() - started, 4)
                result["doc_id"] = document["doc_id"]
                rows.append(result)
                for error in result["errors"]:
                    empirical_failures.append({
                        "loader": option,
                        "doc_id": document["doc_id"],
                        "pdf_page": error["pdf_page"],
                        "error": error["error"],
                        "before_snippet": "",
                        "after_snippet": "",
                        "note": "No excerpt was synthesized; owner review is required before empirical rejection.",
                    })
            except Exception as exc:
                empirical_failures.append({
                    "loader": option,
                    "doc_id": document["doc_id"],
                    "pdf_page": None,
                    "error": f"{type(exc).__name__}: {exc}"[:300],
                    "before_snippet": "",
                    "after_snippet": "",
                    "note": "Loader-level failure; no page-level snippets available.",
                })
        expected_pages = sum(item["page_count"] for item in torture_docs)
        processed_pages = sum(row["page_count"] for row in rows)
        page_errors = sum(len(row["errors"]) for row in rows)
        metrics[option] = {"candidate": OPTIONS[option], "package": version_and_license(OPTIONS[option]["library"]), "documents": rows}
        metrics[option]["gates"] = {
            "expected_page_count": expected_pages,
            "processed_page_count": processed_pages,
            "complete_page_processing": processed_pages == expected_pages,
            "page_error_count": page_errors,
            "zero_page_errors": page_errors == 0,
            "table_detection": (
                "observed"
                if sum(row["table_count"] or 0 for row in rows) > 0
                else "not provided by this loader configuration"
            ),
            "content_fidelity": "owner page review required",
        }
    sample_identity = [{"doc_id": item["doc_id"], "sha256": item["sha256"], "page_count": item["page_count"]} for item in torture_docs]
    config = {"torture_set": sample_identity, "options": OPTIONS, "runs": 1}
    thin_border = metrics.get("pdfplumber_thin_border", {}).get("documents", [])
    default = metrics.get("pdfplumber_default", {}).get("documents", [])
    thin_tables = sum(row["table_count"] or 0 for row in thin_border)
    default_tables = sum(row["table_count"] or 0 for row in default)
    provisional_winner = (
        "pdfplumber_thin_border"
        if thin_tables > default_tables and not empirical_failures
        else None
    )
    return {
        "adr": "ADR-02",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "incomplete_no_torture_set" if not torture_docs else "measured_owner_quality_review_required",
        "provisional_winner": provisional_winner,
        "decision_reason": (
            f"Thin-border table strategy exposed {thin_tables} tables versus {default_tables} "
            "with pdfplumber default and had no page extraction errors. Table correctness is not owner-validated."
            if provisional_winner
            else "No human quality labels are available; character and table counts alone do not establish extraction correctness."
        ),
        "environment": {
            "platform": platform.platform(),
            "python": sys.version,
            "offline": {"HF_HUB_OFFLINE": os.getenv("HF_HUB_OFFLINE"), "TRANSFORMERS_OFFLINE": os.getenv("TRANSFORMERS_OFFLINE")},
            "command": "uv run --frozen --python 3.12 python scripts/loader_spike.py",
        },
        "dataset_hash": manifest["dataset_hash"],
        "torture_set": sample_identity,
        "config_hash": sha256_json(config),
        "options_matrix": metrics,
        "failures": empirical_failures,
        "limitations": [
            "Torture set is selected mechanically from 18-24 page PDFs; page-level layout hazards are not owner-labelled.",
            "Package licence values come from installed distribution metadata and require primary-source verification.",
            "The provisional winner is based on table extraction coverage and lack of observed page errors, not audited content fidelity.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, default=ROOT / "reports" / "corpus" / "manifest.json")
    parser.add_argument("--json", type=Path, default=ROOT / "reports" / "spikes" / "adr-02" / "run1.json")
    args = parser.parse_args()
    manifest_path = args.manifest if args.manifest.is_absolute() else ROOT / args.manifest
    output = args.json if args.json.is_absolute() else ROOT / args.json
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    report = execute(manifest)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    summary = [
        "# ADR-02 Run 1 Loader Spike",
        "",
        f"Status: `{report['status']}`",
        "",
        f"- Dataset SHA-256: `{report['dataset_hash']}`",
        f"- Torture set: {len(report['torture_set'])} document(s), 18-24 pages each",
        f"- Provisional winner: {report['provisional_winner'] or 'not selected; page-quality review required'}",
        f"- Config SHA-256: `{report['config_hash']}`",
        "",
        "## Options matrix",
        "",
        "| Candidate | Version | Licence metadata | Documents | Extracted chars | Elapsed seconds | Tables / cells | Errors |",
        "| --- | --- | --- | ---: | ---: | ---: | --- | ---: |",
    ]
    for name, result in report["options_matrix"].items():
        docs = result["documents"]
        chars = sum(row["extracted_characters"] for row in docs)
        elapsed = sum(row["elapsed_seconds"] for row in docs)
        tables = sum(row["table_count"] or 0 for row in docs)
        cells = sum(row["table_cells"] or 0 for row in docs)
        errors = sum(len(row["errors"]) for row in docs)
        summary.append(f"| {name} | {result['package']['version']} | {result['package']['license_metadata']} | {len(docs)} | {chars} | {elapsed:.3f} | {tables} / {cells} | {errors} |")
    summary.extend(["", "## Caveats", ""] + [f"- {limitation}" for limitation in report["limitations"]])
    summary.append("")
    output.with_suffix(".md").write_text("\n".join(summary), encoding="utf-8")
    print(json.dumps({"status": report["status"], "torture_set": report["torture_set"], "winner": report["provisional_winner"], "failure_count": len(report["failures"])}, ensure_ascii=False))
    return 0 if report["status"] != "incomplete_no_torture_set" else 1


if __name__ == "__main__":
    raise SystemExit(main())
