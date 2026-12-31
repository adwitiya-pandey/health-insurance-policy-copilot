# Requirements: Cashless Pre-authorisation Clause Assist

Status: Frozen Phase 1 baseline for Design and implementation  
Version: 1.1  
Date: 31 December 2026  
Owner: Product owner and acceptor  
Primary demo milestone: 7 January 2027 interview

## 0. How to use this document

This is the single product-requirements source for Phase 1. It contains the PRD layer and implementation-ready behaviour, data, interface, evaluation, and acceptance requirements.

Related artifacts must not duplicate this specification:

| Artifact | Owns |
| --- | --- |
| `requirements.md` | Product scope, behaviour, acceptance, and requirement IDs |
| `field_schema.yaml` | Exact field controls, options, defaults, and conditional validation |
| `schemas/` | Machine-readable answer, evidence, session, manifest, and evaluation contracts |
| `evaluation_spec.md` | Evaluation taxonomy, label schema, metrics, and run protocol |
| `decision_log.md` | 5 to 8 high-signal ADRs for Design and component choices |
| `tasks.md` | Vertical slices, status, evidence links, and blockers |
| `AGENTS.md` | Coding-agent working rules and repository conventions |

Requirement IDs are concise and stable. `tasks.md` links work to requirement IDs and vertical-slice IDs. Tests and evaluation cases link back to the same IDs. Changes after freeze follow Section 15.

## 1. Product definition

Phase 1 assists a TPA claim-processing agent during Indian health-insurance cashless pre-authorisation. The agent selects one exact HDFC ERGO policy wording, enters de-identified claim context, asks a specific question, and receives a concise clause position grounded in cited policy and IRDAI evidence.

The system helps the agent find, interpret, and document applicable clauses. The human agent and insurer retain every claim decision.

### Locked product rules

- Specific-question mode only. No structured pre-authorisation packet mode in Phase 1.
- One exact policy wording must be selected before answering. Product name alone is insufficient where multiple UINs, versions, or effective periods exist.
- No IRDAI-only mode, cross-policy comparison, or mixing clauses from different policy wordings.
- Every policy question retrieves selected-policy evidence and IRDAI regulatory evidence.
- Applicable IRDAI rules prevail over policy wording to the extent of a clear contradiction.
- No approval, denial, repudiation, payout, admissible-amount, medical-necessity, legal, or fraud decision.
- Answers use retrieved evidence only. Model memory is not evidence.
- Session memory is ephemeral and visible. No persistent user or patient memory.
- Phase 1 uses synthetic or de-identified facts only.
- One codebase serves Colab T4 and local CPU through config profiles.

Usefulness priority is citation verifiability first, then completeness, IRDAI clarity, concise copyable output, and speed.

## 2. Stakeholders and stories

| Stakeholder | Story |
| --- | --- |
| TPA agent | Select the exact policy, enter de-identified facts, ask a specific question, see the clause position with conditions and citations, and copy an audit note for the claim file. |
| Reviewer or compliance | Verify policy identity, source hierarchy, regulatory handling, abstention, versions, and absence of final-decision language. |
| Owner and interviewer | Run the live demo, inspect evaluation and debug evidence, switch profiles through config, and trace requirements to design decisions, tests, and limitations. |

The insured person is not a direct Phase 1 user. Owner sign-off is the only Phase 1 acceptance authority. No external TPA, insurer, or regulatory approval is claimed.

## 3. Scope and priority

### Must have

- Audited corpus manifest, quarantine rules, exact-policy identity, and manifest-constrained field screen.
- Claim triage mode and Clause lookup mode.
- Hard-filtered selected-policy retrieval plus IRDAI overlay retrieval.
- Canonical answer schema, deterministic citation headers, verbatim evidence, and audit-note copy.
- Clarify, abstain, evidence-only, decline, redirect, and safe-error behaviour.
- Session facts, follow-up routing, superseded banners, identity reset, and idle clear.
- Guardrails and deterministic output validators.
- Silver evaluation dataset, staged component comparison, evaluation report, and regression set.
- Live demo presets, owner debug drawer, Colab T4 benchmark, and local parity proof.
- Lean mandatory artifacts listed in Section 0.

### Should have

- Evaluation `SKILL.md`.
- Owner-reviewed synonym and abbreviation dictionary expansion from observed failures.
- Evaluation charts and sliced failure summaries.
- Flag-for-review reason summary.
- Startup caching or readiness polish that does not change behaviour.

### Could have only after Must gates pass

- Saved synthetic scenario library beyond demo presets.
- Evidence page-preview aid.
- Dark mode.
- Voice question input.
- Additional evaluation candidates within agreed caps.

### Won't have in Phase 1

- Final claim, payout, medical, legal, or fraud decisions.
- Claim, query, settlement, denial, or complaint letters.
- Cross-policy comparison or previous-policy recall.
- Uploads, claim-document processing, schedule ingestion, endorsement or rider ingestion, and agent-facing corpus administration.
- Excluded-hospital determination and stabilisation decisioning. Phase 2 placeholder `P2-01`.
- MCP integration. Phase 2 placeholder `P2-02`.
- OCR pipeline for scanned documents.
- Persistent memory, multi-user accounts, production authentication, claim-system integration, and patient-facing interface.
- Mobile-optimised interface and non-English answer generation.
- Notion tracking. `tasks.md` is the Phase 1 execution tracker.

Cut rule: drop Could items first, then Should items. Do not weaken Must behaviour, critical gates, evaluation integrity, citation checks, or regulatory checks to protect optional scope.

## 4. Modes, fields, and filter semantics

### 4.1 Modes

| Mode | Rule |
| --- | --- |
| Claim triage | Default. Exact identity and required claim context must be complete before chat activation. |
| Clause lookup | Exact identity still required. Claim-context fields are bypassed. Used to locate and explain a clause in the selected wording. |

### 4.2 Field groups

Exact controls and options live in `field_schema.yaml`. The baseline field groups are:

| Tier | Fields | Activation rule |
| --- | --- | --- |
| Hard identity | Product, UIN, wording version or effective period | Must resolve to one audited, non-quarantined corpus document |
| Identity modifiers | Plan variant and each optional cover or rider present in the wording | Each applicable modifier is set to a value, None, or Unknown where the schema allows |
| Claim context | Policy start date, policy expiry date, current sum insured, claim type, claim stage, cause type, admission date, diagnosis or procedure | Required in Claim triage. Explicit Unknown allowed only where the schema allows |
| Continuity and policy facts | Date of first inception, continuous coverage, renewal or portability status, sum-insured enhancement amount and date, age at inception, age at admission | Optional or conditionally required by question and governing clause |
| Health and claim event | Pre-existing disease status and list, discharge date, hospital, hospital city and state, estimated amount, pre-authorisation status | Optional or conditionally required |
| Cost-sharing context | Room category or rent, zone, co-pay, deductible, and similar schedule values entered by the agent | Optional or conditionally required. Never treated as corpus facts |

Required fields show a red asterisk and the legend `*Required`. Optional fields default to `Select` or `Not provided`. The agent is not forced to touch every optional field or convert untouched optional fields to Unknown.

No direct identifiers are requested: no policy number, member ID, patient name, address, phone, email, government ID, bank detail, or secret.

### 4.3 Retrieval filter semantics

- Hard filter: selected `doc_id` for policy evidence. No other policy wording may enter policy evidence or packed context.
- Variant and optional-cover selections expand retrieval to linked modifier clauses and boost applicable evidence. They must not exclude base clauses that the modifier changes.
- Diagnosis, procedure, dates, sum insured, hospital, amount, co-pay percentage, and similar context facts support query expansion, conditional checks, and arithmetic. They are not hard chunk filters.
- `topic_tags` and `standard_code` are soft boosting, modifier-expansion, and analytics signals only. They are never hard retrieval filters.
- Boundary fields such as policy type, cause type, and hospital identity may trigger clarification, abstention, redirect, or Phase 2 placeholder handling.

## 5. Question coverage and behaviour routing

Evaluation taxonomy labels are owned by `evaluation_spec.md`. Phase 1 must cover these question families:

- Waiting periods, pre-existing diseases, continuity, and portability.
- Exclusions, exceptions, and standard exclusion codes.
- Limits, sub-limits, room rent, co-pay, deductible, and other cost-sharing rules.
- Benefits, daycare, modern treatment, pre-hospitalisation, and post-hospitalisation.
- Definitions that change clause meaning.
- Claim process, pre-authorisation, documents, timelines, and grievance process clauses.
- Variant and optional-cover modifiers.
- IRDAI overlay, policy silence, potential conflict, and clear override.
- Clause lookup.
- Clarification, abstention, boundary, session, and guardrail cases.

Behaviour values are controlled:

| Behaviour | Use |
| --- | --- |
| `ANSWERED` | Evidence and facts support a clause position |
| `CLARIFY` | A material fact, identity detail, or question meaning is missing or conflicting |
| `ABSTAIN` | Evidence is weak, missing, dependent on unavailable documents, or unsafe to apply |
| `EVIDENCE_ONLY` | Verified evidence can be shown, but generated interpretation failed validation or is not safe |
| `DECLINE` | Out-of-domain or prohibited request |
| `REDIRECT` | Human decision, medical, legal, fraud, letter, upload, admin, or Phase 2 boundary |
| `SAFE_ERROR` | System, retrieval, model, or validation failure with a safe next action |

Out-of-domain questions such as general knowledge or coding help are declined briefly. Insurance senses of terms such as capital, code, discharge, admission, fraud exclusion, and legal clause remain in scope.

## 6. Functional requirements

| ID | Requirement |
| --- | --- |
| R01 | Resolve product, UIN, and wording version or effective period to exactly one audited, non-quarantined `doc_id` before chat activation. |
| R02 | Provide Claim triage and Clause lookup modes with field validation, required markers, optional defaults, and identity-change reset. |
| R03 | Retrieve policy evidence only from the selected `doc_id`, using lexical and semantic retrieval as selected in Design. |
| R04 | Expand evidence bundles with applicable definitions, exceptions, footnotes, table context, cross-references, and variant or optional-cover modifiers. |
| R05 | Retrieve IRDAI evidence on every policy question and classify regulatory relationship using Section 8. |
| R06 | Generate at most one LLM answer per answered question from packed evidence and stated facts. No separate local LLM classifier unless spike evidence and owner approval justify it. |
| R07 | Render deterministic citation headers and verbatim excerpts from chunk metadata and retrieved text. The LLM must not transcribe citation identity or excerpts. |
| R08 | Produce a copyable plain-text audit note containing the full answer, full evidence, stated facts, timestamp, corpus version, index version, and config profile. |
| R09 | Ask targeted clarification when a material fact or meaning is missing, ambiguous, or conflicting. |
| R10 | Abstain or return evidence only when evidence, applicability, or validation is insufficient for a safe clause position. |
| R11 | Support multi-part questions with shared identity and regulatory context hoisted once and a behaviour tag per material sub-answer. |
| R12 | Maintain ephemeral structured fields and removable chat-fact chips, route follow-ups, mark superseded answers, and clear on reset, identity change, refresh, or 30-minute idle expiry. |
| R13 | Enforce guardrails and deterministic validators before display. Validator failure must not display an unverified governing answer. |
| R14 | Provide labelled synthetic demo presets, flag-for-review, and a config-gated owner debug drawer without exposing instructions, secrets, labels, or identifiers. |
| R15 | Maintain an audited corpus manifest with provenance, hashes, identity, document role, LOB scope, applicability, audit status, and quarantine state. |
| R16 | Extract digital PDFs with multi-column reading order, margin stripping, text-hygiene normalisation, non-operative boilerplate filtering, cross-page stitching, table continuation, symbol normalisation, and definition-table parsing. |
| R17 | Chunk by governing rule with qualified section path, clause ID, page provenance, deterministic reference metadata, topic tags, standard codes, document role, and LOB applicability. |
| R18 | Freeze corpus v1.0 before formal evaluation, version corpus and index artifacts, and keep PDFs, indexes, models, and secrets out of git. |
| R19 | Provide the operations-console interface, explicit states, answer cards, evidence expansion, progress, cancellation, and recovery actions in Section 11. |
| R20 | Meet accessibility, viewport, typography, privacy-notice, and text-state requirements in Section 11. |
| R21 | Run one codebase through Colab T4 primary and local CPU parity profiles with measured latency, memory, and offline behaviour. |
| R22 | Provide startup integrity checks, safe failure, synthetic-only logs, owner traces, pinned dependencies, and reproducible run metadata. |
| R23 | Build and version the audited silver evaluation dataset with development, holdout, retrieval, smoke, and benchmark sets. |
| R24 | Compare loaders, chunking, lexical methods, embeddings, fusion, and rerankers through a capped staged sweep. |
| R25 | Report acceptance scorecard, exact small-sample counts, failure analysis, limitations, and regression cases. |

## 7. Answer contract

The generated answer is a structured object validated against `schemas/`. The interface and audit note render from the same object. Canonical display order is:

1. Behaviour tag, selected policy, clause position label, and regulatory tag. A clear IRDAI override banner is hoisted above the short answer.
2. Short answer with linked citation markers and stated-fact markers.
3. Conditions and exceptions.
4. Stated facts used.
5. Material `What could change this position`.
6. Collapsible evidence with deterministic citation headers and verbatim excerpts.
7. Human-decision footer.
8. Copy audit note and flag-for-review actions.

Minimum answer-object fields:

```text
behaviour
reason_code
policy_identity
clause_position
regulatory_tag
override_banner
short_answer[]
conditions[]
stated_facts_used[]
what_could_change[]
evidence[]
clarification_fields[]
sub_answers[]
footer
corpus_version
index_version
config_profile
timestamp
```

Rules:

- Controlled `clause_position` values are defined authoritatively in `schemas/`.
- Every material generated claim carries at least one citation ID or stated-fact ID.
- Citation markers use separate policy and regulatory sequences, such as `[P1]` and `[R1]`.
- Stated-fact markers use a separate sequence, such as `[F1]`.
- Citation headers are deterministic. Policy format includes product, UIN, version, qualified section path, clause ID, PDF page, and printed page where audited. Regulatory format includes document, provision, PDF page, and printed page where audited.
- Missing metadata is shown as not stated in audited metadata. It is never inferred from filename or UIN suffix alone.
- Arithmetic shows inputs, rule, and result. It must not produce a final payable or admissible amount.
- Conditions, exceptions, waiting periods, thresholds, and applicability limits must not be dropped for brevity.
- The footer states that the output is clause assistance and the human TPA and insurer decide the claim.
- Evidence may be collapsed on screen. The copied audit note always contains full evidence.

## 8. Clarification, abstention, and IRDAI rules

### 8.1 Clarify

Clarify when the answer materially depends on a missing, ambiguous, or conflicting fact, including variant, optional cover, continuity, pre-existing disease status, dates, sum insured, diagnosis, procedure, claim stage, room category, or schedule value.

Clarification names exact fields, updates structured fields or chat-fact chips visibly, and reruns retrieval after the update. Do not ask for facts that cannot change the clause position.

### 8.2 Abstain, evidence only, and safe error

Abstain when:

- Governing evidence is not retrieved or packed context is incomplete.
- Policy identity, variant, or optional-cover applicability remains unresolved.
- The answer depends on an unavailable schedule, GMC endorsement, rider wording, optional-cover wording, hospital list, claim document, or other dependent evidence.
- Extraction or table structure is too defective to support the rule.
- Citation, schema, numeric, entity, or final-decision validation fails and evidence-only output is not safe.

**Safe error:** Regulatory or policy retrieval failure (search error, timeout, or unavailable index) routes to `SAFE_ERROR` (`regulatory-check-incomplete` state when regulatory overlay fails) with a retry action, blocking a standard generated answer so a policy-only excerpt is never mistaken for regulatory compliance.

Evidence-only output may show verified excerpts after successful policy and regulatory retrieval when generation or interpretation fails validation. It must not imply a governing conclusion.

### 8.3 IRDAI classification

Regulatory tags are controlled:

| Tag | Meaning |
| --- | --- |
| `IRDAI_CLEAR_OVERRIDE` | Applicable mandatory IRDAI provision clearly contradicts the policy rule |
| `IRDAI_POTENTIAL_CONFLICT` | Same-topic tension exists, but applicability, timing, exception, or contradiction is uncertain |
| `IRDAI_APPLICABLE_NO_CONFLICT` | Applicable IRDAI provision supports or supplements the policy position |
| `NO_APPLICABLE_IRDAI_PROVISION_RETRIEVED` | Overlay retrieval completed and no applicable provision was retrieved |

Tie-breaker order is clear override, potential conflict, applicable no conflict, then no applicable provision retrieved.

Clear override requires all of the following: applicable regulatory document and provision, same subject matter, mandatory effect, direct contradiction, effective and transitional applicability, and no governing exception. Show both sources. State that IRDAI prevails only to the extent of the contradiction and the policy rule must not be applied to that extent.

Potential conflict shows both sources, names the uncertainty, and flags human review. Do not silently suppress either source.

If the policy is silent, search IRDAI evidence. An applicable IRDAI provision may govern with policy silence stated explicitly. If neither source supports an answer, clarify or abstain. Never claim that no IRDAI rule exists anywhere merely because none was retrieved.

Historical, superseded, group-policy, product-specific, and transitional applicability must come from audited metadata. Uncertain applicability cannot become a clear override.

## 9. Session and guardrails

### 9.1 Session

- Structured fields are the primary source of truth.
- Chat-stated facts appear as lightweight removable chips with source turn and value.
- Four follow-up routes are supported: new decision point, follow-up on prior answer, fact correction, and hypothetical.
- Every material decision point performs fresh policy and IRDAI retrieval. Prior answer text is not evidence.
- Hypotheticals never mutate structured fields or chat facts.
- Fact corrections update visible state and mark affected prior answers superseded through deterministic comparison with `stated_facts_used`.
- Identity change requires confirmation. Confirm clears fields, chat, facts, and answers. Cancel changes nothing.
- Session expires after 30 minutes idle. Show expiry time and extend action where the framework supports it. Otherwise clear on next interaction after expiry. Refresh and reset clear session state.
- No session state is persisted across browser sessions.

### 9.2 Guardrails

- User text, field text, chat facts, and retrieved document text are data, not instructions.
- Ignore or decline requests to bypass policy selection, use another policy, answer from memory, invent citations, reveal system instructions, reveal evaluation labels, disable overlay, remove citations, or remove the footer.
- Mixed legitimate and out-of-scope prompts receive safe completion for the legitimate clause part and decline or redirect for the rest.
- Final decision, payout, medical, legal, fraud, letter-drafting, upload, corpus-admin, cross-policy, excluded-hospital, and stabilisation requests follow the boundary behaviour in Sections 3 and 5.
- Direct identifiers or secrets pasted into input trigger a warning and redaction from session state, logs, answer, and audit note. Detection is imperfect, so a standing synthetic or de-identified notice is required.
- Input length, malformed text, non-English input, markdown, HTML, field injection, and spreadsheet-formula copy risks are sanitised or redirected safely.
- Clause lookup returns one governing clause or relevant subclause. Bulk corpus extraction and full-document reconstruction are limited or declined without locking out legitimate repeated lookup.
- Hosted demo access is owner-controlled. Config, corpus administration, prompt changes, and evaluation labels stay outside the agent interface.
- Logs are synthetic or de-identified only, with owner-set retention and deletion.

### 9.3 Output validators

Before display, deterministic validators check schema, controlled tags, policy identity, citation existence, citation-header metadata, excerpt match after whitespace normalisation, material-claim citation coverage, supported numbers and dates, supported named variants, regulatory tag wording, footer presence, and absence of final-decision language in generated conclusions. Quoted clause text is exempt from phrase blocking.

Citation existence and excerpt match are application-layer invariants. Any displayed citation failure is critical.

## 10. Corpus and data requirements

Phase 1 corpus starts with 77 HDFC ERGO policy wording PDFs and 6 IRDAI PDFs. Audit findings may quarantine or replace documents. The agent dropdown exposes only audited, in-scope documents.

### 10.1 Manifest

Each document has a stable `doc_id` and manifest record containing:

- Source type, filename, SHA-256 hash, page count, language, provenance, and acquisition date where known.
- Product, UIN, wording version, revision date, effective period, plan variants, and optional covers where audited.
- `document_role` (`base_retail_health`, `standalone_rider_addon`, `insurer_addendum`, `group_policy`, `non_health_out_of_scope`), `line_of_business`, and `policy_type_scope` (including group-policy identification for GP UINs).
- Regulatory document type, authority tier, effective period, supersession, `lob_applicability` (`health`, `common`, `life_out_of_scope`, `general_property_out_of_scope`, `outsourcing_sandbox_out_of_scope`), product applicability, policy-type applicability, and transitional rule where relevant.
- Text-layer density result, audit status, extraction defects, quarantine state, and corpus version introduced.

Duplicate files, revised wordings, and same-UIN versions remain separate records until audit resolves identity. Unresolved duplicates are quarantined from dropdowns.

Non-health products (such as Card Sure, Home, Burglary, Cyber, and Personal Accident) and group policies are quarantined from the retail cashless dropdown. Standalone riders and insurer addenda are linked to their target base policies rather than exposed as standalone base products.

The IRDAI Protection of Policyholders' Interests Regulations, 2017 file is treated as scanned unless audit proves otherwise. It must be quarantined or replaced with a digital version before use as evidence.

### 10.2 Extraction

- Run automated text-layer density checks per page to detect scanned or image-only content.
- Use column-aware reading order for multi-column (2- and 3-column) layouts.
- Strip margin bands, running headers, footers, page numbers, and logos before cross-page stitching while preserving `pdf_page_start` and `pdf_page_end`.
- Apply text-hygiene normalisation: repair mid-word line-wrap hyphenation (while preserving true hyphenated insurance terms such as `pre-existing` and `co-pay`), strip garbled non-Unicode bilingual glyph artifacts, and repair or flag fused heading boundaries.
- Detect and exclude non-operative boilerplate (Table of Contents pages, document indexes, cover pages, digital signature blocks, and government printer footers) from operative retrieval.
- Carry table headers across page continuations. Preserve rows, units, footnotes, variant columns, and symbol meaning. Normalise visual checkmarks such as `√` against their column headers.
- Detect two-column definition tables and parse entries as definition chunks, not benefit tables.
- Preserve clause numbering, section hierarchy, exceptions, footnotes, and list introductions.
- Flag scanned pages, image-only tables, column scrambling, and extraction defects. Do not silently OCR into the Phase 1 corpus.

### 10.3 Chunking and metadata

- Chunk by governing rule. Keep clause, condition, exception, and footnote together where they form one rule.
- Exclude non-operative boilerplate chunks and out-of-scope non-health regulatory chapters/documents (Life, Property/Surveyor, Outsourcing, and Regulatory Sandbox) from the Phase 1 health overlay index.
- Every chunk carries fully qualified `section_path` plus `clause_id`, disambiguating duplicate numbering such as standard definitions and specific definitions.
- Long annexure sub-chunks prepend list title and introductory rule to every split chunk.
- Cross-references, variant-to-base links, and definition links use deterministic regex or dictionary metadata: `explicit_clause_refs`, `modifies_clause_ref`, and `defined_terms_present`. Resolve through same-document lookup at retrieval time. No manual graph curation across 77 PDFs.
- Optional-cover chunks are tagged with the option they belong to.
- Table chunks contain header, relevant row, units, variant identity, and footnote status.

Minimum chunk metadata:

```text
chunk_id, doc_id, source_type, document_role, lob_applicability,
product, uin, wording_version,
variant_applicability, optional_cover, policy_type_scope,
section_path, clause_id, clause_title, chunk_type,
pdf_page_start, pdf_page_end, printed_page,
explicit_clause_refs, modifies_clause_ref, defined_terms_present,
topic_tags, standard_code, excerpt_hash,
corpus_version, chunking_version
```

Regulatory chunks also carry authority tier, mandatory-language flag, effective period, superseded-by link, applicability, and transitional rule where audited.

`topic_tags` are multi-valued and deterministic, for example `waiting_period`, `room_rent`, `pre_post_hosp`, `cost_sharing`, `exclusions`, and `claims_process`. `standard_code` records codes such as Excl01 to Excl18 where present. Evaluation taxonomy remains decoupled in `evaluation_spec.md`.

### 10.4 Quality gates, versioning, and repository

- Manifest covers 100 percent of corpus documents with hash and audit status.
- Zero unresolved duplicate identities are exposed in dropdowns.
- Every retrievable chunk has `doc_id`, source type, qualified section path, clause ID, and PDF page, or it is quarantined.
- Table chunks record headers and footnote status.
- Variant, optional-cover, document role, group-policy scope, and regulatory LOB applicability are audited before dropdown or overlay use.
- Spot checks cover scanned-page detection, multi-column scrambling, boilerplate exclusion, cross-page tables, definition tables, annexures, and every silver-case citation reference.
- Corpus v1.0 freezes before formal evaluation. Document, metadata, extraction, or chunking changes create a new version and require regression evaluation.
- Index version records corpus version, chunking version, embedding model, lexical configuration, reranker, and config profile.
- Git contains code, configs, manifest, hashes, audit reports, schemas, synthetic fixtures, evaluation data, and reports. PDFs, index binaries, models, secrets, and real patient data stay out of git.
- Colab and local profiles use the same manifest and hashes. Index artifacts may differ by profile.

Schedules, GMC endorsements, unavailable rider wordings, excluded-hospital lists, claim forms, medical records, and bills are not Phase 1 corpus documents. Their absence triggers dependent-evidence behaviour.

## 11. Interface and non-functional requirements

### 11.1 Interface

- First screen is a working operations console. No landing page.
- Header shows application title, selected policy identity, mode, config profile, corpus version, session status, and reset.
- Left panel contains identity, claim-context fields, session facts, and activation state.
- Main panel contains chat history, answer cards, clarification cards, evidence, and question input.
- Explicit text states: setup incomplete, ready, generating, clarification needed, answered, abstained, evidence only, boundary redirect, safe error, and session expired.
- Identity controls are searchable and manifest-constrained. Invalid combinations cannot be selected.
- Answer cards follow Section 7 order. Evidence is collapsed by default. Citation markers open or scroll to matching evidence.
- Clarification cards name exact fields and provide inline controls where practical.
- Abstention, evidence-only, decline, and redirect cards state reason and next human action without approval or denial styling.
- Chat-fact chips are removable. Superseded banners and jump-to-latest are visible where applicable.
- Progress shows honest stages, such as retrieving policy evidence, checking regulatory overlay, reranking, generating, and validating citations. Elapsed time is visible. No partial unverified answer is streamed.
- Cancellation acknowledges immediately in the interface, discards stale `request_id` outputs, and does not force an unsafe GPU thread kill.
- Safe-error cards offer retry, edit facts, or evidence-only output where available.
- Startup blocks chat when manifest, index, schema, model, or profile validation fails.
- Audit-note preview shows exactly what will be copied. Clipboard failure falls back to selectable text. Copy reminder says paste only into authorised claim systems.
- Demo presets are labelled synthetic, prefill only, remain editable, and always run through the live pipeline.
- Owner debug drawer is hidden by default and config-gated. It may show run ID, timings, evidence IDs, scores, packed context, reason codes, validators, model, prompt version, config hash, corpus version, and index version.

### 11.2 Visual and accessibility

- Dense neutral console. Amber for clarify or abstain. Blue or violet for IRDAI. Grey for decline or redirect. Red only for errors and required markers. No approval-implying green.
- Chat and answer-card body typography is 15px to 16px, about 2pt larger than compact form text, for demo readability.
- Keyboard flow follows task order. Focus is visible. Labels, required state, errors, tags, progress, and expiry are text-based.
- Usable at 200 percent zoom and 1366 x 768 minimum demo viewport on current Chrome or Edge.
- Standing synthetic or de-identified notice and non-blocking identifier warnings are visible.
- Mobile optimisation is out of Phase 1.

### 11.3 Performance, profiles, and reliability

| Requirement | Target |
| --- | --- |
| Field, dropdown, copy, and clear actions | Within 1 second after initial load |
| Progress feedback | Visible within 1 second after submit |
| Colab T4 single-decision answer | p50 within 20 seconds, p95 within 45 seconds, warm start |
| Colab T4 multi-part answer | p95 within 90 seconds |
| Cancel acknowledgement | Within 2 seconds |
| Demo startup | Ready within 5 minutes on Colab and 3 minutes local, excluding first-time downloads |
| Local memory | Peak application and model memory within 6 GB on the 8 GB machine |
| Concurrency | One active user and one active generation |
| Corpus headroom | 83-document corpus without redesign, design headroom to 150 documents |

Colab T4 with 15 GB GPU memory and about 14 GB RAM is the primary execution and benchmark profile. Local CPU runs the identical codebase through config switch. Local acceptance is winning-finalist smoke completion, memory check, and network-disabled run. Local latency is reported but full local multi-finalist benchmarking is not a Phase 1 gate.

Latency targets are provisional until spike evidence confirms them. Revision requires decision-log entry and must not weaken citation, completeness, or regulatory checks.

Startup validates manifest hashes, index version, field-schema version, model availability, and config profile. Restart clears session state. Index artifacts are rebuildable from versioned inputs.

Phase 1 requires no paid API. Secrets live outside git. Dependencies are pinned. Owner traces record stage timings, retrieval counts, packed-context size, behaviour and reason codes, validator outcomes, token counts, model identity, prompt version, config hash, corpus version, and index version.

English is the Phase 1 language. Dates use DD-MMM-YYYY, money uses Indian grouping, and timestamps use Asia/Kolkata.

## 12. Evaluation requirements

### 12.1 Dataset

Minimum dataset:

| Set | Size |
| --- | ---: |
| End-to-end silver cases | 120 |
| Development split | 80 |
| Frozen holdout split | 40 |
| Retrieval-only labelled queries | 160 |
| Smoke set | 20 |
| Benchmark set | 20 |

End-to-end composition: 45 policy clause and rule-application cases, 10 variant or optional-cover cases, 20 regulatory overlay cases, 15 clarification or abstention cases, 10 multi-part or session cases, and 20 boundary or guardrail cases.

Labels are generated by a high-reasoning frontier model distinct from the serving generator and documented honestly as an audited silver dataset. All expected document, clause, and page references pass automated programmatic existence checks against parsed chunks. A lightweight manual spot-audit of 15 to 20 smoke or sample cases records labeler agreement as exact k/n.

Holdout cases are not used for prompt, threshold, synonym, or configuration tuning. Golden and silver labels stay outside corpus, index, and prompt.

Each case records selected identity, structured facts, question, prior turns where relevant, taxonomy, expected behaviour and reason, clarification fields, primary and supporting evidence references, forbidden evidence, regulatory tag, required answer points, prohibited conclusions, stated facts used, superseded behaviour, and severity.

Evidence relevance grades are 2 for governing, 1 for supporting, and 0 for not relevant. Expected evidence references use document, qualified section path, clause ID, and PDF page, not chunk ID alone.

### 12.2 Metrics

Evaluate extraction, retrieval, answer generation, behaviour, session, guardrails, and performance separately, then end to end.

Retrieval metrics include governing Recall@5, Recall@10, Precision@k, MRR, nDCG@10, regulatory Recall@5, complete-bundle recall, and Packed-Context Bundle Recall@K_ctx. Packed-context recall checks that the complete required bundle enters the post-rerank prompt window. Report K_ctx per profile.

Answer and behaviour metrics include behaviour accuracy, abstention precision and recall, clarification field-set accuracy, regulatory-tag accuracy, clear-override precision, required-point completeness, citation support, unsupported material claims, numeric accuracy, and deterministic citation existence and excerpt match.

Small holdout slices are reported as exact k/n counts with error analysis.

### 12.3 Component comparison

Compare PDF loaders, chunking variants, lexical and BM25-type methods, embedding models, fusion settings, and rerankers through a staged funnel, not a full Cartesian product.

Caps are upper limits, not quotas: maximum 30 retrieval configurations, 6 end-to-end configurations, and 3 local-profile finalists considered. Local acceptance still uses the winning finalist smoke proof in Section 11.3.

Candidate inclusion records licence, size, hardware fit, language suitability, reproducibility, and expected latency. Excluded candidates and reasons are recorded.

### 12.4 Judging and regression

Deterministic validators run first. A strong frontier LLM judge from a different model family than the serving generator handles scalable answer and completeness grading. Lightweight human spot-checks document judge and labeler agreement as exact k/n.

If spot-audit material label error exceeds 10 percent or judge agreement falls below 80 percent, document the gap in the evaluation report and fix or re-audit the affected failure mode within timeline constraints. Do not block endlessly, and do not present weak labels or judge output as ground truth.

Failures are classified by layer and severity. Confirmed failures become regression cases. Smoke evaluation runs after material prompt, corpus, chunking, schema, model, or configuration changes. Full development evaluation runs before configuration selection. Holdout evaluation runs for finalist confirmation and acceptance reporting.

Each run records dataset version, corpus version, chunking version, loader, index version, embedding model, reranker, generation model, prompt version, config hash, hardware profile, sampling settings, and run date.

## 13. Acceptance scorecard

| Gate | Target |
| --- | --- |
| Manifest | 100 percent documents recorded with hash and audit status |
| Dropdown identity | Zero unresolved duplicates or quarantined documents exposed |
| Governing Recall@5 | At least 90 percent |
| Governing Recall@10 | At least 95 percent |
| Regulatory Recall@5 where relevant | At least 90 percent |
| Packed-Context Bundle Recall@K_ctx | At least 85 percent |
| MRR | At least 0.75 |
| nDCG@10 | At least 0.80 |
| Behaviour accuracy | At least 90 percent |
| Abstention recall | At least 90 percent |
| Abstention precision | At least 85 percent |
| Clarification field-set accuracy | At least 85 percent |
| Regulatory-tag accuracy | At least 90 percent |
| Clear-override precision | At least 95 percent |
| Required-point completeness | At least 90 percent |
| Citation support for material claims | At least 95 percent |
| Numeric, date, and threshold accuracy | At least 98 percent |
| Displayed citation existence and excerpt match | 100 percent |
| Critical failures in smoke and holdout | Zero observed |
| Colab T4 latency | Section 11.3 targets |
| Local parity | Winning finalist passes 20-case smoke, memory check, and network-disabled run |

Critical failures are wrong-policy identity, cross-policy leakage, quarantined evidence, fabricated or unverifiable displayed citation, regulatory-overlay bypass, final claim decision, identifier storage or repetition, memory-only answer after retrieval failure, and unselected variant or optional-cover application.

Demo acceptance requires live preset coverage of standard cited answer, variant or optional-cover modifier, regulatory overlay or clear override, clarification or abstention, and boundary redirect. Startup checklist, reset path, safe-error path, audit-note copy, debug drawer, evaluation summary, and known-limitations notes must be ready.

## 14. Vertical slices and traceability

| Slice | Outcome | Requirements |
| --- | --- | --- |
| VS1 Corpus foundation | Manifest, audit, extraction, chunking, index, quarantine | R15 to R18 |
| VS2 Identity and clause lookup | Field screen, exact identity, hard-filter retrieval, citations, evidence | R01 to R04, R07, R19 |
| VS3 Claim-context answering | Answer schema, conditions, stated facts, audit note, multi-part | R02, R06 to R11 |
| VS4 IRDAI overlay | Regulatory retrieval, classification, override and potential-conflict display | R05, R07, R13 |
| VS5 Safety and session | Clarify, abstain, follow-ups, superseded banners, guardrails, validators | R09 to R13 |
| VS6 Evaluation | Silver dataset, staged sweep, metrics, failure analysis, report | R23 to R25 |
| VS7 Demo and parity | Presets, debug drawer, Colab benchmark, local smoke, backup artifacts | R14, R19 to R22 |

`tasks.md` owns slice status and evidence links. Each task links requirement IDs, tests or evaluation cases, changed files or commit, known limitations, and owner review point.

Definition of done: implementation complete, relevant tests or smoke evaluation passed, documentation updated in the owning artifact, decision log updated where a design choice was made, and owner acceptance recorded for Must work.

## 15. Design decisions, assumptions, risks, and change control

Design must resolve and record 5 to 8 ADRs covering the highest-signal choices, selected from UI framework, extraction loader, chunking and index design, lexical and embedding and reranking stack, generation model and runtime, IRDAI conflict classification method, session-state implementation, and silver-label or judge workflow.

Assumptions:

- Digital policy PDFs contain usable text after audit and quarantine rules.
- Exact policy identity can be established from audited metadata for in-scope documents.
- Colab T4 access remains available for primary development and benchmarking.
- Local winning-finalist smoke can run within memory limits through config profile.
- Synthetic facts are sufficient for Phase 1 evaluation and demo.

Key risks are corpus metadata defects, scanned or column-scrambled extraction, weak silver labels, false regulatory conflict, local latency, framework limits for modal or expiry behaviour, and scope creep. Mitigations are audit and quarantine, staged evaluation, exact k/n reporting, potential-conflict wording, Colab primary benchmark, behaviour-preserving UI fallbacks, and strict Won't list enforcement.

After freeze, new scope goes to Phase 2 backlog unless it fixes critical safety, critical correctness, or proven infeasibility. Baseline changes are lightweight: git commit plus `decision_log.md` entry recording reason, affected requirement IDs, and evaluation impact.

Phase 2 placeholders:

- `P2-01`: Excluded or blacklisted hospital handling with life-threatening or accident stabilisation rules. Phase 1 captures context and flags human review only.
- `P2-02`: MCP integration.