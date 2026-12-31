from __future__ import annotations

import argparse
import hashlib
import json
import re
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
CORPUS_VERSION = "corpus-v1.0"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def doc_id_for(source_type: str, filename: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", Path(filename).stem.lower()).strip("-")
    return f"{source_type}:{slug}"


def review_hints(path: Path, source_type: str) -> list[str]:
    name = path.stem.lower()
    hints = []
    if source_type == "regulatory":
        hints.append("regulatory_scope_review")
        if "protection" in name and "policyholder" in name:
            hints.append("scanned_or_text_layer_review_required")
        return hints
    if any(token in name for token in ("group", "ghi", "gmc")):
        hints.append("possible_group_policy")
    if any(token in name for token in ("rider", "add-on", "addon", "add-on", "addendum", "endorsement")):
        hints.append("possible_rider_or_addendum")
    if any(token in name for token in ("accident", "home-", "home_", "burglary", "cyber", "credit-assure")):
        hints.append("possible_non_health")
    if "withdrawn" in name or "claimform" in name or "excluded-hospital" in name:
        hints.append("possible_non_policy_or_out_of_scope")
    return hints or ["policy_scope_and_identity_review"]


def inventory(corpus: Path) -> dict[str, Any]:
    docs = []
    digest_paths: dict[str, list[str]] = defaultdict(list)
    errors = []
    for folder, source_type in (("hdfc-ergo", "policy"), ("irdai", "regulatory")):
        for path in sorted((corpus / folder).glob("*.pdf"), key=lambda item: item.name.casefold()):
            start = time.perf_counter()
            digest = sha256_file(path)
            page_count = 0
            text_pages = 0
            text_chars = 0
            read_error = None
            try:
                reader = PdfReader(str(path), strict=False)
                page_count = len(reader.pages)
                for page_number, page in enumerate(reader.pages, start=1):
                    try:
                        text = page.extract_text() or ""
                        if text.strip():
                            text_pages += 1
                            text_chars += len(text)
                    except Exception as exc:
                        errors.append({"filename": path.name, "pdf_page": page_number, "error": f"{type(exc).__name__}: {exc}"[:300]})
            except Exception as exc:
                read_error = f"{type(exc).__name__}: {exc}"[:300]
                errors.append({"filename": path.name, "pdf_page": None, "error": read_error})
            doc_id = doc_id_for(source_type, path.name)
            digest_paths[digest].append(doc_id)
            density = (text_pages / page_count) if page_count else 0.0
            docs.append(
                {
                    "doc_id": doc_id,
                    "source_type": source_type,
                    "filename": path.name,
                    "sha256": digest,
                    "page_count": page_count,
                    "text_pages": text_pages,
                    "text_chars": text_chars,
                    "text_layer_density": round(density, 6),
                    "audit_status": "pending",
                    "quarantined": True,
                    "quarantine_reasons": ["owner_audit_pending"],
                    "review_hints": review_hints(path, source_type),
                    "read_error": read_error,
                    "inventory_seconds": round(time.perf_counter() - start, 3),
                    "corpus_version": CORPUS_VERSION,
                }
            )
    duplicate_groups = [
        {"sha256": digest, "doc_ids": doc_ids}
        for digest, doc_ids in digest_paths.items()
        if len(doc_ids) > 1
    ]
    for group in duplicate_groups:
        for doc in docs:
            if doc["doc_id"] in group["doc_ids"]:
                doc["quarantine_reasons"].append("duplicate_sha256_review")
                doc["review_hints"].append("byte_identical_duplicate")
    dataset_hash = hashlib.sha256(
        "\n".join(f"{d['doc_id']}:{d['sha256']}:{d['page_count']}" for d in docs).encode("utf-8")
    ).hexdigest()
    hdfc_count = sum(doc["source_type"] == "policy" for doc in docs)
    regulatory_count = sum(doc["source_type"] == "regulatory" for doc in docs)
    return {
        "corpus_version": CORPUS_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "corpus_root": str(corpus),
        "counts": {"hdfc_ergo": hdfc_count, "irdai": regulatory_count, "total": len(docs)},
        "baseline_delta": {"original_baseline": 83, "run1_override": 98, "delta": 15},
        "dataset_hash": dataset_hash,
        "documents": docs,
        "duplicate_groups": duplicate_groups,
        "inventory_errors": errors,
        "audit_note": "Filename signals are review hints only. Every record remains pending and quarantined until owner audit.",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--corpus", type=Path, default=ROOT / "data" / "raw")
    parser.add_argument("--output", type=Path, default=ROOT / "reports" / "corpus" / "manifest.json")
    args = parser.parse_args()
    corpus = args.corpus if args.corpus.is_absolute() else ROOT / args.corpus
    output = args.output if args.output.is_absolute() else ROOT / args.output
    result = inventory(corpus)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"counts": result["counts"], "dataset_hash": result["dataset_hash"], "errors": len(result["inventory_errors"])}, indent=2))
    return 0 if not result["inventory_errors"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
