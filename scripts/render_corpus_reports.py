from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]


def build_quarantine_report(manifest: dict[str, Any]) -> dict[str, Any]:
    documents = manifest["documents"]
    hint_counts = Counter(
        hint
        for document in documents
        for hint in document.get("review_hints", [])
    )
    zero_text = [
        {
            "doc_id": document["doc_id"],
            "zero_text_pages": document["page_count"] - document["text_pages"],
            "page_count": document["page_count"],
        }
        for document in documents
        if document["text_pages"] < document["page_count"]
    ]
    return {
        "corpus_version": manifest["corpus_version"],
        "dataset_hash": manifest["dataset_hash"],
        "counts": {
            "documents_with_zero_text_pages": len(zero_text),
            "pages_without_text_layer": sum(item["zero_text_pages"] for item in zero_text),
            "fully_textless_documents": sum(document["text_layer_density"] == 0 for document in documents),
            "duplicate_sha256_groups": len(manifest["duplicate_groups"]),
            "possible_non_health": hint_counts["possible_non_health"],
            "possible_group_policy": hint_counts["possible_group_policy"],
            "possible_rider_or_addendum": hint_counts["possible_rider_or_addendum"],
            "possible_non_policy_or_out_of_scope": hint_counts["possible_non_policy_or_out_of_scope"],
            "owner_audit_pending": sum(document["audit_status"] == "pending" for document in documents),
            "quarantined_pending_owner_audit": sum(document["quarantined"] for document in documents),
        },
        "duplicate_groups": manifest["duplicate_groups"],
        "zero_text_page_candidates": zero_text,
        "documents": [
            {
                "doc_id": document["doc_id"],
                "filename": document["filename"],
                "source_type": document["source_type"],
                "audit_status": document["audit_status"],
                "quarantined": document["quarantined"],
                "quarantine_reasons": document["quarantine_reasons"],
                "review_hints": document["review_hints"],
                "text_layer_density": document["text_layer_density"],
            }
            for document in documents
        ],
        "text_layer_note": "A page with no extracted text is a scan candidate, not confirmed scanned content; no OCR was run.",
        "classification_note": (
            "All role and scope categories are filename-derived review hints only. "
            "No owner audit was performed; all documents remain pending and quarantined."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, default=ROOT / "reports" / "corpus" / "manifest.json")
    parser.add_argument("--json", type=Path, default=ROOT / "reports" / "corpus" / "quarantine_report.json")
    args = parser.parse_args()
    manifest_path = args.manifest if args.manifest.is_absolute() else ROOT / args.manifest
    output = args.json if args.json.is_absolute() else ROOT / args.json
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    report = build_quarantine_report(manifest)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = [
        "# Corpus Quarantine Report",
        "",
        f"Corpus version: `{report['corpus_version']}`",
        f"Dataset SHA-256: `{report['dataset_hash']}`",
        "",
        "| Category | Count |",
        "| --- | ---: |",
    ]
    lines.extend(f"| {category} | {count} |" for category, count in report["counts"].items())
    lines.extend([
        "",
        "## Text-layer gaps",
        "",
        report["text_layer_note"],
        "",
        "| doc_id | pages without text | total pages |",
        "| --- | ---: | ---: |",
    ])
    lines.extend(
        f"| {item['doc_id']} | {item['zero_text_pages']} | {item['page_count']} |"
        for item in report["zero_text_page_candidates"]
    )
    if not report["zero_text_page_candidates"]:
        lines.append("| None detected | 0 | - |")
    lines.extend(["", "## Quarantine status", "", report["classification_note"], "", "| doc_id | source | density | review hints |", "| --- | --- | ---: | --- |"])
    lines.extend(
        f"| {document['doc_id']} | {document['source_type']} | {document['text_layer_density']} | {', '.join(document['review_hints'])} |"
        for document in report["documents"]
    )
    lines.append("")
    output.with_suffix(".md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps(report["counts"], ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
