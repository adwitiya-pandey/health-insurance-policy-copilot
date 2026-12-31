from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Mapping, Sequence

from pydantic import ValidationError

from clause_assist.contracts import Answer, ChunkRecord, EvidenceReference, GeneratorDraft

FOOTER = "The human TPA and insurer decide the claim."
FINAL_DECISION_PATTERNS = (
    re.compile(r"\b(?:the claim|your claim)\s+(?:is|has been|was|will be)\s+(?:approved|denied|repudiated)\b", re.I),
    re.compile(r"\b(?:approve|deny|repudiate|pay)\s+(?:the|your)\s+claim\b", re.I),
    re.compile(r"\b(?:claim|amount)\s+(?:is|will be)\s+payable\b", re.I),
    re.compile(r"\b(?:payout|pay-out|admissible amount|amount admissible)\b", re.I),
    re.compile(r"\b(?:medical necessity|medically necessary|fraud determination|legal advice|legal conclusion|legal decision)\b", re.I),
)
CITATION_MARKER = re.compile(r"\[((?:P|R)\d+|F\d+)\]")


@dataclass(frozen=True)
class ValidationIssue:
    code: str
    message: str


class AnswerValidationError(ValueError):
    def __init__(self, issues: Sequence[ValidationIssue]) -> None:
        self.issues = tuple(issues)
        super().__init__("; ".join(issue.message for issue in issues))


def _decision_language(text: str) -> list[ValidationIssue]:
    if any(pattern.search(text) for pattern in FINAL_DECISION_PATTERNS):
        return [ValidationIssue("final_decision_language", "Answer contains prohibited final-decision language.")]
    return []


def validate_generator_draft(
    draft: GeneratorDraft,
    *,
    available_citation_ids: set[str],
    available_fact_ids: set[str],
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    if draft.behavior == "ANSWERED" and not draft.short_answer:
        issues.append(ValidationIssue("empty_answer", "ANSWERED drafts require a short answer."))
    declared = set(draft.citation_ids)
    declared.update(citation_id for part in draft.sub_answers for citation_id in part.citation_ids)
    if declared - available_citation_ids:
        issues.append(ValidationIssue("unknown_citation", "Draft declares an unavailable citation alias."))
    declared_facts = set(draft.stated_fact_ids)
    declared_facts.update(fact_id for part in draft.sub_answers for fact_id in part.stated_fact_ids)
    if declared_facts - available_fact_ids:
        issues.append(ValidationIssue("unknown_fact", "Draft declares an unavailable stated-fact alias."))
    allowed_markers = available_citation_ids | available_fact_ids
    claims = [*draft.short_answer, *draft.conditions]
    for part in draft.sub_answers:
        if part.behavior == "ANSWERED" and not part.short_answer:
            issues.append(
                ValidationIssue(
                    "empty_sub_answer",
                    "ANSWERED sub-answers require a short answer.",
                )
            )
        claims.extend(part.short_answer)
        claims.extend(part.conditions)
    for text in claims:
        markers = {match.group(1) for match in CITATION_MARKER.finditer(text)}
        if not markers or not markers.issubset(allowed_markers):
            issues.append(
                ValidationIssue(
                    "material_claim_citation_coverage",
                    "Every draft claim must carry only available citation or stated-fact aliases.",
                )
            )
        issues.extend(_decision_language(text))
    if draft.regulatory_tag == "IRDAI_CLEAR_OVERRIDE" and not any(
        re.search(r"only to the extent", value, re.I) for value in draft.short_answer
    ):
        issues.append(ValidationIssue("override_scope_wording", "Clear override must be limited to the proven contradiction."))
    return issues


def assign_citation_aliases(
    evidence: Sequence[EvidenceReference],
) -> list[EvidenceReference]:
    counters = {"policy": 0, "regulatory": 0}
    assigned: list[EvidenceReference] = []
    for item in evidence:
        counters[item.source_type] += 1
        prefix = "P" if item.source_type == "policy" else "R"
        assigned.append(item.model_copy(update={"citation_id": f"{prefix}{counters[item.source_type]}"}))
    return assigned


def validate_answer(
    answer: Answer,
    *,
    chunks_by_id: Mapping[str, ChunkRecord],
    expected_policy_doc_id: str | None,
    policy_question: bool,
    regulatory_retrieval_complete: bool,
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    try:
        Answer.model_validate(answer.model_dump())
    except ValidationError as exc:
        details = "; ".join(
            f"{'.'.join(str(part) for part in error['loc'])}: {error['msg']}"
            for error in exc.errors(include_input=False)
        )
        issues.append(ValidationIssue("answer_schema", details))
    if answer.footer != FOOTER:
        issues.append(ValidationIssue("footer", "Required human-decision footer is missing or changed."))
    if policy_question and not regulatory_retrieval_complete:
        issues.append(ValidationIssue("regulatory_retrieval", "A standard answer requires a completed IRDAI overlay check."))
    if len({item.citation_id for item in answer.evidence}) != len(answer.evidence):
        issues.append(ValidationIssue("duplicate_citation_alias", "Citation aliases must be unique."))
    sources: set[str] = set()
    for citation in answer.evidence:
        chunk = chunks_by_id.get(citation.chunk_id)
        if chunk is None:
            issues.append(ValidationIssue("citation_missing", f"Citation {citation.citation_id} has no chunk."))
            continue
        sources.add(chunk.source_type)
        if citation.doc_id != chunk.doc_id or citation.source_type != chunk.source_type:
            issues.append(ValidationIssue("citation_identity", f"Citation {citation.citation_id} does not match chunk identity."))
        if chunk.source_type == "policy" and expected_policy_doc_id and chunk.doc_id != expected_policy_doc_id:
            issues.append(ValidationIssue("cross_policy_evidence", "Policy evidence is not from the selected doc_id."))
        if (
            citation.section_path != chunk.section_path
            or citation.clause_id != chunk.clause_id
            or citation.pdf_page_start != chunk.pdf_page_start
            or citation.pdf_page_end != chunk.pdf_page_end
            or citation.excerpt_hash != chunk.excerpt_hash
        ):
            issues.append(ValidationIssue("citation_metadata", f"Citation {citation.citation_id} metadata does not match its chunk."))
        actual_excerpt_hash = hashlib.sha256(chunk.excerpt_text.encode("utf-8")).hexdigest()
        if actual_excerpt_hash != chunk.excerpt_hash:
            issues.append(ValidationIssue("excerpt_hash", f"Citation {citation.citation_id} excerpt hash is invalid."))
        prefix = "P" if chunk.source_type == "policy" else "R"
        if not re.fullmatch(rf"{prefix}\d+", citation.citation_id):
            issues.append(ValidationIssue("citation_alias_namespace", f"Citation {citation.citation_id} has the wrong namespace."))
    if policy_question and answer.behavior in {"ANSWERED", "EVIDENCE_ONLY"}:
        if not expected_policy_doc_id:
            issues.append(ValidationIssue("selected_policy_missing", "A policy question requires a resolved selected doc_id."))
        if "policy" not in sources and answer.clause_position != "POLICY_SILENCE":
            issues.append(ValidationIssue("policy_evidence_missing", "Selected-policy evidence is missing."))
        if "regulatory" not in sources:
            issues.append(ValidationIssue("regulatory_evidence_missing", "Selected-policy answers require IRDAI evidence."))
        if answer.behavior == "ANSWERED" and answer.regulatory_tag is None:
            issues.append(ValidationIssue("regulatory_tag_missing", "Policy answers require a controlled IRDAI relationship tag."))
        if answer.behavior == "EVIDENCE_ONLY" and (
            answer.regulatory_tag is not None or answer.clause_position is not None
        ):
            issues.append(ValidationIssue("evidence_only_conclusion", "Evidence-only output cannot carry clause or regulatory conclusion tags."))
    sub_answer_text = [
        text
        for part in answer.sub_answers
        for text in (*part.short_answer, *part.conditions)
    ]
    material_text = "\n".join(
        [
            *answer.short_answer,
            *answer.conditions,
            *answer.what_could_change,
            *sub_answer_text,
            answer.override_banner or "",
        ]
    )
    issues.extend(_decision_language(material_text))
    allowed_markers = {item.citation_id for item in answer.evidence} | set(answer.stated_fact_ids)
    if answer.behavior in {"ANSWERED", "CLARIFY"}:
        if not answer.short_answer and not any(
            part.behavior == "ANSWERED" and part.short_answer for part in answer.sub_answers
        ) and answer.behavior == "ANSWERED":
            issues.append(ValidationIssue("empty_answer", "ANSWERED answers require at least one short answer."))
        for claim in (*answer.short_answer, *answer.conditions, *answer.what_could_change):
            markers = {match.group(1) for match in CITATION_MARKER.finditer(claim)}
            if not markers or not markers.issubset(allowed_markers):
                issues.append(
                    ValidationIssue(
                        "material_claim_citation_coverage",
                        "Every material answer claim must carry an available citation or stated-fact alias.",
                    )
                )
    for part in answer.sub_answers:
        if part.behavior == "ANSWERED" and not part.short_answer:
            issues.append(
                ValidationIssue(
                    "empty_sub_answer",
                    "ANSWERED sub-answers require a short answer.",
                )
            )
        if part.behavior in {"ANSWERED", "CLARIFY"}:
            for claim in (*part.short_answer, *part.conditions):
                markers = {match.group(1) for match in CITATION_MARKER.finditer(claim)}
                if not markers or not markers.issubset(allowed_markers):
                    issues.append(
                        ValidationIssue(
                            "material_claim_citation_coverage",
                            "Every material sub-answer claim must carry an available citation or stated-fact alias.",
                        )
                    )
    if answer.regulatory_tag == "IRDAI_CLEAR_OVERRIDE":
        if "policy" not in sources or "regulatory" not in sources:
            issues.append(ValidationIssue("override_citations", "Clear override requires both policy and regulatory sources."))
        if not answer.override_banner or "only to the extent" not in answer.override_banner.casefold():
            issues.append(ValidationIssue("override_banner", "Clear override banner must state the limited extent."))
    if answer.regulatory_tag == "IRDAI_POTENTIAL_CONFLICT" and not answer.human_review_required:
        issues.append(ValidationIssue("potential_conflict_review", "Potential conflict must require human review."))
    if answer.clause_position == "POLICY_SILENCE":
        text = f"{material_text}\n{answer.conditions}"
        if "No governing clause was retrieved from the selected wording." not in text:
            issues.append(ValidationIssue("policy_silence_wording", "Policy silence must use the controlled wording."))
    if answer.regulatory_tag == "NO_APPLICABLE_IRDAI_PROVISION_RETRIEVED":
        text = f"{material_text}\n{answer.conditions}"
        if "No applicable IRDAI provision was retrieved in this check." not in text:
            issues.append(ValidationIssue("regulatory_none_wording", "None-retrieved must use the controlled wording."))
    return issues


def _citation_header(chunk: ChunkRecord) -> str:
    section = chunk.section_path
    clause = chunk.clause_id
    pages = (
        str(chunk.pdf_page_start)
        if chunk.pdf_page_start == chunk.pdf_page_end
        else f"{chunk.pdf_page_start}-{chunk.pdf_page_end}"
    )
    if chunk.source_type == "policy":
        return (
            f"{chunk.product or 'Product not stated'} | {chunk.uin or 'UIN not stated'} | "
            f"{chunk.wording_version or 'Version not stated'} | {section} | {clause} | PDF page {pages}"
        )
    return f"{chunk.product or 'Regulatory document'} | {section} | {clause} | PDF page {pages}"


def render_answer(answer: Answer, chunks_by_id: Mapping[str, ChunkRecord]) -> str:
    issues = validate_answer(
        answer,
        chunks_by_id=chunks_by_id,
        expected_policy_doc_id=answer.policy_identity.get("doc_id"),
        policy_question=bool(answer.policy_identity.get("doc_id")),
        regulatory_retrieval_complete=True,
    )
    if issues:
        raise AnswerValidationError(issues)
    lines = [
        f"Behaviour: {answer.behavior}",
        f"Policy: {', '.join(f'{key}: {value}' for key, value in answer.policy_identity.items()) or 'Not selected'}",
        f"Clause position: {answer.clause_position or 'Not assessed'}",
        f"Regulatory tag: {answer.regulatory_tag or 'Not stated'}",
    ]
    if answer.override_banner:
        lines.extend(["", "REGULATORY OVERRIDE", answer.override_banner])
    lines.extend(["", "Short answer:"])
    lines.extend(f"- {item}" for item in answer.short_answer)
    if answer.conditions:
        lines.extend(["", "Conditions and exceptions:"])
        lines.extend(f"- {item}" for item in answer.conditions)
    if answer.stated_facts_used:
        lines.extend(["", "Stated facts used:"])
        lines.extend(f"- {item}" for item in answer.stated_facts_used)
    if answer.sub_answers:
        lines.extend(["", "Part-by-part answer:"])
        for index, part in enumerate(answer.sub_answers, start=1):
            lines.append(f"{index}. {part.question}: {part.behavior} ({part.reason_code})")
            lines.extend(f"   - {item}" for item in part.short_answer)
            lines.extend(f"   - Condition: {item}" for item in part.conditions)
    if answer.what_could_change:
        lines.extend(["", "What could change this position:"])
        lines.extend(f"- {item}" for item in answer.what_could_change)
    lines.extend(["", "Evidence:"])
    for citation in answer.evidence:
        chunk = chunks_by_id.get(citation.chunk_id)
        if chunk is None:
            raise AnswerValidationError(
                [ValidationIssue("citation_missing", f"Citation {citation.citation_id} has no chunk.")]
            )
        lines.extend(
            [
                f"[{citation.citation_id}] {_citation_header(chunk)}",
                chunk.excerpt_text,
            ]
        )
    lines.extend(["", answer.footer])
    return "\n".join(lines)


def render_audit_note(
    answer: Answer,
    chunks_by_id: Mapping[str, ChunkRecord],
) -> str:
    body = render_answer(answer, chunks_by_id)
    return "\n".join(
        [
            "CLAUSE ASSIST AUDIT NOTE",
            f"Timestamp: {answer.timestamp}",
            f"Corpus version: {answer.corpus_version}",
            f"Index version: {answer.index_version}",
            f"Config profile: {answer.config_profile}",
            "",
            body,
        ]
    )
