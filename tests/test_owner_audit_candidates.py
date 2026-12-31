from __future__ import annotations

import importlib.util
from pathlib import Path

SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "owner_audit_candidates.py"
SCRIPT_SPEC = importlib.util.spec_from_file_location("owner_audit_candidates", SCRIPT_PATH)
assert SCRIPT_SPEC is not None and SCRIPT_SPEC.loader is not None
candidates = importlib.util.module_from_spec(SCRIPT_SPEC)
SCRIPT_SPEC.loader.exec_module(candidates)


def _document(doc_id: str) -> dict[str, str]:
    return {
        "doc_id": doc_id,
        "source_type": "policy",
        "filename": f"{doc_id}.pdf",
        "sha256": "a" * 64,
    }


def test_candidate_extraction_is_advisory_and_preserves_pending_review(monkeypatch) -> None:
    def fake_read_pages(path: Path) -> tuple[list[str], list[int], list[int], list[str]]:
        assert path.name == "policy:test.pdf"
        return (
            [
                "HDFC ERGO Health Insurance Policy Wording",
                "UIN: HDFHLIP23016V062223",
                "The word DESCRIPTION is not a UIN.",
                "Version: 1.0",
                "Effective from 01-Apr-2026",
            ],
            [1, 2, 3],
            [3],
            [],
        )

    monkeypatch.setattr(candidates, "_read_pages", fake_read_pages)
    manifest_record = _document("policy:test")
    row = candidates.build_candidate(manifest_record, Path("synthetic"))
    assert row["candidate_uins"] == ["HDFHLIP23016V062223"]
    assert row["candidate_wording_version"] == "1.0"
    assert row["candidate_effective_period"] == "01-Apr-2026"
    assert row["blank_page_numbers"] == [3]
    assert row["owner_reviewed"] is False
    assert row["owner_confirmed_audit_status"] is None
    assert manifest_record["doc_id"] == "policy:test"


def test_refreshed_duplicate_groups_reject_words_that_only_contain_ip() -> None:
    manifest = {
        "dataset_hash": "manifest-hash",
        "documents": [_document("doc-1"), _document("doc-2")],
    }
    report = {
        "source_manifest_hash": "manifest-hash",
        "rows": [
            {
                **_document("doc-1"),
                "candidate_uins": ["DESCRIPTION", "HDFHLIP23016V062223"],
                "candidate_notes": [],
            },
            {
                **_document("doc-2"),
                "candidate_uins": ["HDFHLIP23016V062223"],
                "candidate_notes": [],
            },
        ],
    }
    refreshed = candidates.refresh_candidate_uins(report, manifest)
    assert refreshed["uin_pattern_version"] == candidates.UIN_PATTERN_VERSION
    assert refreshed["candidate_duplicate_uin_groups"] == [
        {"uin": "HDFHLIP23016V062223", "doc_ids": ["doc-1", "doc-2"]}
    ]
    assert refreshed["rows"][0]["candidate_uins"] == ["HDFHLIP23016V062223"]


def test_duplicate_uin_report_requires_exact_same_candidate_uin() -> None:
    groups = candidates.duplicate_uin_groups(
        [
            {"doc_id": "doc-1", "candidate_uins": ["HDFHLIP23016V062223"]},
            {"doc_id": "doc-2", "candidate_uins": ["HDFHLIP23016V062223"]},
            {"doc_id": "doc-3", "candidate_uins": ["HDFHLIP23016V062224"]},
        ]
    )
    assert groups == [
        {
            "uin": "HDFHLIP23016V062223",
            "doc_ids": ["doc-1", "doc-2"],
        }
    ]
