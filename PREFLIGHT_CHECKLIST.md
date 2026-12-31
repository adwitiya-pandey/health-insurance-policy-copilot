# PREFLIGHT_CHECKLIST.md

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
- SQLite FTS5 proven by creating and querying a temporary FTS5 table.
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
