# Design: Cashless Pre-authorisation Clause Assist

Status: Frozen, Sections 1 to 12 locked.
Requirements baseline: `requirements.md` v1.1.
Demo milestone: 7 January 2027 interview.

## 1. Product and architecture
Phase 1 assists a TPA agent during cashless pre-authorisation. The agent selects one exact HDFC ERGO policy wording, enters de-identified claim context, asks a specific question, and receives a cited clause position. The human agent and insurer retain every claim decision.

Architecture is a modular monolith with typed contracts between identity, session, routing, retrieval, packing, generation, validation, rendering, evaluation, and UI adapter layers. One codebase serves native Windows CPU and Colab T4 through config profiles. UI depends on `ApplicationService` and contains no pipeline logic. `SessionStore` is application-owned and framework-independent.

Usefulness priority: citation verifiability, completeness, IRDAI clarity, concise copyable output, then speed.

## 2. Repository and contracts
- Src layout under `src/clause_assist/`.
- Canonical prompts under `src/clause_assist/generation/prompts/`.
- Pydantic contracts generate JSON Schemas under `schemas/`. Generated schemas are never hand-edited.
- `field_schema.yaml` owns field controls and validation.
- `evaluation_spec.md` owns dataset and metric definitions.
- Spike evidence under `reports/spikes/adr-01/` through `reports/spikes/adr-07/`.
- PDFs, indexes, models, secrets, and real patient data stay out of git.

## 3. Corpus, manifest, and extraction
Corpus starts with 77 HDFC ERGO policy PDFs and 6 IRDAI PDFs. Every document receives a stable `doc_id` and manifest record with filename, SHA-256, page count, provenance, product, UIN, wording version, effective period, variants, optional covers, document role, line of business, policy-type scope, regulatory applicability, text-layer density, audit status, extraction defects, quarantine state, and corpus version.

Duplicate files, revised wordings, and same-UIN versions remain separate until audit resolves identity. Unresolved duplicates, non-health products, and group policies are quarantined from the retail cashless dropdown. Standalone riders and insurer addenda link to target base policies. The scanned IRDAI Protection of Policyholders' Interests Regulations, 2017 file is quarantined unless audit proves a usable digital text layer.

Extraction uses column-aware reading order, margin and header stripping, text-hygiene normalisation, boilerplate exclusion, cross-page stitching, table continuation, symbol normalisation, and definition-table parsing. Scanned pages, image-only tables, column scrambling, and extraction defects are flagged. Phase 1 does not silently OCR into the corpus.

ADR-02 compares pdfplumber thin-border baseline, pdfplumber default, pypdf, and pypdfium2 locally on an 18 to 24 page torture set. Heavy loader installs are deferred unless local candidates fail gates.

## 4. Chunking and index
Chunks follow governing rules. Clause, condition, exception, and footnote stay together where they form one rule. Every chunk carries `chunk_id`, `doc_id`, source type, document role, line-of-business applicability, product, UIN, wording version, variant applicability, optional cover, policy-type scope, qualified `section_path`, `clause_id`, clause title, chunk type, PDF page range, printed page where audited, explicit clause references, modifies-clause reference, defined terms present, topic tags, standard code, excerpt hash, corpus version, and chunking version.

Regulatory chunks also carry authority tier, mandatory-language flag, effective period, superseded-by link, applicability, and transitional rule where audited.

ADR-03 compares four pure-Python chunking variants: clause-boundary chunks, clause plus exception bundle chunks, section-window chunks with clause metadata, and table-aware rule chunks. Lexical comparison is SQLite FTS5 versus rank_bm25. Index pointers are profile-scoped: `current_local_cpu.json` and `current_colab_t4.json`.

## 5. Retrieval and context packing
Policy retrieval hard-filters to the selected `doc_id`. No other policy wording may enter policy evidence or packed context. Variant and optional-cover selections expand retrieval to linked modifier clauses and boost applicable evidence without excluding base clauses. Diagnosis, dates, sum insured, hospital, amount, and similar facts support query expansion, conditional checks, and arithmetic. They are not hard chunk filters. Topic tags and standard codes are soft signals only.

Every policy question also retrieves IRDAI evidence from the health-scope overlay index. Policy and regulatory pools are retrieved and reranked separately so neither can crowd out the other.

Evidence bundles expand with definitions, exceptions, footnotes, table context, cross-references, and variant or optional-cover modifiers. Packed context uses verbatim `excerpt_text` for evidence. Contextualised retrieval text is never presented as verbatim evidence.

ADR-04 selects lexical, embedding, fusion, and reranking stack through staged evaluation inside locked caps. Tier A candidates run locally where cached. Tier B candidates run on Colab T4.

## 6. Routing, clarification, abstention, and session
Behaviour values are `ANSWERED`, `CLARIFY`, `ABSTAIN`, `EVIDENCE_ONLY`, `DECLINE`, `REDIRECT`, and `SAFE_ERROR`.

Clarification is grouped, names exact fields, shows partial answer first where available, and reruns retrieval after update. The system never asks for facts that cannot change the clause position. Explicit `Unknown` stays distinct from `Select` and `Not provided`. Conditional branching uses at most two deterministic branch specifications where Section 6 rules allow clean branching. Unclean unknown applicability abstains.

Abstention shows reason and next human action without nearest-excerpt leakage, except labelled dependency evidence. Evidence-only shows verified policy and IRDAI evidence separately without clause or regulatory conclusion tags. Retrieval failure routes to `SAFE_ERROR`, including regulatory-check-incomplete state when overlay retrieval fails.

Session state is ephemeral. Structured fields are the source of truth. Chat facts appear as removable chips. Follow-up routes are new decision point, follow-up on prior answer, fact correction, and hypothetical. Hypotheticals never mutate session state. Fact corrections mark affected prior answers superseded through `stated_facts_used`. Identity change requires confirmation and reset. Session expires after 30 minutes idle. Refresh and reset clear state.

## 7. Generation, citation validation, and IRDAI conflict handling
Exactly one generator invocation per request. No LLM repair loop. The LLM writes a constrained `GeneratorDraft`; deterministic code builds the displayed `Answer`.

Draft claims cite deterministic aliases only: `[P1]` onward for policy, `[R1]` onward for IRDAI, `[F1]` onward for stated facts. The LLM never transcribes citation headers or excerpts. Renderer pulls headers from audited metadata and excerpts from the chunk store, verified by excerpt hash.

Validators check schema, behaviour consistency, citation existence and identity, material-claim coverage, bundle completeness, numeric and date support, named variant support, final-decision language, stated-facts integrity, IRDAI gate consistency, and renderer invariants. Validator failure routes to evidence-only where retrieval succeeded and evidence is verified. Renderer invariant failure routes to `SAFE_ERROR`.

Arithmetic is structured. Derived date intervals are precomputed. Comparisons and money calculations emit inputs, operator, threshold or rate, and citation. Deterministic code computes and renders results. Dates display as DD-MMM-YYYY. Money displays with rupee symbol and Indian grouping. Unstated date inclusivity, rounding, or stacking order is flagged explicitly. Boundary-sensitive results become conditional or abstain.

IRDAI classification is per regulatory chunk first, then deterministic aggregation in tie-breaker order: clear override, potential conflict, applicable no conflict, no applicable provision retrieved. Clear override requires audited mandatory authority, health scope, product and policy-type applicability, effective and transitional applicability, same subject matter, direct contradiction, both citations present, and no governing exception. Any uncertainty downgrades to potential conflict.

Policy-silence wording is: No governing clause was retrieved from the selected wording. None-retrieved wording is: No applicable IRDAI provision was retrieved in this check.

ADR-05 selects generator and runtime. Permissive licence gate eliminates Llama and Gemma class models at desk-check. Local path prefers native Windows `llama-cli.exe` subprocess. Reasoning off is mandatory for Qwen thinking models and must be verified from installed help.

## 8. UI console and interaction
ADR-06 baseline is NiceGUI provisional with Streamlit fallback, decided by a 60-minute hard-gate spike. Hard gates are zero external network requests offline, live Colab interaction over port serving, identity modal cancel revert, grouped clarification, progress timer, cancel acknowledgement within 2 seconds, superseded banner, audit-note copy fallback, debug drawer, keyboard access, and usable layout at 1366 x 768 and 200 percent zoom.

First screen is the working console. Header shows identity, mode, profile, corpus version, session time, reset actions, synthetic notice, and debug toggle where config allows. Left panel holds identity, modifiers, claim fields, chat-fact chips, and activation checklist. Main panel holds conversation, answer cards, clarification cards, evidence, follow-up chips, progress, and sticky input.

Pipeline execution runs off the UI event loop in one background worker. Cancellation acknowledgement renders immediately, cooperative checkpoints stop Python stages, and `llama-cli.exe` is terminated as a subprocess. Late results are discarded by `request_id` and state version.

Free-text identifier warning uses shared patterns in client and server. Server screening before storage is authoritative. Multi-part cards hoist identity, regulatory context, and displayed stated facts once, while each sub-answer retains its own internal fact list. Follow-up chips fill and focus input rather than auto-sending. Superseded audit-note copy requires warning header prepended.

## 9. Runtime profiles, model residency, and preflight
Profiles are `local_cpu` and `colab_t4`, resolved from base config plus profile config, with environment overrides for paths and debug flag only. Unknown keys fail validation. Resolved config is hashed. Profile switch requires restart and new session.

Local CPU: native Windows, generator context 4,096, evidence budget derived by formula, generation timeout 240 seconds, exclusive model residency, network-disabled acceptance, 6 GB application guardrail.
Colab T4: development, evaluation, GPU sweeps, larger context where model supports it, measured co-residency only where VRAM and RAM prove safe, warm generator may stay resident.

`ModelResidencyManager` owns load and unload order. Local sequence loads embedder, retrieves, loads reranker where selected, unloads embedder and reranker with `gc.collect()`, loads generator subprocess, generates once, validates, renders, and relies on subprocess exit for RAM release. Memory is measured through `psutil`, including child sampling during generation.

Models are pinned by ID, revision, file, quantisation, size, SHA-256, licence source, and backend. Gated models are eliminated. Preflight stages are `bootstrap`, `retrieval`, and `acceptance`. Preflight never downloads and never launches a server by default. Optional human cache step may run before or after Run 1; missing cache logs `SKIPPED_NOT_CACHED`.

## 10. Evaluation and acceptance
ADR-07 selects Golden plus silver hybrid evaluation with custom deterministic-first scoring. Golden cases are owner-audited from PDFs by filename or UIN plus section, clause, and PDF page. Mapping to audited `doc_id` is exact; zero-match and multiple-match references quarantine. No fuzzy mapping.

Silver dataset targets 120 end-to-end cases split 80 development and 40 frozen holdout, 160 retrieval-only queries, 20 smoke cases, and 20 benchmark cases. Golden slices report separately as `golden_dev` and `golden_confirm`, never pooled into `silver_holdout`.

Reconciliation gives Golden precedence where owner audit confirms clause and page, with corrections to either dataset changelogged. Holdout is frozen and hashed before tuning. Judge scoring is file-based batch export and import, with optional environment-key API runner tomorrow. Unscored judge cases stay in the denominator and block acceptance while count is above zero.

Acceptance gates follow `requirements.md` Section 13, with exact k/n beside small-slice percentages and zero critical failures in smoke and holdout.

## 11. Vertical slices and schedule
Run 1 is Task 0 plus VS1 before the 11:30 PM IST token reset, hard-stop coding at 11:10 PM IST, handoff in `reports/runs/run1_handoff.md`. Run 2 after token reset builds pure-Python VS2 to VS6 contracts and synthetic tests.

Owner review gate is 1 January morning. Colab spikes then cover ADR-04 and ADR-05, plus ADR-06 UI spike inside 60 minutes. VS2 and VS3 follow, then VS4 and VS5, silver reconciliation and split freeze, VS6 staged sweep, holdout confirmation, native Windows parity smoke, VS7 demo polish, rehearsal, and feature freeze on 6 January evening.

Cut order: Could items first, Should items second, optional candidates inside caps third. Must behaviour, citation checks, regulatory checks, holdout integrity, and local parity proof are never cut.

## 12. Risks, assumptions, and change control
Top risks are corpus metadata defects, extraction table defects, incomplete governing bundles, false IRDAI override, generator schema or citation failure, native Windows memory and latency, UI offline or Colab WebSocket failure, silver label error, judge bias, schedule compression, and Colab availability. Mitigations are locked in Sections 3 to 11.

Assumptions: digital PDFs contain usable text after audit; exact identity is auditable; Colab T4 remains available tomorrow; native Windows winning finalist fits the 6 GB guardrail by smoke proof; synthetic facts suffice; owner Golden cases and file-based judge access are available tomorrow.

After freeze, new scope goes to Phase 2 unless it fixes critical safety, critical correctness, or proven infeasibility. Baseline changes require git commit plus decision-log entry with reason, affected requirement IDs, and evaluation impact. No silent ADR renumbering, controlled-tag additions, dataset relabelling, or holdout reuse.
