from __future__ import annotations

import math
from typing import Literal

import pytest

from clause_assist.contracts import GoldenReference
from clause_assist.golden import map_golden_reference, validate_golden_intake
from clause_assist.metrics import (
    RetrievalCase,
    abstention_precision_recall,
    citation_support,
    citation_existence_and_excerpt_match,
    clear_override_precision,
    clarification_field_set_accuracy,
    complete_bundle_recall,
    exact_accuracy,
    evidence_only_fallback_rate,
    governing_recall_at_k,
    mean_reciprocal_rank,
    ndcg_at_k,
    numeric_accuracy,
    judge_pass_rate,
    precision_at_k,
    packed_context_bundle_recall,
    regulatory_recall_at_k,
    required_point_completeness,
    unsupported_material_claim_rate,
)


def _reference(
    kind: Literal["filename", "uin"] = "filename",
    value: str = "policy.pdf",
) -> GoldenReference:
    return GoldenReference(
        identifier_kind=kind,
        identifier_value=value,
        section_path="Benefits > Hospitalisation",
        clause_id="4.1",
        pdf_page=10,
    )


def _documents():
    return [
        {
            "doc_id": "doc-1",
            "filename": "policy.pdf",
            "uin": "HDFHLIP00000V000000",
            "audit_status": "audited",
            "quarantined": False,
        }
    ]


def _chunks():
    return [
        {
            "chunk_id": "chunk-1",
            "doc_id": "doc-1",
            "section_path": "Benefits > Hospitalisation",
            "clause_id": "4.1",
            "pdf_page_start": 9,
            "pdf_page_end": 10,
        },
        {
            "chunk_id": "chunk-2",
            "doc_id": "doc-1",
            "section_path": "Benefits > Hospitalisation",
            "clause_id": "4.1",
            "pdf_page_start": 10,
            "pdf_page_end": 11,
        },
    ]


def test_golden_mapper_uses_exact_audited_identity_and_page_references() -> None:
    mapped = map_golden_reference(_reference(), manifest_documents=_documents(), chunks=_chunks())
    assert mapped.status == "mapped"
    assert mapped.doc_id == "doc-1"
    assert mapped.chunk_ids == ["chunk-1", "chunk-2"]

    missing = map_golden_reference(
        _reference(value="Policy.pdf"),
        manifest_documents=_documents(),
        chunks=_chunks(),
    )
    assert missing.status == "quarantined_zero_match"

    duplicate_uin = map_golden_reference(
        _reference("uin", "HDFHLIP00000V000000"),
        manifest_documents=[
            *_documents(),
            {
                **_documents()[0],
                "doc_id": "doc-2",
                "filename": "other.pdf",
            },
        ],
        chunks=_chunks(),
    )
    assert duplicate_uin.status == "quarantined_multiple_matches"
    assert duplicate_uin.candidate_doc_ids == ["doc-1", "doc-2"]


def test_golden_mapper_quarantines_pending_docs_and_missing_page_reference() -> None:
    pending = [{**_documents()[0], "audit_status": "pending", "quarantined": True}]
    assert map_golden_reference(
        _reference(),
        manifest_documents=pending,
        chunks=_chunks(),
    ).status == "quarantined_not_audited"

    assert map_golden_reference(
        _reference(),
        manifest_documents=_documents(),
        chunks=[{**_chunks()[0], "pdf_page_start": 11, "pdf_page_end": 12}],
    ).status == "quarantined_reference_missing"


def test_golden_intake_validates_required_exact_reference_fields() -> None:
    payload = {
        "identifier_kind": "filename",
        "identifier_value": "policy.pdf",
        "section_path": "Benefits > Hospitalisation",
        "clause_id": "4.1",
        "pdf_page": 10,
    }
    assert validate_golden_intake([payload])[0] == _reference()
    with pytest.raises(ValueError, match="row 1 is invalid"):
        validate_golden_intake([{**payload, "pdf_page": 0}])


def test_retrieval_metrics_match_hand_computed_values() -> None:
    cases = [
        RetrievalCase(
            retrieved_ids=("support", "governing", "exception"),
            relevance={"governing": 2, "support": 1, "exception": 2, "missed": 1},
            required_bundle_ids=frozenset({"governing", "exception"}),
        ),
        RetrievalCase(
            retrieved_ids=("other", "reg"),
            relevance={"reg": 1, "missed-governing": 2},
            required_bundle_ids=frozenset({"reg", "modifier"}),
        ),
    ]
    assert governing_recall_at_k(cases, 2).value == 0.5
    assert regulatory_recall_at_k(cases, 2).value == 1.0
    assert precision_at_k(cases, 2).value == 0.75
    assert mean_reciprocal_rank(cases).value == 0.25
    assert complete_bundle_recall(cases, 3).value == 0.5
    assert packed_context_bundle_recall(cases, 3).value == 0.5
    first_ndcg = (1 + 3 / math.log2(3) + 3 / math.log2(4)) / (
        3 + 3 / math.log2(3) + 1 / math.log2(4)
    )
    second_ndcg = (1 / math.log2(3)) / (3 + 1 / math.log2(3))
    assert ndcg_at_k(cases, 3).value == (first_ndcg + second_ndcg) / 2


def test_behavior_clarification_and_answer_quality_metrics_match_hand_counts() -> None:
    assert exact_accuracy(["ANSWERED", "ABSTAIN", "CLARIFY"], ["ANSWERED", "ANSWERED", "CLARIFY"]).value == 2 / 3
    precision, recall = abstention_precision_recall(
        [True, True, False, False],
        [True, False, True, False],
    )
    assert precision.value == 0.5
    assert recall.value == 0.5
    assert clarification_field_set_accuracy(
        [{"age", "zone"}, {"coverage"}],
        [{"zone", "age"}, {"age"}],
    ).value == 0.5
    assert required_point_completeness(3, 4).value == 0.75
    assert citation_support(4, 5).value == 0.8
    assert citation_existence_and_excerpt_match(5, 5).value == 1.0
    assert numeric_accuracy(2, 2).value == 1.0
    assert clear_override_precision(2, 3).value == 2 / 3
    assert unsupported_material_claim_rate(1, 4).value == 0.25
    assert evidence_only_fallback_rate(1, 5).value == 0.2
    assert judge_pass_rate(3, 5).value == 0.6
