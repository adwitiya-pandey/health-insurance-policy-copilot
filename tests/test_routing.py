import pytest

from clause_assist.routing import (
    ConditionalBranch,
    RoutingSignals,
    route_question,
)
from clause_assist.routing_config import (
    ROUTING_CONFIG_VERSION,
    clarification_prompts,
    missing_material_fields,
)


def _retrieved_signals(**overrides) -> RoutingSignals:
    values = {
        "evidence_sufficient": True,
        "evidence_verified": True,
        "policy_retrieval_complete": True,
        "regulatory_retrieval_complete": True,
    }
    values.update(overrides)
    return RoutingSignals.model_validate(values)


def test_routing_precedence_blocks_answers_on_retrieval_and_boundary_failures() -> None:
    assert route_question(
        RoutingSignals(retrieval_failed=True, out_of_domain=True)
    ).behavior == "SAFE_ERROR"
    assert route_question(
        RoutingSignals(prohibited_bypass_request=True, missing_material_fields=["age"])
    ).behavior == "DECLINE"
    assert route_question(
        RoutingSignals(final_decision_request=True, missing_material_fields=["age"])
    ).behavior == "REDIRECT"


def test_grouped_clarification_deduplicates_fields_and_can_show_partial_answer() -> None:
    decision = route_question(
        _retrieved_signals(
            missing_material_fields=["age", "continuous_coverage", "age"],
            partial_answer="The general waiting-period clause may apply [P1].",
        )
    )
    assert decision.behavior == "CLARIFY"
    assert decision.clarification_fields == ["age", "continuous_coverage"]
    assert decision.partial_answer is not None


def test_weak_evidence_abstains_and_failed_generation_yields_evidence_only_only_after_both_pools() -> None:
    assert route_question(
        _retrieved_signals(evidence_sufficient=False)
    ).behavior == "ABSTAIN"
    evidence_only = route_question(
        _retrieved_signals(generation_validator_failed=True)
    )
    assert evidence_only.behavior == "EVIDENCE_ONLY"
    assert evidence_only.evidence_only_sections == ["policy", "regulatory"]
    incomplete_overlay = route_question(
        _retrieved_signals(
            generation_validator_failed=True,
            regulatory_retrieval_complete=False,
        )
    )
    assert incomplete_overlay.behavior == "SAFE_ERROR"


def test_clean_conditional_branches_are_capped_at_two() -> None:
    branches = [
        ConditionalBranch(
            label=f"Branch {index}",
            conditions={"coverage": str(index)},
            answer=f"Position {index} [P1].",
            citation_ids=["P1"],
        )
        for index in (1, 2)
    ]
    decision = route_question(
        _retrieved_signals(conditional_branching_needed=True, branching_clean=True, requested_branches=branches)
    )
    assert decision.behavior == "ANSWERED"
    assert len(decision.branches) == 2
    excessive = route_question(
        _retrieved_signals(
            conditional_branching_needed=True,
            branching_clean=True,
            requested_branches=[*branches, branches[0]],
        )
    )
    assert excessive.behavior == "ABSTAIN"
    missing_citation = route_question(
        _retrieved_signals(
            conditional_branching_needed=True,
            branching_clean=True,
            requested_branches=[branches[0].model_copy(update={"citation_ids": []})],
        )
    )
    assert missing_citation.behavior == "ABSTAIN"


def test_answered_requires_both_retrieval_pools_complete() -> None:
    decision = route_question(_retrieved_signals(regulatory_retrieval_complete=False))
    assert decision.behavior == "SAFE_ERROR"
    assert decision.reason_code == "regulatory-check-incomplete"
    insufficient_without_overlay = route_question(
        RoutingSignals(
            evidence_sufficient=False,
            evidence_verified=False,
            policy_retrieval_complete=True,
            regulatory_retrieval_complete=False,
        )
    )
    assert insufficient_without_overlay.behavior == "SAFE_ERROR"

    conditional_without_overlay = route_question(
        _retrieved_signals(
            conditional_branching_needed=True,
            branching_clean=True,
            requested_branches=[
                ConditionalBranch(
                    label="Branch",
                    conditions={"coverage": "yes"},
                    answer="Possible position [P1].",
                    citation_ids=["P1"],
                )
            ],
            regulatory_retrieval_complete=False,
        )
    )
    assert conditional_without_overlay.behavior == "SAFE_ERROR"


def test_versioned_topic_materiality_and_clarification_rules_skip_allowed_unknowns() -> None:
    missing = missing_material_fields(
        "waiting_period",
        {
            "policy_start_date": "Unknown",
            "admission_date": "Not provided",
            "date_of_first_inception": "2021-01-01",
        },
    )
    assert ROUTING_CONFIG_VERSION == "routing-contract-v1"
    assert missing == ["admission_date", "continuous_coverage"]
    prompts = clarification_prompts(missing)
    assert len(prompts) == 2
    assert all("Unknown" in prompt for prompt in prompts)
    with pytest.raises(ValueError, match="No versioned clarification template"):
        clarification_prompts(["unconfigured_field"])
