# PREFLIGHT_CHECKLIST.md

## D01-D11 owner lock and 1 January 2027 D02 amendment

This section supersedes conflicting provisional text below for D01-D11 only. D02 keeps pdfplumber as the default parser and, per the owner's later request, permits explicit selection of Infinity-Parser3-Preview. D12-D17 are explicitly deferred by the owner and must not be treated as decided in this run.

| ID | Locked choice | Implementation meaning |
| --- | --- | --- |
| D01 | B, stratified random subset | Stratified random 20 eligible retail-health HDFC ERGO policy wordings plus all 6 IRDAI documents for tonight's slice. Eligibility uses filename and manifest hints only to exclude obvious group, rider-only, claim-form, and non-health files. Identity remains provisional until audit; UI labels must say provisional. Remaining documents stay quarantined from this slice. |
| D02 | pdfplumber default; explicit Infinity option | `parser.type` or `--parser-type` selects pdfplumber or Infinity Parser3; pdfplumber remains the default. Infinity renders one PDF page at a time and records raw output, layout elements, normalized boxes, reading order, model revision, and prompt version. Both paths use the pypdf key-token cross-check; defects and pages without a usable text-layer cross-check remain quarantined. No automatic parser fallback. |
| D03 | A, hybrid chunking | Clause plus exception bundle, table-aware rule chunks, definitions and footnotes attached where governing, oversize split only at sub-clause boundaries with parent bundle ID retained. |
| D04 | Qdrant lexical search | Qdrant sparse BM25 vectors generated with FastEmbed `Qdrant/bm25`, sparse config uses IDF modifier. SQLite FTS5 is removed from the locked retrieval path. |
| D05 | Qdrant plus HNSW | Qdrant server mode, not local exact mode, with dense HNSW index, cosine distance, payload indexes created before ingest for `doc_id`, `source_type`, `document_role`, `variant_applicability`, and `audit_status`. Separate collections for policy chunks and IRDAI chunks. |
| D06 | D, `Qwen/Qwen3-Embedding-0.6B` | 1024-dimensional dense embeddings, 32K model context, query instruction recorded in config, document text embedded without query instruction unless model card verification proves otherwise. |
| D07 | D, large reranker resolved as `BAAI/bge-reranker-v2-m3` | D bundled two large rerankers. This pack resolves it to BGE-reranker-v2-m3 because it is a standard cross-encoder. The download-confirmation gate must surface this exact model; owner may swap to Qwen3-Reranker-0.6B before confirming downloads. No reranker download before that confirmation. |
| D08 | A, hybrid RRF with hard filter | Dense HNSW plus sparse BM25 prefetches fused with RRF inside Qdrant, hard payload filter to selected `doc_id` for policy pool, separate IRDAI collection and pool, then reranking per pool. |
| D09 | `Qwen3.5-4B-SOMPOA-heresy-v2.Q4_K_M.gguf` already downloaded | Generator runs locally through llama.cpp. Coding agent must locate the exact file, record size and SHA-256, verify `llama-cli` help flags, and smoke it only after download-confirmation gate. No generator download. |
| D10 | React.js | React frontend. Vite is the assumed build tool and must be confirmed at the download gate if Node or Vite is missing. |
| D11 | FastAPI | FastAPI backend serves the built React app same-origin for demo, API under `/api`, SQLite-backed ephemeral sessions unless existing SessionStore contract proves a safer equivalent. Vite dev server is development-only. |

### Frozen-requirement amendments created by D01-D11
- Corpus count in the handover artifacts is 77 HDFC ERGO PDFs plus 6 IRDAI PDFs. Any earlier 92 plus 6 count is superseded unless inventory proves otherwise.
- D01 creates a scoped provisional-identity override for tonight's 20 plus 6 slice only. It does not declare the corpus audited and does not unquarantine the remaining documents.
- D02 owner amendment: pdfplumber remains the default and Infinity-Parser3-Preview is available only through an explicit parser selector. Infinity output is model-derived, not automatically verbatim; citation excerpts require page provenance and key-token cross-checks to pass. There is no automatic parser fallback.
- D04 and D05 replace SQLite FTS5 and exact NumPy vector search in the locked path with Qdrant sparse BM25 plus dense HNSW.
- D10 and D11 replace the NiceGUI provisional UI and React rejection. React plus FastAPI is now locked.
- D12 evaluation framework, D13 clause_position enum, D14 routing materiality, D15 IRDAI authority tags, D16 download policy beyond this run's confirmation gate, and D17 logging policy remain deferred. Existing provisional text may be used only as interface context, not as owner-locked scope.

## Purpose
`scripts/preflight_check.py` verifies environment, corpus, index, schema, model, and profile readiness without downloading models, launching servers by default, prompting for input, or fixing artifacts silently.

## Required invocation
Every autonomous task states profile and stage explicitly.

```powershell
uv run python scripts/preflight_check.py --profile local_cpu --stage bootstrap --json reports/preflight/bootstrap_local_cpu.json
uv run python scripts/preflight_check.py --profile local_cpu --stage retrieval --json reports/preflight/retrieval_local_cpu.json
uv run python scripts/preflight_check.py --profile local_cpu --stage acceptance --json reports/preflight/acceptance_local_cpu.json
uv run python scripts/preflight_check.py --profile colab_t4 --stage acceptance --json reports/preflight/acceptance_colab_t4.json
```

Exit code 0 means every blocking check for the selected stage passed. Advisory and skipped checks are reported with explicit status values: `pass`, `fail`, `advisory`, `SKIPPED_NOT_CACHED`, and `SKIPPED_PROFILE`.

## Stage: bootstrap
Use tonight before VS1 and at Run 1 start.

Blocking checks:
- Git branch is not `main`.
- `PYTHONUTF8=1` and `GIT_PAGER=cat` are set for the run.
- UTF-8 synthetic smoke passes for rupee symbol, checkmark, square-root symbol, and Devanagari text.
- Python version and executable path recorded.
- `uv.lock` present and dependency resolution consistent with `pyproject.toml`.
- Qdrant server reachability, collection creation, payload indexes, sparse BM25, and dense HNSW proven only after download-confirmation gate.
- Raw corpus presence: 77 HDFC ERGO PDFs plus 6 IRDAI PDFs found at the configured corpus path.
- NTFS free disk space recorded for corpus, artifacts, indexes, and model cache paths.
- Windows version and build recorded.
- Physical and available host RAM recorded through `psutil`.
- Physical and logical CPU cores recorded.
- AVX2 support recorded where detectable without adding a dependency; otherwise recorded as unknown.
- Skill frontmatter valid for `.agents/skills/code-review/SKILL.md` and `.agents/skills/evaluation/SKILL.md`.
- Local coding-agent CLI version and non-interactive flags verified from installed help output. This check is local-development only.

Advisory checks:
- Model cache presence.
- Native Windows `llama-cli.exe` presence, version, and flag support.
- Manifest and index presence, because VS1 builds them.

## Stage: retrieval
Use after VS1 and VS2.

Blocking checks include every bootstrap check plus:
- Manifest covers 100 percent of corpus documents with SHA-256 hash and audit status.
- Zero unresolved duplicate identities are exposed to dropdown data.
- Profile-scoped index pointer exists: `artifacts/indexes/current_local_cpu.json` or `artifacts/indexes/current_colab_t4.json`.
- Index pointer profile, corpus version, chunking version, embedding revision, lexical configuration, and reranker revision match resolved config.
- Generated JSON Schemas match Pydantic contracts with no drift.
- `field_schema.yaml` loads; every enum, required rule, unknown rule, and clarification template key resolves.
- Cached Tier A embedder and reranker files verify by size and SHA-256 where the selected retrieval path requires them.
- Every retrievable chunk carries `doc_id`, source type, qualified section path, clause ID, and PDF page, or is quarantined.

## Stage: acceptance
Use for demo and evaluation acceptance runs.

Blocking checks include every retrieval check plus:
- Generator model file present with pinned revision, size, quantisation, and SHA-256 matching config.
- Native Windows `llama-cli.exe` version and required flags verified from `llama-cli.exe --help`, including thread count, context size, load-mode setting, reasoning-off setting, and JSON-schema or grammar flag names.
- Prompt files present under `src/clause_assist/generation/prompts/` with recorded hashes.
- `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1` set for runtime.
- Framework telemetry disabled, including `browser.gatherUsageStats=false` if Streamlit fallback is in use.
- Offline smoke evidence attached showing zero external network requests.
- Profile diff allowlist passes. Corpus, chunking, routing, validators, citation rules, and IRDAI gate behaviour are identical across profiles.
- Peak memory estimate inside the 6 GB local guardrail for `local_cpu`.

## Optional pre-Run-1 or post-Run-1 human cache step
This step is optional and human-run. Run 1 proceeds cleanly with `SKIPPED_NOT_CACHED` if it has not happened.

- Do not delay Run 1 for large model downloads.
- If caching is fast and already available, `BAAI/bge-small-en-v1.5` is the only small embedder worth caching before Run 1.
- Verify any cached Qwen3.5-4B GGUF by file size and SHA-256.
- Verify native Windows `llama-cli.exe` from installed help output.
- Record exact revisions, file sizes, and SHA-256 hashes in the model-cache manifest under ignored artifacts.
- Overnight autonomous work never downloads. Missing candidates log `SKIPPED_NOT_CACHED`.

## Stop-mode audit
- Interactive prompt or stdin wait: stdin closed for every subprocess; non-interactive flags verified from help.
- Git pager, editor, or push authentication: `GIT_PAGER=cat`, no editor invocation, no git push during autonomous runs.
- Missing wheel or source compile: prebuilt wheels or preinstalled binaries only; compile attempts abort inside the timebox and log a blocker.
- Hugging Face download stall: cached models only during autonomous runs; offline flags set.
- Windows UTF-8 failure: `PYTHONUTF8=1`, explicit `encoding="utf-8"`, synthetic symbol smoke test.
- Memory exhaustion: one large model resident locally, pre-load memory estimate, `psutil` measurement, subprocess termination for generator.
- Hung server: no server launch in Run 1 or Run 2; later smoke server requires health-check timeout and guaranteed termination.
- Infinite retry: maximum 3 retries per failure signature, then blocker logged and next unblocked task starts.
- Hung generation: configured timeout, subprocess termination, stale-result discard by `request_id`.
- Port conflict: explicit port check before any later UI smoke; no silent scan-and-bind loop.

## Reporting
Each preflight run writes canonical JSON and a rendered Markdown summary. Every failed check records check ID, expected value, observed value, remediation, and whether it blocks VS1, retrieval, demo acceptance, or only an optional path.
