from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

SourceType = Literal["policy", "regulatory"]
AuditStatus = Literal["pending", "audited", "rejected"]
DocumentRole = Literal[
    "base_retail_health",
    "standalone_rider_addon",
    "insurer_addendum",
    "group_policy",
    "non_health_out_of_scope",
]
LineOfBusiness = Literal["health", "life", "general", "unknown"]
RegulatoryLob = Literal[
    "health",
    "common",
    "life_out_of_scope",
    "general_property_out_of_scope",
    "outsourcing_sandbox_out_of_scope",
]
Behavior = Literal[
    "ANSWERED",
    "CLARIFY",
    "ABSTAIN",
    "EVIDENCE_ONLY",
    "DECLINE",
    "REDIRECT",
    "SAFE_ERROR",
]
RegulatoryTag = Literal[
    "IRDAI_CLEAR_OVERRIDE",
    "IRDAI_POTENTIAL_CONFLICT",
    "IRDAI_APPLICABLE_NO_CONFLICT",
    "NO_APPLICABLE_IRDAI_PROVISION_RETRIEVED",
]
ClausePosition = Literal[
    "CLAUSE_POSITION_SUPPORTED",
    "CONDITIONALLY_SUPPORTED",
    "POLICY_SILENCE",
    "NOT_ASSESSED",
]
OwnerAuditStatus = Literal["pending", "audited", "rejected"]
OwnerDocumentRole = Literal[
    "base_retail_health",
    "standalone_rider_addon",
    "insurer_addendum",
    "group_policy",
    "non_health_out_of_scope",
]
OwnerLob = Literal["health", "life", "general", "unknown"]
OwnerRegulatoryLob = Literal[
    "health",
    "common",
    "life_out_of_scope",
    "general_property_out_of_scope",
    "outsourcing_sandbox_out_of_scope",
]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class CorpusDocument(Contract):
    doc_id: str
    source_type: SourceType
    filename: str
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    page_count: int = Field(ge=0)
    language: str | None = None
    provenance: str | None = None
    acquisition_date: str | None = None
    product: str | None = None
    uin: str | None = None
    wording_version: str | None = None
    revision_date: str | None = None
    effective_period: str | None = None
    plan_variants: list[str] = Field(default_factory=list)
    optional_covers: list[str] = Field(default_factory=list)
    audit_status: AuditStatus = "pending"
    quarantined: bool = True
    quarantine_reasons: list[str] = Field(default_factory=list)
    document_role: DocumentRole | None = None
    line_of_business: LineOfBusiness = "unknown"
    policy_type_scope: str | None = None
    lob_applicability: RegulatoryLob | None = None
    authority_tier: str | None = None
    mandatory_language: bool | None = None
    superseded_by: str | None = None
    transitional_rule: str | None = None
    text_layer_density: float | None = Field(default=None, ge=0, le=1)
    extraction_defects: list[str] = Field(default_factory=list)
    owner_audit_confirmed: bool = False
    corpus_version: str


class ChunkRecord(Contract):
    chunk_id: str
    doc_id: str
    source_type: SourceType
    audit_status: AuditStatus = "pending"
    quarantined: bool = True
    document_role: str
    lob_applicability: str | None = None
    product: str | None = None
    uin: str | None = None
    wording_version: str | None = None
    variant_applicability: list[str] = Field(default_factory=list)
    optional_cover: list[str] = Field(default_factory=list)
    policy_type_scope: str | None = None
    section_path: str = Field(min_length=1)
    clause_id: str = Field(min_length=1)
    parent_bundle_id: str | None = None
    extraction_method: str = "pdfplumber"
    extraction_version: str | None = None
    clause_title: str | None = None
    chunk_type: str
    pdf_page_start: int = Field(ge=1)
    pdf_page_end: int = Field(ge=1)
    printed_page: str | None = None
    explicit_clause_refs: list[str] = Field(default_factory=list)
    modifies_clause_ref: str | None = None
    defined_terms_present: list[str] = Field(default_factory=list)
    topic_tags: list[str] = Field(default_factory=list)
    standard_code: str | None = None
    excerpt_text: str = Field(min_length=1)
    excerpt_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    authority_tier: str | None = None
    mandatory_language: bool | None = None
    effective_period: str | None = None
    superseded_by: str | None = None
    applicability: str | None = None
    transitional_rule: str | None = None
    corpus_version: str
    chunking_version: str

    @model_validator(mode="after")
    def page_range_is_ordered(self) -> ChunkRecord:
        if self.pdf_page_end < self.pdf_page_start:
            raise ValueError("pdf_page_end must be greater than or equal to pdf_page_start")
        return self


class EvidenceReference(Contract):
    citation_id: str
    chunk_id: str
    doc_id: str
    source_type: SourceType
    section_path: str
    clause_id: str
    pdf_page_start: int = Field(ge=1)
    pdf_page_end: int = Field(ge=1)
    excerpt_hash: str = Field(pattern=r"^[a-f0-9]{64}$")


class SubAnswer(Contract):
    question: str
    behavior: Behavior
    reason_code: str
    short_answer: list[str] = Field(default_factory=list)
    conditions: list[str] = Field(default_factory=list)
    citation_ids: list[str] = Field(default_factory=list)
    stated_fact_ids: list[str] = Field(default_factory=list)


class GeneratorDraft(Contract):
    behavior: Behavior
    short_answer: list[str] = Field(default_factory=list)
    conditions: list[str] = Field(default_factory=list)
    citation_ids: list[str] = Field(default_factory=list)
    stated_fact_ids: list[str] = Field(default_factory=list)
    regulatory_tag: RegulatoryTag | None = None
    sub_answers: list[SubAnswer] = Field(default_factory=list)


class Answer(Contract):
    behavior: Behavior
    reason_code: str
    policy_identity: dict[str, str] = Field(default_factory=dict)
    clause_position: ClausePosition | None = None
    override_banner: str | None = None
    short_answer: list[str] = Field(default_factory=list)
    conditions: list[str] = Field(default_factory=list)
    stated_fact_ids: list[str] = Field(default_factory=list)
    stated_facts_used: list[str] = Field(default_factory=list)
    what_could_change: list[str] = Field(default_factory=list)
    evidence: list[EvidenceReference] = Field(default_factory=list)
    clarification_fields: list[str] = Field(default_factory=list)
    sub_answers: list[SubAnswer] = Field(default_factory=list)
    regulatory_tag: RegulatoryTag | None = None
    human_review_required: bool = False
    footer: str
    corpus_version: str
    index_version: str
    config_profile: Literal["local_cpu", "colab_t4"]
    timestamp: str


class ChatFact(Contract):
    fact_id: str
    field_name: str
    value: str
    source_turn_id: str


class SessionAnswer(Contract):
    answer_id: str
    answer: Answer
    stated_facts_used: dict[str, str] = Field(default_factory=dict)
    superseded: bool = False


class SessionTurn(Contract):
    turn_id: str
    role: Literal["agent", "assistant"]
    text: str
    created_at: str
    request_id: str | None = None


class OwnerAuditCandidate(Contract):
    doc_id: str
    source_type: SourceType
    filename: str
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    candidate_product: str | None = None
    candidate_uins: list[str] = Field(default_factory=list)
    candidate_duplicate_uins: list[str] = Field(default_factory=list)
    candidate_uin_scope: Literal["retail_ip", "group_gp", "both", "none_or_unknown"] = "none_or_unknown"
    candidate_wording_version: str | None = None
    candidate_effective_period: str | None = None
    proposed_document_role: DocumentRole | None = None
    proposed_lob: LineOfBusiness = "unknown"
    blank_page_numbers: list[int] = Field(default_factory=list)
    evidence_pages_scanned: list[int] = Field(default_factory=list)
    candidate_notes: list[str] = Field(default_factory=list)
    owner_reviewed: bool = False
    owner_confirmed_doc_id: str | None = None
    owner_confirmed_product: str | None = None
    owner_confirmed_uin: str | None = None
    owner_confirmed_wording_version: str | None = None
    owner_confirmed_effective_period: str | None = None
    owner_confirmed_document_role: OwnerDocumentRole | None = None
    owner_confirmed_line_of_business: OwnerLob | None = None
    owner_confirmed_policy_type_scope: str | None = None
    owner_confirmed_lob_applicability: OwnerRegulatoryLob | None = None
    owner_confirmed_authority_tier: str | None = None
    owner_confirmed_mandatory_language: bool | None = None
    owner_confirmed_audit_status: OwnerAuditStatus | None = None
    owner_confirmed_quarantined: bool | None = None


class SessionState(Contract):
    session_id: str
    created_at: str
    last_activity_at: str
    identity_doc_id: str | None = None
    state_version: int = Field(default=0, ge=0)
    facts: dict[str, str] = Field(default_factory=dict)
    chat_facts: list[ChatFact] = Field(default_factory=list)
    answers: list[SessionAnswer] = Field(default_factory=list)
    turns: list[SessionTurn] = Field(default_factory=list)


class EvaluationCase(Contract):
    case_id: str
    slice: Literal[
        "silver_dev",
        "silver_holdout",
        "golden_dev",
        "golden_confirm",
        "retrieval",
        "smoke",
        "benchmark",
    ]
    expected_behavior: Behavior
    expected_doc_id: str | None = None
    expected_clause_id: str | None = None
    expected_pdf_page: int | None = Field(default=None, ge=1)


class GoldenReference(Contract):
    identifier_kind: Literal["filename", "uin"]
    identifier_value: str = Field(min_length=1)
    section_path: str = Field(min_length=1)
    clause_id: str = Field(min_length=1)
    pdf_page: int = Field(ge=1)


class GoldenMappingResult(Contract):
    status: Literal["mapped", "quarantined_zero_match", "quarantined_multiple_matches", "quarantined_not_audited", "quarantined_reference_missing"]
    doc_id: str | None = None
    chunk_ids: list[str] = Field(default_factory=list)
    candidate_doc_ids: list[str] = Field(default_factory=list)
    reason: str | None = None


class JudgeInput(Contract):
    case_id: str = Field(min_length=1)
    input_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    case_payload: dict[str, object]


class JudgeBatchManifest(Contract):
    run_id: str
    dataset_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    config_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    judge_prompt_version: str
    case_ids: list[str]
    input_hashes: dict[str, str]
    created_at: str


class JudgeOutput(Contract):
    case_id: str = Field(min_length=1)
    input_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    passed: bool
    score: float = Field(ge=0, le=1)
    rationale: str
