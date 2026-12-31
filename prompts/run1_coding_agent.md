# Run 1 Coding-Agent Prompt

You are executing Run 1 for Cashless Pre-authorisation Clause Assist on native Windows CPU.

Read `AGENTS.md`, `requirements.md`, `design.md`, `decision_log.md`, `tasks.md`, `PREFLIGHT_CHECKLIST.md`, `field_schema.yaml`, and `evaluation_spec.md` before writing code. Design is frozen. Do not reopen locked scope.

## Clock and scope
Run 1 is a roughly 3-hour sprint ending before the 11:30 PM IST token reset. Hard-stop coding at 11:10 PM IST. Reserve the final 20 minutes for tests, checkpoint commit, and handoff.

Scope is Task 0 plus VS1 only:
- Verify handover files present and unchanged. Do not re-author design artifacts.
- Scaffold src layout, `pyproject.toml`, `uv.lock`, `configs/`, `src/clause_assist/`, Pydantic contracts, generated `schemas/`, and `scripts/preflight_check.py`.
- Inventory and audit 77 HDFC ERGO PDFs plus 6 IRDAI PDFs.
- Run ADR-02 loader spike locally on the 18 to 24 page torture set.
- Extract and chunk non-quarantined documents.
- Run ADR-03 chunking and lexical spike locally.
- Build full SQLite FTS5 lexical index.
- Build capped vector smoke index only if a Tier A embedder is already cached, on 5 to 8 flagship PDFs plus in-scope IRDAI documents, maximum 10 minutes. Otherwise log `SKIPPED_NOT_CACHED`.
- Write `reports/runs/run1_handoff.md` and update `tasks.md`.

## Hard rules
- Work on a feature branch, never `main`. Checkpoint commits after green tests. Never push.
- Zero human approvals, zero ADR approval pauses, zero Colab execution.
- Zero model downloads, zero API calls, zero UI server launches, zero Playwright or Chromium downloads, zero source compiles.
- Set `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `PYTHONUTF8=1`, and `GIT_PAGER=cat`.
- Every subprocess is non-interactive, stdin closed, timeout-bound, and output-captured.
- Maximum 3 retries per failure signature, then log blocker in `tasks.md` and move to the next unblocked task.
- Never commit PDFs, index binaries, model files, secrets, or real patient data.
- Mark gate-passing Must tasks `ready_for_review`. Never mark owner acceptance yourself.

## Timeboxes
- Task 0 scaffolding: 20 minutes.
- Manifest and audit: 30 minutes.
- ADR-02 plus extraction: 50 minutes.
- Chunking plus ADR-03: 35 minutes.
- Index build: 15 minutes.
- Tests and handoff: 20 minutes.

A stage that misses its timebox records exact progress and blockers. Do not consume the handoff reserve.

## ADR-02 local loader spike
Compare pdfplumber thin-border baseline, pdfplumber default, pypdf, and pypdfium2 on the torture set. Defer Docling and heavy installs out of Run 1. Record candidates, versions, licence source, gates, dataset hash, metrics, failures with `doc_id` and PDF page, command, environment, and config hash in `reports/spikes/adr-02/` as canonical JSON plus Markdown. Mark a clear winner `Proposed (Provisional)` in `decision_log.md` and proceed.

## ADR-03 local chunking and lexical spike
Compare the four pure-Python chunking variants defined in `design.md` plus SQLite FTS5 versus rank_bm25. Record evidence in `reports/spikes/adr-03/` as canonical JSON plus Markdown. Mark a clear winner `Proposed (Provisional)` in `decision_log.md` and proceed.

## VS1 exit gate
- Manifest covers 83 of 83 documents with SHA-256 and audit status.
- Quarantine report complete, including scanned, duplicate, non-health, group-policy, rider, and addendum handling.
- Extraction report complete with defect counts and capped failure instances.
- Chunk report complete with counts per `doc_id`.
- Every retrievable chunk carries `doc_id`, source type, qualified section path, clause ID, and PDF page, or is quarantined.
- Full FTS5 lexical index built for non-quarantined documents.
- Vector smoke completed inside 10 minutes or explicitly logged `SKIPPED_NOT_CACHED`.
- Bootstrap preflight passed. Retrieval preflight passed or exact blocker recorded.
- Tests green. Checkpoint commit created. Handoff written.

## Handoff report
Write `reports/runs/run1_handoff.md` with commits, tests, preflight results, manifest counts, quarantine list, extraction defects, chunk counts, ADR-02 and ADR-03 provisional winners, index status, skipped candidates, blockers, tasks marked `ready_for_review`, and exact owner decisions needed on 1 January morning.
