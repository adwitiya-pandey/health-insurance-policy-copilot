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
    corpus_version: str


class ChunkRecord(Contract):
    chunk_id: str
    doc_id: str
    source_type: SourceType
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


class GeneratorDraft(Contract):
    behavior: Behavior
    short_answer: list[str] = Field(default_factory=list)
    conditions: list[str] = Field(default_factory=list)
    citation_ids: list[str] = Field(default_factory=list)
    stated_fact_ids: list[str] = Field(default_factory=list)
    regulatory_tag: RegulatoryTag | None = None


class Answer(Contract):
    behavior: Behavior
    reason_code: str
    policy_identity: dict[str, str] = Field(default_factory=dict)
    clause_position: str | None = None
    override_banner: str | None = None
    short_answer: list[str] = Field(default_factory=list)
    conditions: list[str] = Field(default_factory=list)
    stated_facts_used: list[str] = Field(default_factory=list)
    what_could_change: list[str] = Field(default_factory=list)
    evidence: list[EvidenceReference] = Field(default_factory=list)
    clarification_fields: list[str] = Field(default_factory=list)
    sub_answers: list[dict[str, str]] = Field(default_factory=list)
    regulatory_tag: RegulatoryTag | None = None
    footer: str
    corpus_version: str
    index_version: str
    config_profile: Literal["local_cpu", "colab_t4"]
    timestamp: str


class SessionState(Contract):
    session_id: str
    created_at: str
    last_activity_at: str
    identity_doc_id: str | None = None
    state_version: int = Field(default=0, ge=0)
    facts: dict[str, str] = Field(default_factory=dict)
    answers: list[Answer] = Field(default_factory=list)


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
