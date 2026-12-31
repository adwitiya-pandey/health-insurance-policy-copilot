from __future__ import annotations

import hashlib

import pytest

from clause_assist.audit_sheet import apply_owner_sheet

SHA = hashlib.sha256(b"synthetic pdf").hexdigest()


def _owner_row(
    *,
    reviewed: str = "YES",
    doc_id: str = "policy:synthetic",
    sha256: str = SHA,
    role: str = "base_retail_health",
    line_of_business: str = "health",
    scope: str = "retail",
    quarantined: str = "NO",
) -> dict[str, str]:
    return {
        "doc_id": doc_id,
        "source_type": "policy",
        "filename": "synthetic.pdf",
        "sha256": sha256,
        "candidate_product": "Example Health",
        "candidate_uins": '["HDFHLIP23016V062223"]',
        "candidate_duplicate_uins": "[]",
        "candidate_uin_scope": "retail_ip",
        "candidate_wording_version": "v1",
        "candidate_effective_period": "",
        "proposed_document_role": role,
        "proposed_lob": line_of_business,
        "blank_page_numbers": "[]",
        "evidence_pages_scanned": "[1]",
        "candidate_notes": "[]",
        "owner_reviewed": reviewed,
        "owner_confirmed_doc_id": doc_id,
        "owner_confirmed_product": "Example Health",
        "owner_confirmed_uin": "HDFHLIP23016V062223",
        "owner_confirmed_wording_version": "v1",
        "owner_confirmed_effective_period": "",
        "owner_confirmed_document_role": role,
        "owner_confirmed_line_of_business": line_of_business,
        "owner_confirmed_policy_type_scope": scope,
        "owner_confirmed_lob_applicability": "",
        "owner_confirmed_authority_tier": "",
        "owner_confirmed_mandatory_language": "",
        "owner_confirmed_audit_status": "audited",
        "owner_confirmed_quarantined": quarantined,
    }


def _manifest() -> dict:
    return {
        "documents": [
            {
                "doc_id": "policy:synthetic",
                "source_type": "policy",
                "filename": "synthetic.pdf",
                "sha256": SHA,
                "audit_status": "pending",
                "quarantined": True,
                "quarantine_reasons": ["owner_audit_pending"],
            }
        ]
    }


def test_unreviewed_sheet_does_not_change_pending_manifest() -> None:
    row = _owner_row(reviewed="NO")
    row["proposed_document_role"] = ""
    row["candidate_product"] = ""
    row["candidate_wording_version"] = ""
    row["candidate_effective_period"] = ""
    updated, counts = apply_owner_sheet(_manifest(), [row])
    assert updated["documents"][0]["audit_status"] == "pending"
    assert updated["documents"][0]["quarantined"]
    assert "owner_audit_applied" not in updated
    assert counts["updated"] == 0
    assert counts["still_quarantined"] == 1


def test_explicit_owner_review_can_release_only_retail_health_base_policy() -> None:
    updated, counts = apply_owner_sheet(_manifest(), [_owner_row()])
    document = updated["documents"][0]
    assert document["audit_status"] == "audited"
    assert document["quarantined"] is False
    assert document["owner_audit_confirmed"] is True
    assert counts["updated"] == 1


@pytest.mark.parametrize(
    "row,reason",
    [
        (_owner_row(sha256=hashlib.sha256(b"changed").hexdigest()), "SHA-256"),
        (_owner_row(role="group_policy", scope="group"), "only owner-confirmed"),
        (_owner_row(quarantined="YES"), None),
    ],
)
def test_owner_sheet_rejects_stale_or_out_of_scope_release(row: dict[str, str], reason: str | None) -> None:
    if reason is None:
        updated, _ = apply_owner_sheet(_manifest(), [row])
        assert updated["documents"][0]["quarantined"]
        return
    with pytest.raises(ValueError, match=reason):
        apply_owner_sheet(_manifest(), [row])
