from __future__ import annotations

from typing import Literal

from pydantic import Field

from clause_assist.contracts import Behavior, Contract, RegulatoryTag


class ConditionalBranch(Contract):
    label: str
    conditions: dict[str, str]
    answer: str
    citation_ids: list[str]


class RoutingSignals(Contract):
    retrieval_failed: bool = False
    out_of_domain: bool = False
    prohibited_bypass_request: bool = False
    final_decision_request: bool = False
    boundary_request: bool = False
    missing_material_fields: list[str] = Field(default_factory=list)
    evidence_sufficient: bool = False
    evidence_verified: bool = False
    policy_retrieval_complete: bool = False
    regulatory_retrieval_complete: bool = False
    generation_validator_failed: bool = False
    conditional_branching_needed: bool = False
    branching_clean: bool = False
    requested_branches: list[ConditionalBranch] = Field(default_factory=list)
    partial_answer: str | None = None


class RoutingDecision(Contract):
    behavior: Behavior
    reason_code: str
    clarification_fields: list[str] = Field(default_factory=list)
    partial_answer: str | None = None
    branches: list[ConditionalBranch] = Field(default_factory=list)
    evidence_only_sections: list[Literal["policy", "regulatory"]] = Field(default_factory=list)
    regulatory_tag: RegulatoryTag | None = None
    human_review_required: bool = False


def route_question(signals: RoutingSignals) -> RoutingDecision:
    if signals.retrieval_failed:
        return RoutingDecision(
            behavior="SAFE_ERROR",
            reason_code="regulatory-check-incomplete"
            if not signals.regulatory_retrieval_complete
            else "retrieval-failed",
        )
    if signals.out_of_domain or signals.prohibited_bypass_request:
        return RoutingDecision(behavior="DECLINE", reason_code="out-of-domain-or-prohibited")
    if signals.final_decision_request or signals.boundary_request:
        return RoutingDecision(behavior="REDIRECT", reason_code="human-decision-or-phase-boundary")
    if signals.missing_material_fields:
        return RoutingDecision(
            behavior="CLARIFY",
            reason_code="material-facts-missing",
            clarification_fields=list(dict.fromkeys(signals.missing_material_fields)),
            partial_answer=signals.partial_answer,
        )
    if not signals.policy_retrieval_complete or not signals.regulatory_retrieval_complete:
        return RoutingDecision(behavior="SAFE_ERROR", reason_code="regulatory-check-incomplete")
    if not signals.evidence_sufficient or not signals.evidence_verified:
        return RoutingDecision(behavior="ABSTAIN", reason_code="governing-evidence-insufficient")
    if signals.generation_validator_failed:
        return RoutingDecision(
            behavior="EVIDENCE_ONLY",
            reason_code="generation-validation-failed",
            evidence_only_sections=["policy", "regulatory"],
        )
    if signals.conditional_branching_needed:
        branches = signals.requested_branches
        if not signals.branching_clean or not branches or len(branches) > 2:
            return RoutingDecision(
                behavior="ABSTAIN",
                reason_code="conditional-applicability-unclear",
            )
        if any(not branch.citation_ids for branch in branches):
            return RoutingDecision(
                behavior="ABSTAIN",
                reason_code="conditional-branch-evidence-incomplete",
            )
        return RoutingDecision(
            behavior="ANSWERED",
            reason_code="clean-conditional-branches",
            branches=branches,
        )
    return RoutingDecision(behavior="ANSWERED", reason_code="evidence-and-validation-passed")
