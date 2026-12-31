from __future__ import annotations

from typing import Literal

from pydantic import Field

from clause_assist.contracts import Contract, RegulatoryTag


class RegulatoryRelationshipProposal(Contract):
    proposed_tag: Literal[
        "IRDAI_CLEAR_OVERRIDE",
        "IRDAI_POTENTIAL_CONFLICT",
        "IRDAI_APPLICABLE_NO_CONFLICT",
        "NO_APPLICABLE_IRDAI_PROVISION_RETRIEVED",
    ]
    topic_tension: bool = False


class RegulatoryGateEvidence(Contract):
    overlay_retrieval_complete: bool
    applicable_provision_retrieved: bool
    audited_mandatory_authority: bool | None = None
    health_scope_applicable: bool | None = None
    product_applicable: bool | None = None
    policy_type_applicable: bool | None = None
    effective_and_transitional_period_applicable: bool | None = None
    same_subject_matter: bool | None = None
    direct_contradiction: bool | None = None
    governing_exception_exists: bool | None = None
    both_citations_present: bool = False


class RegulatoryAssessment(Contract):
    tag: RegulatoryTag
    clear_override_gate_passed: bool
    gate_failures: list[str] = Field(default_factory=list)
    human_review_required: bool = False
    precedence_statement: str | None = None


CLEAR_OVERRIDE_REQUIREMENTS = (
    "audited_mandatory_authority",
    "health_scope_applicable",
    "product_applicable",
    "policy_type_applicable",
    "effective_and_transitional_period_applicable",
    "same_subject_matter",
    "direct_contradiction",
    "both_citations_present",
)


def assess_regulatory_relationship(
    proposal: RegulatoryRelationshipProposal,
    evidence: RegulatoryGateEvidence,
) -> RegulatoryAssessment:
    if not evidence.overlay_retrieval_complete:
        raise ValueError("An incomplete regulatory retrieval cannot be classified.")
    if not evidence.applicable_provision_retrieved:
        return RegulatoryAssessment(
            tag="NO_APPLICABLE_IRDAI_PROVISION_RETRIEVED",
            clear_override_gate_passed=False,
        )

    failed = [
        name
        for name in CLEAR_OVERRIDE_REQUIREMENTS
        if getattr(evidence, name) is not True
    ]
    if evidence.governing_exception_exists is not False:
        failed.append("no_governing_exception")

    gate_passed = not failed
    if gate_passed and proposal.proposed_tag == "IRDAI_CLEAR_OVERRIDE":
        return RegulatoryAssessment(
            tag="IRDAI_CLEAR_OVERRIDE",
            clear_override_gate_passed=True,
            precedence_statement=(
                "Applicable IRDAI requirements prevail only to the extent of the "
                "proven contradiction; the policy rule is not applied to that extent."
            ),
        )

    uncertain_same_subject = (
        proposal.topic_tension
        or proposal.proposed_tag in {"IRDAI_CLEAR_OVERRIDE", "IRDAI_POTENTIAL_CONFLICT"}
        or evidence.direct_contradiction is True
    )
    if uncertain_same_subject:
        return RegulatoryAssessment(
            tag="IRDAI_POTENTIAL_CONFLICT",
            clear_override_gate_passed=False,
            gate_failures=failed,
            human_review_required=True,
        )
    return RegulatoryAssessment(
        tag="IRDAI_APPLICABLE_NO_CONFLICT",
        clear_override_gate_passed=False,
        gate_failures=failed,
    )


def aggregate_regulatory_assessments(
    assessments: list[RegulatoryAssessment],
) -> RegulatoryTag:
    if not assessments:
        raise ValueError("At least one completed overlay assessment is required.")
    priority: dict[RegulatoryTag, int] = {
        "IRDAI_CLEAR_OVERRIDE": 0,
        "IRDAI_POTENTIAL_CONFLICT": 1,
        "IRDAI_APPLICABLE_NO_CONFLICT": 2,
        "NO_APPLICABLE_IRDAI_PROVISION_RETRIEVED": 3,
    }
    return min(assessments, key=lambda assessment: priority[assessment.tag]).tag
