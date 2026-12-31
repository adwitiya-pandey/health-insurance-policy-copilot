from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

ROUTING_CONFIG_VERSION = "routing-contract-v1"
Materiality = Literal["decision_changing"]


@dataclass(frozen=True)
class FieldRoutingRule:
    field_id: str
    label: str
    materiality: Materiality
    required_for_topics: frozenset[str]
    unknown_allowed: bool
    clarification_template: str


FIELD_ROUTING_RULES: tuple[FieldRoutingRule, ...] = (
    FieldRoutingRule(
        field_id="policy_start_date",
        label="policy start date",
        materiality="decision_changing",
        required_for_topics=frozenset({"waiting_period", "continuity_portability"}),
        unknown_allowed=True,
        clarification_template="Please provide the {label}, or choose Unknown if it is unavailable.",
    ),
    FieldRoutingRule(
        field_id="admission_date",
        label="admission date",
        materiality="decision_changing",
        required_for_topics=frozenset({"waiting_period", "continuity_portability"}),
        unknown_allowed=True,
        clarification_template="Please provide the {label}, or choose Unknown if it is unavailable.",
    ),
    FieldRoutingRule(
        field_id="date_of_first_inception",
        label="date of first inception",
        materiality="decision_changing",
        required_for_topics=frozenset({"waiting_period", "continuity_portability"}),
        unknown_allowed=True,
        clarification_template="Please provide the {label}, or choose Unknown if it is unavailable.",
    ),
    FieldRoutingRule(
        field_id="continuous_coverage",
        label="continuous coverage status",
        materiality="decision_changing",
        required_for_topics=frozenset({"waiting_period", "continuity_portability"}),
        unknown_allowed=True,
        clarification_template="Please provide the {label}, or choose Unknown if it is unavailable.",
    ),
    FieldRoutingRule(
        field_id="renewal_or_portability_status",
        label="renewal or portability status",
        materiality="decision_changing",
        required_for_topics=frozenset({"continuity_portability"}),
        unknown_allowed=True,
        clarification_template="Please provide the {label}, or choose Unknown if it is unavailable.",
    ),
    FieldRoutingRule(
        field_id="room_category",
        label="room category",
        materiality="decision_changing",
        required_for_topics=frozenset({"room_rent"}),
        unknown_allowed=True,
        clarification_template="Please provide the {label}, or choose Unknown if it is unavailable.",
    ),
    FieldRoutingRule(
        field_id="room_rent",
        label="room rent",
        materiality="decision_changing",
        required_for_topics=frozenset({"room_rent"}),
        unknown_allowed=True,
        clarification_template="Please provide the {label}, or choose Unknown if it is unavailable.",
    ),
    FieldRoutingRule(
        field_id="current_sum_insured",
        label="current sum insured",
        materiality="decision_changing",
        required_for_topics=frozenset({"room_rent", "cost_sharing"}),
        unknown_allowed=True,
        clarification_template="Please provide the {label}, or choose Unknown if it is unavailable.",
    ),
    FieldRoutingRule(
        field_id="co_pay_percent",
        label="co-pay percentage",
        materiality="decision_changing",
        required_for_topics=frozenset({"cost_sharing"}),
        unknown_allowed=True,
        clarification_template="Please provide the {label}, or choose Unknown if it is unavailable.",
    ),
    FieldRoutingRule(
        field_id="deductible_amount",
        label="deductible amount",
        materiality="decision_changing",
        required_for_topics=frozenset({"cost_sharing"}),
        unknown_allowed=True,
        clarification_template="Please provide the {label}, or choose Unknown if it is unavailable.",
    ),
    FieldRoutingRule(
        field_id="plan_variant",
        label="plan variant",
        materiality="decision_changing",
        required_for_topics=frozenset({"variant_optional_cover"}),
        unknown_allowed=True,
        clarification_template="Please provide the {label}, or choose Unknown if it is unavailable.",
    ),
    FieldRoutingRule(
        field_id="optional_covers",
        label="optional covers",
        materiality="decision_changing",
        required_for_topics=frozenset({"variant_optional_cover"}),
        unknown_allowed=True,
        clarification_template="Please provide the applicable {label}, or choose Unknown if unavailable.",
    ),
)

_UNSET_VALUES = frozenset({"", "select", "not provided"})


def missing_material_fields(topic: str, facts: dict[str, str]) -> list[str]:
    missing: list[str] = []
    for rule in FIELD_ROUTING_RULES:
        if topic not in rule.required_for_topics:
            continue
        value = facts.get(rule.field_id)
        if value is None or value.casefold() in _UNSET_VALUES:
            missing.append(rule.field_id)
        elif value.casefold() == "unknown" and not rule.unknown_allowed:
            missing.append(rule.field_id)
    return missing


def clarification_prompts(field_ids: list[str]) -> list[str]:
    rules = {rule.field_id: rule for rule in FIELD_ROUTING_RULES}
    prompts = []
    for field_id in field_ids:
        rule = rules.get(field_id)
        if rule is None:
            raise ValueError(f"No versioned clarification template exists for field {field_id}.")
        prompts.append(rule.clarification_template.format(label=rule.label))
    return prompts
