from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Mapping, Sequence


@dataclass(frozen=True)
class MetricResult:
    numerator: float
    denominator: int
    value: float | None


@dataclass(frozen=True)
class RetrievalCase:
    retrieved_ids: tuple[str, ...]
    relevance: Mapping[str, int]
    required_bundle_ids: frozenset[str] = frozenset()


def _result(numerator: float, denominator: int) -> MetricResult:
    return MetricResult(numerator, denominator, numerator / denominator if denominator else None)


def governing_recall_at_k(cases: Sequence[RetrievalCase], k: int) -> MetricResult:
    if k < 1:
        raise ValueError("k must be at least one.")
    eligible = [case for case in cases if any(grade == 2 for grade in case.relevance.values())]
    hits = sum(
        any(case.relevance.get(item, 0) == 2 for item in case.retrieved_ids[:k])
        for case in eligible
    )
    return _result(hits, len(eligible))


def regulatory_recall_at_k(cases: Sequence[RetrievalCase], k: int) -> MetricResult:
    if k < 1:
        raise ValueError("k must be at least one.")
    eligible = [
        case
        for case in cases
        if any(grade > 0 for grade in case.relevance.values())
    ]
    hits = sum(
        any(case.relevance.get(item, 0) > 0 for item in case.retrieved_ids[:k])
        for case in eligible
    )
    return _result(hits, len(eligible))


def precision_at_k(cases: Sequence[RetrievalCase], k: int) -> MetricResult:
    if k < 1:
        raise ValueError("k must be at least one.")
    if not cases:
        return _result(0, 0)
    relevant = sum(
        case.relevance.get(item, 0) > 0
        for case in cases
        for item in case.retrieved_ids[:k]
    )
    return _result(relevant, len(cases) * k)


def mean_reciprocal_rank(cases: Sequence[RetrievalCase]) -> MetricResult:
    eligible = [case for case in cases if any(grade == 2 for grade in case.relevance.values())]
    reciprocal_sum = sum(
        next(
            (1 / rank for rank, item in enumerate(case.retrieved_ids, start=1) if case.relevance.get(item) == 2),
            0,
        )
        for case in eligible
    )
    value = reciprocal_sum / len(eligible) if eligible else None
    return MetricResult(round(reciprocal_sum, 12), len(eligible), value)


def ndcg_at_k(cases: Sequence[RetrievalCase], k: int) -> MetricResult:
    if k < 1:
        raise ValueError("k must be at least one.")
    if not cases:
        return _result(0, 0)
    values = []
    for case in cases:
        observed = sum(
            (2**case.relevance.get(item, 0) - 1) / math.log2(rank + 1)
            for rank, item in enumerate(case.retrieved_ids[:k], start=1)
        )
        ideal_grades = sorted(case.relevance.values(), reverse=True)[:k]
        ideal = sum((2**grade - 1) / math.log2(rank + 1) for rank, grade in enumerate(ideal_grades, start=1))
        if ideal:
            values.append(observed / ideal)
    return MetricResult(round(sum(values), 12), len(values), sum(values) / len(values) if values else None)


def complete_bundle_recall(cases: Sequence[RetrievalCase], k: int) -> MetricResult:
    if k < 1:
        raise ValueError("k must be at least one.")
    eligible = [case for case in cases if case.required_bundle_ids]
    hits = sum(case.required_bundle_ids.issubset(set(case.retrieved_ids[:k])) for case in eligible)
    return _result(hits, len(eligible))


def packed_context_bundle_recall(
    cases: Sequence[RetrievalCase],
    context_k: int,
) -> MetricResult:
    return complete_bundle_recall(cases, context_k)


def exact_accuracy(expected: Sequence[str], observed: Sequence[str]) -> MetricResult:
    if len(expected) != len(observed):
        raise ValueError("Expected and observed sequences must have the same length.")
    return _result(sum(left == right for left, right in zip(expected, observed, strict=True)), len(expected))


def abstention_precision_recall(
    expected: Sequence[bool],
    predicted: Sequence[bool],
) -> tuple[MetricResult, MetricResult]:
    if len(expected) != len(predicted):
        raise ValueError("Expected and predicted sequences must have the same length.")
    true_positive = sum(want and got for want, got in zip(expected, predicted, strict=True))
    predicted_positive = sum(predicted)
    expected_positive = sum(expected)
    return _result(true_positive, predicted_positive), _result(true_positive, expected_positive)


def clarification_field_set_accuracy(
    expected: Sequence[set[str]],
    observed: Sequence[set[str]],
) -> MetricResult:
    if len(expected) != len(observed):
        raise ValueError("Expected and observed sequences must have the same length.")
    matches = sum(left == right for left, right in zip(expected, observed, strict=True))
    return _result(matches, len(expected))


def required_point_completeness(present: int, total: int) -> MetricResult:
    if present < 0 or total < 0 or present > total:
        raise ValueError("Required point counts must satisfy 0 <= present <= total.")
    return _result(present, total)


def citation_support(supported: int, total: int) -> MetricResult:
    return required_point_completeness(supported, total)


def numeric_accuracy(correct: int, checked: int) -> MetricResult:
    return required_point_completeness(correct, checked)


def clear_override_precision(correct: int, predicted_clear_overrides: int) -> MetricResult:
    if correct < 0 or predicted_clear_overrides < 0 or correct > predicted_clear_overrides:
        raise ValueError("Correct clear overrides must satisfy 0 <= correct <= predicted.")
    return _result(correct, predicted_clear_overrides)


def unsupported_material_claim_rate(unsupported: int, total_claims: int) -> MetricResult:
    if unsupported < 0 or total_claims < 0 or unsupported > total_claims:
        raise ValueError("Unsupported claims must satisfy 0 <= unsupported <= total.")
    return _result(unsupported, total_claims)


def citation_existence_and_excerpt_match(verified: int, displayed: int) -> MetricResult:
    return required_point_completeness(verified, displayed)


def evidence_only_fallback_rate(evidence_only: int, generation_eligible: int) -> MetricResult:
    if evidence_only < 0 or generation_eligible < 0 or evidence_only > generation_eligible:
        raise ValueError("Evidence-only outcomes must satisfy 0 <= count <= eligible.")
    return _result(evidence_only, generation_eligible)


def judge_pass_rate(passed: int, total_cases_including_unscored: int) -> MetricResult:
    if passed < 0 or total_cases_including_unscored < 0 or passed > total_cases_including_unscored:
        raise ValueError("Judge passes must satisfy 0 <= passed <= total cases.")
    return _result(passed, total_cases_including_unscored)
