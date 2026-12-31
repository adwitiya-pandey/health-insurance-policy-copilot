from __future__ import annotations

import csv
import json
import re
import tempfile
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from clause_assist.contracts import OwnerAuditCandidate

OWNER_FIELDS = (
    "owner_confirmed_doc_id",
    "owner_confirmed_product",
    "owner_confirmed_uin",
    "owner_confirmed_wording_version",
    "owner_confirmed_effective_period",
    "owner_confirmed_document_role",
    "owner_confirmed_line_of_business",
    "owner_confirmed_policy_type_scope",
    "owner_confirmed_lob_applicability",
    "owner_confirmed_authority_tier",
    "owner_confirmed_mandatory_language",
    "owner_confirmed_audit_status",
    "owner_confirmed_quarantined",
)


def _csv_bool(value: str, *, optional: bool = False) -> bool | None:
    normalized = value.strip().casefold()
    if not normalized and optional:
        return None
    if normalized in {"yes", "true", "1"}:
        return True
    if normalized in {"no", "false", "0"}:
        return False
    raise ValueError(f"Expected YES/NO boolean, got {value!r}")


def parse_owner_candidate(row: dict[str, str]) -> OwnerAuditCandidate:
    parsed: dict[str, Any] = dict(row)
    for field in (
        "candidate_product",
        "candidate_wording_version",
        "candidate_effective_period",
        "proposed_document_role",
    ):
        value = row.get(field, "").strip()
        parsed[field] = value or None
    for field in ("candidate_uins", "candidate_duplicate_uins", "blank_page_numbers", "evidence_pages_scanned", "candidate_notes"):
        value = row.get(field, "").strip()
        parsed[field] = json.loads(value) if value else []
    parsed["owner_reviewed"] = _csv_bool(row.get("owner_reviewed", "NO"))
    for field in (
        "owner_confirmed_mandatory_language",
        "owner_confirmed_quarantined",
    ):
        parsed[field] = _csv_bool(row.get(field, ""), optional=True)
    for field in OWNER_FIELDS:
        if field not in ("owner_confirmed_mandatory_language", "owner_confirmed_quarantined"):
            parsed[field] = row.get(field, "").strip() or None
    return OwnerAuditCandidate.model_validate(parsed)


def validate_owner_decision(
    candidate: OwnerAuditCandidate,
    manifest_doc: dict[str, Any],
) -> dict[str, Any]:
    if not candidate.owner_reviewed:
        raise ValueError(f"{candidate.doc_id}: owner_reviewed must be YES")
    if candidate.owner_confirmed_doc_id != manifest_doc.get("doc_id"):
        raise ValueError(f"{candidate.doc_id}: owner_confirmed_doc_id must match the manifest doc_id")
    if candidate.sha256 != manifest_doc.get("sha256"):
        raise ValueError(f"{candidate.doc_id}: manifest SHA-256 changed since the sheet was generated")
    status = candidate.owner_confirmed_audit_status
    quarantined = candidate.owner_confirmed_quarantined
    if status is None or quarantined is None:
        raise ValueError(f"{candidate.doc_id}: explicit owner audit status and quarantine decision are required")
    if status == "rejected" and not quarantined:
        raise ValueError(f"{candidate.doc_id}: rejected documents must remain quarantined")
    if status == "pending" and not quarantined:
        raise ValueError(f"{candidate.doc_id}: pending documents must remain quarantined")
    if status == "audited" and not quarantined:
        if manifest_doc.get("source_type") == "policy":
            product = candidate.owner_confirmed_product
            uin = candidate.owner_confirmed_uin
            role = candidate.owner_confirmed_document_role
            line_of_business = candidate.owner_confirmed_line_of_business
            policy_scope = candidate.owner_confirmed_policy_type_scope
            required = (
                product,
                uin,
                role,
                line_of_business,
                policy_scope,
            )
            if not all(required):
                raise ValueError(f"{candidate.doc_id}: releasing a policy requires owner-confirmed product, UIN, role, LOB, and policy scope")
            assert policy_scope is not None and uin is not None
            if (
                role != "base_retail_health"
                or line_of_business != "health"
                or policy_scope.casefold() != "retail"
                or not re.search(r"(?:LIP|GIP|IP)", uin, re.IGNORECASE)
                or not (candidate.owner_confirmed_wording_version or candidate.owner_confirmed_effective_period)
            ):
                raise ValueError(f"{candidate.doc_id}: only owner-confirmed exact retail health policy metadata can be released")
        else:
            if candidate.owner_confirmed_lob_applicability not in {"health", "common"}:
                raise ValueError(f"{candidate.doc_id}: only owner-confirmed health/common regulatory scope can be released")
            if candidate.owner_confirmed_mandatory_language is None:
                raise ValueError(f"{candidate.doc_id}: regulatory release requires explicit mandatory-language audit")

    updated = dict(manifest_doc)
    field_map = {
        "product": "owner_confirmed_product",
        "uin": "owner_confirmed_uin",
        "wording_version": "owner_confirmed_wording_version",
        "effective_period": "owner_confirmed_effective_period",
        "document_role": "owner_confirmed_document_role",
        "line_of_business": "owner_confirmed_line_of_business",
        "policy_type_scope": "owner_confirmed_policy_type_scope",
        "lob_applicability": "owner_confirmed_lob_applicability",
        "authority_tier": "owner_confirmed_authority_tier",
        "mandatory_language": "owner_confirmed_mandatory_language",
    }
    for target, source in field_map.items():
        value = getattr(candidate, source)
        if value is not None:
            updated[target] = value
    updated["audit_status"] = status
    updated["quarantined"] = quarantined
    updated["quarantine_reasons"] = (
        ["owner_audit_pending"]
        if quarantined and status == "pending"
        else (["owner_audit_rejected"] if quarantined and status == "rejected" else [])
    )
    updated["owner_audit_confirmed"] = True
    return updated


def apply_owner_sheet(manifest: dict[str, Any], rows: list[dict[str, str]]) -> tuple[dict[str, Any], dict[str, int]]:
    docs_by_id = {document["doc_id"]: document for document in manifest.get("documents", [])}
    if len(docs_by_id) != len(manifest.get("documents", [])):
        raise ValueError("Manifest contains duplicate doc_id values")
    result = dict(manifest)
    result["documents"] = [dict(document) for document in manifest["documents"]]
    result_by_id = {document["doc_id"]: document for document in result["documents"]}
    counts = {"reviewed": 0, "not_reviewed": 0, "updated": 0, "still_quarantined": 0}
    seen: set[str] = set()
    for raw_row in rows:
        candidate = parse_owner_candidate(raw_row)
        if candidate.doc_id in seen:
            raise ValueError(f"Duplicate owner sheet row for {candidate.doc_id}")
        seen.add(candidate.doc_id)
        original = docs_by_id.get(candidate.doc_id)
        if original is None:
            raise ValueError(f"Owner sheet references unknown doc_id: {candidate.doc_id}")
        if not candidate.owner_reviewed:
            counts["not_reviewed"] += 1
            counts["still_quarantined"] += int(original.get("quarantined") is True)
            continue
        updated = validate_owner_decision(candidate, original)
        result_by_id[candidate.doc_id].clear()
        result_by_id[candidate.doc_id].update(updated)
        counts["reviewed"] += 1
        counts["updated"] += 1
        counts["still_quarantined"] += int(updated["quarantined"])
    return result, counts


def write_json_atomically(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        newline="\n",
        dir=path.parent,
        prefix=f".{path.name}.",
        suffix=".tmp",
        delete=False,
    ) as stream:
        temporary = Path(stream.name)
        stream.write(content)
        stream.flush()
    temporary.replace(path)


def read_owner_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames is None or not {"doc_id", "sha256", "owner_reviewed"}.issubset(reader.fieldnames):
            raise ValueError("Owner CSV is missing required identity and review columns")
        return list(reader)


def validate_candidate_row(row: dict[str, Any]) -> OwnerAuditCandidate:
    try:
        return OwnerAuditCandidate.model_validate(row)
    except ValidationError as exc:
        raise ValueError(f"Invalid candidate row: {exc}") from exc
