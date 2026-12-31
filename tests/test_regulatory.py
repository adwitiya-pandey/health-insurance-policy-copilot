from __future__ import annotations

import pytest

from clause_assist.regulatory import (
    RegulatoryAssessment,
    RegulatoryGateEvidence,
    RegulatoryRelationshipProposal,
    aggregate_regulatory_assessments,
    assess_regulatory_relationship,
)


def _gate(**overrides) -> RegulatoryGateEvidence:
    values = {
        "overlay_retrieval_complete": True,
        "applicable_provision_retrieved": True,
        "audited_mandatory_authority": True,
        "health_scope_applicable": True,
        "product_applicable": True,
        "policy_type_applicable": True,
        "effective_and_transitional_period_applicable": True,
        "same_subject_matter": True,
        "direct_contradiction": True,
        "governing_exception_exists": False,
        "both_citations_present": True,
    }
    values.update(overrides)
    return RegulatoryGateEvidence(**values)


def test_clear_override_requires_every_deterministic_gate_and_limited_wording() -> None:
    proposal = RegulatoryRelationshipProposal(
        proposed_tag="IRDAI_CLEAR_OVERRIDE",
        topic_tension=True,
    )
    result = assess_regulatory_relationship(proposal, _gate())
    assert result.tag == "IRDAI_CLEAR_OVERRIDE"
    assert result.clear_override_gate_passed
    assert result.precedence_statement is not None
    assert "only to the extent" in result.precedence_statement.casefold()


@pytest.mark.parametrize(
    "failed_gate",
    [
        "audited_mandatory_authority",
        "health_scope_applicable",
        "product_applicable",
        "policy_type_applicable",
        "effective_and_transitional_period_applicable",
        "same_subject_matter",
        "direct_contradiction",
        "both_citations_present",
        "governing_exception_exists",
    ],
)
def test_any_clear_override_gate_failure_downgrades_to_potential_conflict(failed_gate: str) -> None:
    proposal = RegulatoryRelationshipProposal(
        proposed_tag="IRDAI_CLEAR_OVERRIDE",
        topic_tension=True,
    )
    failed_value = True if failed_gate == "governing_exception_exists" else False
    result = assess_regulatory_relationship(proposal, _gate(**{failed_gate: failed_value}))
    assert result.tag == "IRDAI_POTENTIAL_CONFLICT"
    assert not result.clear_override_gate_passed
    assert result.human_review_required


def test_overlay_none_retrieved_and_incomplete_overlay_are_distinct() -> None:
    no_result = assess_regulatory_relationship(
        RegulatoryRelationshipProposal(
            proposed_tag="NO_APPLICABLE_IRDAI_PROVISION_RETRIEVED"
        ),
        _gate(applicable_provision_retrieved=False),
    )
    assert no_result.tag == "NO_APPLICABLE_IRDAI_PROVISION_RETRIEVED"
    with pytest.raises(ValueError, match="incomplete"):
        assess_regulatory_relationship(
            RegulatoryRelationshipProposal(
                proposed_tag="NO_APPLICABLE_IRDAI_PROVISION_RETRIEVED"
            ),
            _gate(overlay_retrieval_complete=False),
        )


def test_aggregation_uses_locked_tie_breaker_precedence() -> None:
    assessments = [
        RegulatoryAssessment(
            tag="NO_APPLICABLE_IRDAI_PROVISION_RETRIEVED",
            clear_override_gate_passed=False,
        ),
        RegulatoryAssessment(tag="IRDAI_POTENTIAL_CONFLICT", clear_override_gate_passed=False),
        RegulatoryAssessment(tag="IRDAI_CLEAR_OVERRIDE", clear_override_gate_passed=True),
    ]
    assert aggregate_regulatory_assessments(assessments) == "IRDAI_CLEAR_OVERRIDE"
    assert aggregate_regulatory_assessments(assessments[:2]) == "IRDAI_POTENTIAL_CONFLICT"
