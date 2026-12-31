from __future__ import annotations

import hashlib

import pytest

from clause_assist.answering import (
    AnswerValidationError,
    assign_citation_aliases,
    render_answer,
    render_audit_note,
    validate_answer,
    validate_generator_draft,
)
from clause_assist.contracts import (
    Answer,
    ChunkRecord,
    EvidenceReference,
    GeneratorDraft,
    SourceType,
    SubAnswer,
)

FOOTER = "The human TPA and insurer decide the claim."
EXCERPT = "The policy provides the synthetic listed benefit subject to its conditions."


def _chunk(chunk_id: str, source_type: SourceType, doc_id: str) -> ChunkRecord:
    return ChunkRecord(
        chunk_id=chunk_id,
        doc_id=doc_id,
        source_type=source_type,
        document_role="base_retail_health" if source_type == "policy" else "regulatory",
        product="Synthetic Health Cover",
        uin="HDFHLIP00000V000000",
        wording_version="1.0",
        section_path="Benefits > Hospitalisation",
        clause_id="4.1",
        chunk_type="clause",
        pdf_page_start=10,
        pdf_page_end=10,
        excerpt_text=EXCERPT,
        excerpt_hash=hashlib.sha256(EXCERPT.encode()).hexdigest(),
        corpus_version="synthetic-corpus",
        chunking_version="synthetic-v1",
    )


def _evidence(chunk: ChunkRecord, citation_id: str) -> EvidenceReference:
    return EvidenceReference(
        citation_id=citation_id,
        chunk_id=chunk.chunk_id,
        doc_id=chunk.doc_id,
        source_type=chunk.source_type,
        section_path=chunk.section_path,
        clause_id=chunk.clause_id,
        pdf_page_start=chunk.pdf_page_start,
        pdf_page_end=chunk.pdf_page_end,
        excerpt_hash=chunk.excerpt_hash,
    )


def _answer(evidence: list[EvidenceReference]) -> Answer:
    return Answer(
        behavior="ANSWERED",
        reason_code="synthetic-answer",
        policy_identity={"doc_id": "policy-1"},
        clause_position="CLAUSE_POSITION_SUPPORTED",
        short_answer=["The listed benefit may apply subject to the stated conditions [P1]."],
        stated_fact_ids=[],
        stated_facts_used=[],
        evidence=evidence,
        regulatory_tag="IRDAI_APPLICABLE_NO_CONFLICT",
        footer=FOOTER,
        corpus_version="synthetic-corpus",
        index_version="synthetic-index",
        config_profile="local_cpu",
        timestamp="2026-01-01T00:00:00Z",
    )


def test_generator_draft_requires_available_claim_markers_and_limited_override_wording() -> None:
    draft = GeneratorDraft(
        behavior="ANSWERED",
        short_answer=["A supported position [P1]."],
        citation_ids=["P1"],
    )
    assert validate_generator_draft(
        draft,
        available_citation_ids={"P1"},
        available_fact_ids=set(),
    ) == []

    bad_draft = draft.model_copy(
        update={
            "short_answer": ["The claim is approved [P2]."],
            "citation_ids": ["P2"],
            "regulatory_tag": "IRDAI_CLEAR_OVERRIDE",
        }
    )
    codes = {
        issue.code
        for issue in validate_generator_draft(
            bad_draft,
            available_citation_ids={"P1"},
            available_fact_ids=set(),
        )
    }
    assert {"unknown_citation", "final_decision_language", "override_scope_wording"} <= codes


def test_alias_assignment_is_stable_and_separate_by_source() -> None:
    policy = _evidence(_chunk("policy-chunk", "policy", "policy-1"), "old")
    regulatory = _evidence(_chunk("reg-chunk", "regulatory", "reg-1"), "old")
    aliases = assign_citation_aliases([policy, regulatory, policy])
    assert [item.citation_id for item in aliases] == ["P1", "R1", "P2"]


def test_validator_enforces_both_evidence_pools_and_selected_policy() -> None:
    policy = _chunk("policy-chunk", "policy", "policy-1")
    regulatory = _chunk("reg-chunk", "regulatory", "reg-1")
    policy_only = _answer([_evidence(policy, "P1")])
    errors = validate_answer(
        policy_only,
        chunks_by_id={policy.chunk_id: policy},
        expected_policy_doc_id="policy-1",
        policy_question=True,
        regulatory_retrieval_complete=True,
    )
    assert "regulatory_evidence_missing" in {issue.code for issue in errors}

    complete = _answer([_evidence(policy, "P1"), _evidence(regulatory, "R1")])
    errors = validate_answer(
        complete,
        chunks_by_id={policy.chunk_id: policy, regulatory.chunk_id: regulatory},
        expected_policy_doc_id="policy-1",
        policy_question=True,
        regulatory_retrieval_complete=True,
    )
    assert errors == []
    missing_tag = complete.model_copy(update={"regulatory_tag": None})
    errors = validate_answer(
        missing_tag,
        chunks_by_id={policy.chunk_id: policy, regulatory.chunk_id: regulatory},
        expected_policy_doc_id="policy-1",
        policy_question=True,
        regulatory_retrieval_complete=True,
    )
    assert "regulatory_tag_missing" in {issue.code for issue in errors}


def test_renderer_and_audit_note_include_deterministic_citations_and_footer() -> None:
    policy = _chunk("policy-chunk", "policy", "policy-1")
    regulatory = _chunk("reg-chunk", "regulatory", "reg-1")
    answer = _answer([_evidence(policy, "P1"), _evidence(regulatory, "R1")])
    chunks = {policy.chunk_id: policy, regulatory.chunk_id: regulatory}
    rendered = render_answer(answer, chunks)
    assert "[P1] Synthetic Health Cover | HDFHLIP00000V000000 | 1.0 | Benefits > Hospitalisation | 4.1 | PDF page 10" in rendered
    assert EXCERPT in rendered
    assert rendered.endswith(FOOTER)
    audit = render_audit_note(answer, chunks)
    assert audit.startswith("CLAUSE ASSIST AUDIT NOTE\nTimestamp:")
    assert audit.endswith(FOOTER)


def test_renderer_rejects_bad_excerpt_hash_and_prohibited_decision_language() -> None:
    policy = _chunk("policy-chunk", "policy", "policy-1")
    regulatory = _chunk("reg-chunk", "regulatory", "reg-1")
    answer = _answer([_evidence(policy, "P1"), _evidence(regulatory, "R1")])
    bad_policy = policy.model_copy(update={"excerpt_hash": "0" * 64})
    errors = validate_answer(
        answer,
        chunks_by_id={policy.chunk_id: bad_policy, regulatory.chunk_id: regulatory},
        expected_policy_doc_id="policy-1",
        policy_question=True,
        regulatory_retrieval_complete=True,
    )
    assert "excerpt_hash" in {issue.code for issue in errors}

    decision_answer = answer.model_copy(
        update={"short_answer": ["Your claim is approved [P1]."]}
    )
    with pytest.raises(AnswerValidationError):
        render_answer(decision_answer, {policy.chunk_id: policy, regulatory.chunk_id: regulatory})


def test_partial_multi_part_answer_renders_each_behaviour_and_validates_each_answered_claim() -> None:
    policy = _chunk("policy-chunk", "policy", "policy-1")
    regulatory = _chunk("reg-chunk", "regulatory", "reg-1")
    answer = _answer([_evidence(policy, "P1"), _evidence(regulatory, "R1")]).model_copy(
        update={
            "behavior": "CLARIFY",
            "short_answer": [],
            "sub_answers": [
                SubAnswer(
                    question="Does the listed benefit apply?",
                    behavior="ANSWERED",
                    reason_code="evidence-sufficient",
                    short_answer=["The listed benefit may apply [P1]."],
                ),
                SubAnswer(
                    question="Was continuous coverage maintained?",
                    behavior="CLARIFY",
                    reason_code="material-fact-missing",
                ),
            ],
        }
    )
    chunks = {policy.chunk_id: policy, regulatory.chunk_id: regulatory}
    rendered = render_answer(answer, chunks)
    assert "Part-by-part answer:" in rendered
    assert "Does the listed benefit apply?: ANSWERED" in rendered
    assert "Was continuous coverage maintained?: CLARIFY" in rendered

    invalid = answer.model_copy(
        update={
            "sub_answers": [
                answer.sub_answers[0].model_copy(
                    update={"short_answer": ["The benefit may apply without a citation."]}
                )
            ]
        }
    )
    errors = validate_answer(
        invalid,
        chunks_by_id=chunks,
        expected_policy_doc_id="policy-1",
        policy_question=True,
        regulatory_retrieval_complete=True,
    )
    assert "material_claim_citation_coverage" in {issue.code for issue in errors}
