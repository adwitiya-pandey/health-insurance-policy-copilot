# tasks.md: Vertical Slice Tracker

## D01-D11 gated build, 1 January 2027

D12-D17 are deferred. Do not decide or implement them beyond existing interfaces and stubs.

### Owner-approved run amendments, 1 January 2027

- D02 keeps pdfplumber as the default and adds an explicit Infinity-Parser3-Preview option at the owner's request. Neither parser silently falls back to the other; Infinity remains model-derived and subject to the same pypdf cross-check/quarantine gate. `requirements.md` remains unchanged.
- The owner directed coding before local embedder/reranker/generator runtime smokes and will test the full pipeline in Colab. G1 remains blocked until those runtime smokes pass; code is not reported as end-to-end verified before then.
- D04 supersedes historical SQLite FTS5/index-pointer references below. The active runtime path is Qdrant sparse BM25 plus dense HNSW.
- Today's scope excludes the React/FastAPI UI, evaluation, and additional guardrail/refinement work. G2-07 is therefore blocked by scope, not by an implementation failure.

| ID | Task | Status | Evidence | Blocker |
| --- | --- | --- | --- | --- |
| G0-01 | Inventory laptop only: OS, CPU, RAM, disk, git, Python, uv, Node, npm, Qdrant, Docker optional, llama.cpp, exact GGUF path, corpus paths and counts, ports, Python packages, Hugging Face cache. No installs, no downloads, no coding, no server launch, no model load. | ready_for_review | `reports/preflight/inventory.json` and `DOWNLOAD_REQUEST.md` | Owner download confirmation |
| G0-02 | Present download request table: item, why needed, exact source, version or revision to pin, estimated size, licence, install location, verification command, blocking or optional. Stop and ask owner to download or explicitly authorise agent downloads. | ready_for_review | `DOWNLOAD_REQUEST.md` | Owner confirmation |
| G1-01 | After owner confirms downloads are complete, verify every item is usable: versions, imports, Qdrant health, Node build tool, selected parser, embedding files, reranker files, FastEmbed BM25, llama-cli help, GGUF hash and generation smoke. | blocked | `reports/preflight/verification.json` | Infinity, embedder, reranker, and generator model-backed runtime smokes remain unverified and require Colab |
| G2-01 | Freeze D01 stratified random 20 plus 6 manifest with seed, eligibility reasons, provisional identity labels, hashes, page counts. | ready_for_review | `reports/preflight/d01-provisional-slice.json` | Owner audit still required before answering |
| G2-02 | Extract PDF pages with pdfplumber by default or explicit Infinity selection; preserve page/layout provenance, boxes, reading order, table HTML and raw parser metadata; cross-check key tokens with pypdf; quarantine defects. | ready_for_review | `src/clause_assist/pdf_loader.py`, `src/clause_assist/infinity_parser.py`, parser tests | No real corpus extraction or Infinity model load; R16 hygiene and table-continuation behaviors remain cut |
| G2-03 | Build D03 hybrid chunks with parent bundle IDs and provenance. | ready_for_review | `src/clause_assist/chunking.py`; oversize split tests | Definitions/footnote attachment remains cut |
| G2-04 | Create Qdrant policy and IRDAI collections, payload indexes before ingest, dense HNSW 1024 cosine, sparse BM25 with IDF modifier, ingest D01 slice. | in_progress | Synthetic Qdrant server smoke; `src/clause_assist/vector_store.py` | D01 documents not ingested; awaiting Colab runtime |
| G2-05 | Implement hybrid RRF retrieval, hard `doc_id` filter, separate IRDAI pool, BGE-reranker-v2-m3 reranking per pool. | in_progress | Synthetic Qdrant retrieval/pipeline smoke | Qwen embedder and BGE reranker runtime deferred to Colab |
| G2-06 | Wire local llama.cpp generator with exact GGUF, one invocation, structured draft validation, evidence-only fallback. | in_progress | Generator adapter unit test; `src/clause_assist/generation/local_llama.py` | Exact GGUF generation smoke deferred to Colab |
| G2-07 | Build React console and FastAPI same-origin serving, `/api` routes, session handling, evidence cards, provisional identity warning. | ready_for_review | React/Vite console and FastAPI TestClient smoke implemented; no dev server left running | Real UI/identity audit review remains pending |
| G2-08 | End-to-end smoke on synthetic questions across selected policy plus IRDAI; record latency, memory, failures, cut list. | ready_for_review | Synthetic Qdrant-backed pipeline smoke and synthetic/evidence-only API smoke; 82 tests passed | Real model-backed Colab smoke and latency/memory measurement remain |
| HOLD-01 | D12-D17 owner decisions | blocked | Owner reply | Deferred by owner |


Status values: `todo`, `in_progress`, `ready_for_review`, `blocked`, `done`.
Autonomous runs mark gate-passing Must tasks `ready_for_review`. Owner review promotes them to `done`.

## Run 1: Task 0 plus VS1, before 11:30 PM IST token reset

| ID | Task | Requirements | Status | Evidence | Blocker |
| --- | --- | --- | --- | --- | --- |
| T0-01 | Verify handover files present and unchanged: design, decision log, AGENTS, tasks, preflight checklist, field schema, evaluation spec, skills, deep diff prompt | R22 | todo | Run 1 handoff |  |
| T0-02 | Scaffold src layout, pyproject, uv.lock, configs, package modules | R21, R22 | todo | Tests |  |
| T0-03 | Implement Pydantic contracts and generate schemas under `schemas/` | R06, R07, R13 | todo | Schema drift test |  |
| T0-04 | Implement `scripts/preflight_check.py` with bootstrap, retrieval, and acceptance stages | R21, R22 | todo | Bootstrap preflight JSON |  |
| VS1-01 | Inventory 83 PDFs, compute SHA-256, page count, text-layer density | R15, R18 | todo | Manifest report |  |
| VS1-02 | Audit document role, line of business, duplicates, quarantine state | R15 | todo | Quarantine report |  |
| VS1-03 | Run ADR-02 loader spike on 18 to 24 page torture set | R16, R24 | todo | `reports/spikes/adr-02/` |  |
| VS1-04 | Extract non-quarantined PDFs with reading order, hygiene, boilerplate exclusion, table handling | R16 | todo | Extraction report |  |
| VS1-05 | Chunk by governing rule with qualified metadata and deterministic reference fields | R17 | todo | Chunk report |  |
| VS1-06 | Run ADR-03 chunking and lexical spike | R17, R24 | todo | `reports/spikes/adr-03/` |  |
| VS1-07 | Build Qdrant sparse BM25 plus dense HNSW indexes for the D01 slice | R03, R18 | todo | Index pointer |  |
| VS1-08 | Build capped vector smoke index on 5 to 8 flagship PDFs plus in-scope IRDAI, maximum 10 minutes, or log `SKIPPED_NOT_CACHED` | R03, R18 | todo | Index report |  |
| VS1-09 | Write `reports/runs/run1_handoff.md` and update this tracker | R22, R25 | todo | Run 1 handoff |  |

Run 1 exit gate (historical): manifest coverage and quarantine report complete, extraction and chunk reports written, Qdrant index built for eligible data, vector smoke completed or explicitly skipped, tests green, checkpoint commit created, handoff written before hard stop. D04 supersedes the earlier FTS5 wording in the original run prompt.

## Run 2: pure-Python contracts after token reset

| ID | Task | Requirements | Status | Evidence | Blocker |
| --- | --- | --- | --- | --- | --- |
| VS2-C01 | SessionStore and ApplicationService contracts with unit tests | R01, R02, R12 | todo | Unit tests |  |
| VS3-C01 | GeneratorDraft and Answer contracts, validator fixtures, deterministic renderer tests | R06, R07, R08, R13 | todo | Contract tests |  |
| VS4-C01 | IRDAI relationship and clear-override gate fixtures | R05, R13 | todo | Gate tests |  |
| VS5-C01 | Routing precedence, clarification, abstention, supersession, guardrail fixtures | R09, R10, R11, R12, R13 | todo | Routing tests |  |
| VS6-C01 | Golden intake validator, identity-mapping logic on synthetic manifest, metric unit tests | R23, R24, R25 | todo | Evaluation tests |  |
| VS6-C02 | File-based judge export and import schema validation | R23, R25 | todo | Judge schema tests |  |
| RUN2-01 | Write Run 2 handoff report | R22 | todo | Run 2 handoff |  |

Run 2 rules: pure Python only, synthetic fixtures only, zero server launches, zero downloads, zero API calls, zero Colab execution.

## Tomorrow: owner review, Colab spikes, and vertical slices

| ID | Task | Requirements | Status | Evidence | Blocker |
| --- | --- | --- | --- | --- | --- |
| OWN-01 | Owner review of quarantine, duplicates, Run 1 handoff, and Golden mapping report | R15, R23 | todo | Owner acceptance |  |
| ADR04-01 | Colab Tier B embedder and reranker spike | R03, R24 | todo | `reports/spikes/adr-04/` |  |
| ADR05-01 | Colab generator spike plus native Windows `llama-cli.exe` smoke | R06, R21, R24 | todo | `reports/spikes/adr-05/` |  |
| ADR06-01 | UI hard-gate spike, maximum 60 minutes, NiceGUI baseline and Streamlit fallback | R19, R20 | todo | `reports/spikes/adr-06/` |  |
| VS2-01 | Identity screen, exact policy resolution, clause lookup, evidence cards | R01, R02, R03, R04, R07 | todo | Smoke cases |  |
| VS3-01 | Claim-context answering, conditions, stated facts, audit note, multi-part, branches | R02, R06, R07, R08, R11 | todo | Smoke cases |  |
| VS4-01 | IRDAI overlay retrieval, classification, override and potential-conflict display | R05, R07, R13 | todo | Regulatory smoke |  |
| VS5-01 | Clarify, abstain, evidence-only, follow-ups, supersession, guardrails, expiry | R09, R10, R11, R12, R13 | todo | Behaviour tests |  |
| VS6-01 | Golden mapping, silver generation, reconciliation, split freeze and hash | R23 | todo | Dataset report |  |
| VS6-02 | Staged sweep inside caps, finalist selection on development evidence | R24 | todo | Evaluation report |  |
| VS6-03 | Holdout confirmation, file-based judge scoring, zero unscored cases | R23, R25 | todo | Acceptance scorecard |  |
| VS7-01 | Demo presets, debug drawer, Colab benchmark, native Windows parity smoke | R14, R19, R20, R21, R22 | todo | Demo checklist |  |
| DEMO-01 | Rehearsal, backup artifacts, known-limitations notes, feature freeze 6 January evening | R14, R25 | todo | Rehearsal record |  |

## Definition of done
Implementation complete, tests or smoke evidence passed, owning artifact updated, decision log updated where a design choice was made, evidence linked here, and owner acceptance recorded for Must work.
