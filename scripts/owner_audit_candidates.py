from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pypdf import PdfReader
from pypdf.errors import PdfReadError

ROOT = Path(__file__).resolve().parents[1]
UIN_PATTERN = re.compile(
    r"\b[A-Z0-9]{3,}(?:LIP|GIP|IP|GP)\d{3,}[A-Z0-9/-]*\b",
    re.IGNORECASE,
)
UIN_PATTERN_VERSION = "hdfc-ip-gp-digits-v2"
LABELED_UIN_PATTERN = re.compile(
    r"\bU\.?\s*I\.?\s*N\.?\s*(?:NO\.?|NUMBER)?\s*[:#-]?\s*"
    r"([A-Z0-9][A-Z0-9/-]{5,})",
    re.IGNORECASE,
)
VERSION_PATTERN = re.compile(
    r"\b(?:wording\s+)?(?:version|ver\.?|v)\s*[:#-]?\s*"
    r"([A-Z0-9][A-Z0-9./_-]{0,20})",
    re.IGNORECASE,
)
PERIOD_PATTERN = re.compile(
    r"\b(?:effective|valid|applicable)\s+(?:from|w\.?e\.?f\.?|with effect from)"
    r"\s*[:#-]?\s*([A-Z0-9][A-Z0-9 ,./-]{2,36})",
    re.IGNORECASE,
)
DATE_PATTERN = re.compile(
    r"\b(?:\d{1,2}[-/ ](?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)"
    r"[a-z]*[-/ ,]*\d{2,4}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b",
    re.IGNORECASE,
)
CONTACT_PATTERN = re.compile(
    r"(?:@|\b(?:phone|mobile|helpline|toll[\s-]*free|email|address|website|"
    r"customer care|registered office)\b|\d{6,})",
    re.IGNORECASE,
)


def _read_pages(path: Path) -> tuple[list[str], list[int], list[int], list[str]]:
    reader = PdfReader(str(path), strict=False)
    page_count = len(reader.pages)
    selected_pages = set(range(min(3, page_count)))
    if page_count:
        selected_pages.add(page_count - 1)
    selected_text: list[str] = []
    scanned: list[int] = []
    blank: list[int] = []
    errors: list[str] = []
    for index, page in enumerate(reader.pages):
        try:
            text = page.extract_text() or ""
        except (PdfReadError, OSError, ValueError, TypeError, KeyError) as exc:
            text = ""
            errors.append(f"page {index + 1}: {type(exc).__name__}")
        if not text.strip():
            blank.append(index + 1)
        if index in selected_pages:
            selected_text.append(text)
            scanned.append(index + 1)
        else:
            lines = text.splitlines()
            selected_text.extend(lines[-8:])
            if lines:
                scanned.append(index + 1)
    return selected_text, scanned, blank, errors


def _clean_candidate_line(line: str) -> str | None:
    value = " ".join(line.split()).strip(" |:-")
    if len(value) < 4 or len(value) > 120 or CONTACT_PATTERN.search(value):
        return None
    if not re.search(r"[A-Za-z]", value):
        return None
    if re.fullmatch(r"[\W_]+", value):
        return None
    return value


def _candidate_product(filename: str, text: str) -> str:
    lines = [_clean_candidate_line(line) for line in text.splitlines()]
    ranked: list[tuple[int, str]] = []
    for index, line in enumerate(lines):
        if not line:
            continue
        lowered = line.casefold()
        if any(term in lowered for term in ("hdfc ergo", "policy wording", "health insurance")):
            score = 0
            score += 4 if "hdfc ergo" in lowered else 0
            score += 2 if "health insurance" in lowered else 0
            score += 2 if "policy wording" in lowered or "policy wordings" in lowered else 0
            score += max(0, 3 - index)
            ranked.append((score, line))
    if ranked:
        return max(ranked, key=lambda item: item[0])[1]
    return Path(filename).stem


def _candidate_uins(text: str) -> list[str]:
    candidates: list[str] = []
    for match in LABELED_UIN_PATTERN.finditer(text):
        value = match.group(1).upper().rstrip(".,;:)")
        if UIN_PATTERN.fullmatch(value):
            candidates.append(value)
    candidates.extend(match.group(0).upper() for match in UIN_PATTERN.finditer(text))
    return sorted(set(candidates))


def _scope(uins: list[str]) -> str:
    retail = any(re.search(r"(?:LIP|GIP|IP)", value) for value in uins)
    group = any("GP" in value for value in uins)
    if retail and group:
        return "both"
    if retail:
        return "retail_ip"
    if group:
        return "group_gp"
    return "none_or_unknown"


def _version_and_period(text: str) -> tuple[str | None, str | None]:
    version_match = VERSION_PATTERN.search(text)
    period_match = PERIOD_PATTERN.search(text)
    version = version_match.group(1).strip(" .,:;") if version_match else None
    period = " ".join(period_match.group(1).split()).strip(" .,:;") if period_match else None
    if not period:
        dates = DATE_PATTERN.findall(text)
        if len(dates) >= 2:
            period = f"{dates[0]} to {dates[1]}"
        elif dates:
            period = dates[0]
    return version, period


def _proposed_role_and_lob(filename: str, source_type: str, text: str) -> tuple[str | None, str, list[str]]:
    if source_type == "regulatory":
        return None, "unknown", ["regulatory_lob_and_authority_require_owner_review"]
    lowered = f"{filename} {text}".casefold()
    if any(token in lowered for token in ("group policy", "group health", "gmc", "group mediclaim")):
        role = "group_policy"
    elif any(token in lowered for token in ("add-on", "addon", "rider", "endorsement", "addendum")):
        role = "standalone_rider_addon" if any(token in lowered for token in ("rider", "add-on", "addon")) else "insurer_addendum"
    elif any(token in lowered for token in ("personal accident", "home insurance", "burglary", "cyber")):
        role = "non_health_out_of_scope"
    else:
        role = "base_retail_health"
    lob = "health"
    if any(token in lowered for token in ("personal accident", "home insurance", "burglary", "cyber")):
        lob = "general"
    return role, lob, ["filename_and_front_matter_heuristic_only"]


def build_candidate(manifest_doc: dict[str, Any], corpus_root: Path) -> dict[str, Any]:
    source_folder = "irdai" if manifest_doc["source_type"] == "regulatory" else "hdfc-ergo"
    pdf_path = corpus_root / source_folder / manifest_doc["filename"]
    text_parts, scanned_pages, blank_pages, errors = _read_pages(pdf_path)
    text = "\n".join(text_parts)
    uins = _candidate_uins(text)
    version, period = _version_and_period(text)
    role, lob, notes = _proposed_role_and_lob(manifest_doc["filename"], manifest_doc["source_type"], text)
    if errors:
        notes.append(f"page_text_errors:{len(errors)}")
    return {
        "doc_id": manifest_doc["doc_id"],
        "source_type": manifest_doc["source_type"],
        "filename": manifest_doc["filename"],
        "sha256": manifest_doc["sha256"],
        "candidate_product": _candidate_product(manifest_doc["filename"], text),
        "candidate_uins": uins,
        "candidate_duplicate_uins": [],
        "candidate_uin_scope": _scope(uins),
        "candidate_wording_version": version,
        "candidate_effective_period": period,
        "proposed_document_role": role,
        "proposed_lob": lob,
        "blank_page_numbers": blank_pages,
        "evidence_pages_scanned": scanned_pages,
        "candidate_notes": notes,
        "owner_reviewed": False,
        "owner_confirmed_doc_id": None,
        "owner_confirmed_product": None,
        "owner_confirmed_uin": None,
        "owner_confirmed_wording_version": None,
        "owner_confirmed_effective_period": None,
        "owner_confirmed_document_role": None,
        "owner_confirmed_line_of_business": None,
        "owner_confirmed_policy_type_scope": None,
        "owner_confirmed_lob_applicability": None,
        "owner_confirmed_authority_tier": None,
        "owner_confirmed_mandatory_language": None,
        "owner_confirmed_audit_status": None,
        "owner_confirmed_quarantined": None,
    }


def duplicate_uin_groups(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_uin: dict[str, list[str]] = defaultdict(list)
    for row in rows:
        for uin in row["candidate_uins"]:
            by_uin[uin.upper()].append(row["doc_id"])
    return [
        {"uin": uin, "doc_ids": sorted(set(doc_ids))}
        for uin, doc_ids in sorted(by_uin.items())
        if len(set(doc_ids)) > 1
    ]


def refresh_candidate_uins(
    report: dict[str, Any],
    manifest: dict[str, Any],
) -> dict[str, Any]:
    if report.get("source_manifest_hash") != manifest.get("dataset_hash"):
        raise ValueError("Existing candidate report belongs to a different source manifest.")
    manifest_by_id = {document["doc_id"]: document for document in manifest.get("documents", [])}
    rows = report.get("rows", [])
    if len(rows) != len(manifest_by_id):
        raise ValueError("Existing candidate report does not cover the current manifest.")
    seen: set[str] = set()
    refreshed_rows = []
    for existing in rows:
        doc_id = existing.get("doc_id")
        document = manifest_by_id.get(doc_id)
        if document is None or doc_id in seen:
            raise ValueError("Existing candidate report has missing or duplicate document identities.")
        if existing.get("sha256") != document.get("sha256"):
            raise ValueError(f"{doc_id}: source SHA-256 changed since candidate extraction.")
        seen.add(doc_id)
        row = dict(existing)
        row["candidate_uins"] = [
            uin for uin in row.get("candidate_uins", []) if UIN_PATTERN.fullmatch(uin)
        ]
        row["candidate_uin_scope"] = _scope(row["candidate_uins"])
        row["candidate_duplicate_uins"] = []
        row["candidate_notes"] = list(row.get("candidate_notes", []))
        row["candidate_notes"].append(f"uin_pattern_refreshed:{UIN_PATTERN_VERSION}")
        refreshed_rows.append(row)
    if seen != set(manifest_by_id):
        raise ValueError("Existing candidate report does not match all manifest doc_id values.")
    duplicate_groups = duplicate_uin_groups(refreshed_rows)
    duplicate_uins_by_doc: dict[str, list[str]] = defaultdict(list)
    for group in duplicate_groups:
        for doc_id in group["doc_ids"]:
            duplicate_uins_by_doc[doc_id].append(group["uin"])
    for row in refreshed_rows:
        row["candidate_duplicate_uins"] = sorted(duplicate_uins_by_doc[row["doc_id"]])
    refreshed = dict(report)
    refreshed["rows"] = refreshed_rows
    refreshed["candidate_duplicate_uin_groups"] = duplicate_groups
    refreshed["uin_pattern_version"] = UIN_PATTERN_VERSION
    refreshed["generated_at"] = datetime.now(timezone.utc).isoformat()
    return refreshed


def write_owner_sheet_files(report: dict[str, Any], json_path: Path, csv_path: Path) -> None:
    rows = report["rows"]
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    fieldnames = list(rows[0]) if rows else []
    with csv_path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    key: json.dumps(value, ensure_ascii=False) if isinstance(value, (list, dict)) else (
                        "" if value is None else ("YES" if value is True else "NO" if value is False else str(value))
                    )
                    for key, value in row.items()
                }
            )


def write_owner_sheet(manifest_path: Path, corpus_root: Path, json_path: Path, csv_path: Path) -> dict[str, Any]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    documents = manifest["documents"]
    rows = []
    for index, document in enumerate(documents, start=1):
        print(f"Scanning candidate {index}/{len(documents)}", file=sys.stderr, flush=True)
        try:
            rows.append(build_candidate(document, corpus_root))
        except (PdfReadError, OSError, ValueError, TypeError, KeyError) as exc:
            rows.append(
                {
                    "doc_id": document["doc_id"],
                    "source_type": document["source_type"],
                    "filename": document["filename"],
                    "sha256": document["sha256"],
                    "candidate_product": Path(document["filename"]).stem,
                    "candidate_uins": [],
                    "candidate_duplicate_uins": [],
                    "candidate_uin_scope": "none_or_unknown",
                    "candidate_wording_version": None,
                    "candidate_effective_period": None,
                    "proposed_document_role": None,
                    "proposed_lob": "unknown",
                    "blank_page_numbers": [],
                    "evidence_pages_scanned": [],
                    "candidate_notes": [f"document_read_error:{type(exc).__name__}"],
                    "owner_reviewed": False,
                    "owner_confirmed_doc_id": None,
                    "owner_confirmed_product": None,
                    "owner_confirmed_uin": None,
                    "owner_confirmed_wording_version": None,
                    "owner_confirmed_effective_period": None,
                    "owner_confirmed_document_role": None,
                    "owner_confirmed_line_of_business": None,
                    "owner_confirmed_policy_type_scope": None,
                    "owner_confirmed_lob_applicability": None,
                    "owner_confirmed_authority_tier": None,
                    "owner_confirmed_mandatory_language": None,
                    "owner_confirmed_audit_status": None,
                    "owner_confirmed_quarantined": None,
                }
            )
    duplicate_groups = duplicate_uin_groups(rows)
    doc_duplicate_groups: dict[str, list[str]] = defaultdict(list)
    for group in duplicate_groups:
        for doc_id in group["doc_ids"]:
            doc_duplicate_groups[doc_id].append(group["uin"])
    for row in rows:
        row["candidate_duplicate_uins"] = sorted(doc_duplicate_groups[row["doc_id"]])
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_manifest_hash": manifest["dataset_hash"],
        "candidate_only": True,
        "owner_approval_performed": False,
        "document_count": len(rows),
        "document_read_error_count": sum(
            any(note.startswith("document_read_error:") for note in row["candidate_notes"])
            for row in rows
        ),
        "uin_pattern_version": UIN_PATTERN_VERSION,
        "candidate_duplicate_uin_groups": duplicate_groups,
        "rows": rows,
        "notes": [
            "Candidate values are extracted from pages 1-3 and page footers plus page-level blank-text checks.",
            "Candidate role/LOB/UIN interpretations are not audited facts.",
            "All source manifest records remain pending and quarantined.",
        ],
    }
    write_owner_sheet_files(report, json_path, csv_path)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a read-only candidate metadata sheet for owner review.")
    parser.add_argument("--manifest", type=Path, default=ROOT / "reports" / "corpus" / "manifest.json")
    parser.add_argument("--corpus", type=Path, default=ROOT / "data" / "raw")
    parser.add_argument("--json", type=Path, default=ROOT / "reports" / "corpus" / "owner_audit_sheet.json")
    parser.add_argument("--csv", type=Path, default=ROOT / "reports" / "corpus" / "owner_audit_sheet.csv")
    parser.add_argument(
        "--refresh-existing",
        action="store_true",
        help="Revalidate cached candidate UIN matches without reading the PDFs again.",
    )
    args = parser.parse_args()
    for name in ("manifest", "corpus", "json", "csv"):
        path = getattr(args, name)
        if not path.is_absolute():
            setattr(args, name, ROOT / path)
    if args.refresh_existing:
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        existing_report = json.loads(args.json.read_text(encoding="utf-8"))
        result = refresh_candidate_uins(existing_report, manifest)
        write_owner_sheet_files(result, args.json, args.csv)
    else:
        result = write_owner_sheet(args.manifest, args.corpus, args.json, args.csv)
    print(json.dumps({key: value for key, value in result.items() if key != "rows"}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
