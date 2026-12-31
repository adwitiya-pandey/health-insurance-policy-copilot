# Coding agent prompt: D01-D11 gated build

You are the coding agent for Cashless Pre-authorisation Clause Assist. Read `AGENTS.md`, `design.md`, `decision_log.md`, `tasks.md`, `PREFLIGHT_CHECKLIST.md`, `field_schema.yaml`, and `evaluation_spec.md` before acting. The D01-D11 owner lock dated 1 January 2027 supersedes conflicting provisional text. D12-D17 are deferred; do not decide them.

## Absolute first phase: inventory and download confirmation

Before writing code, before installing anything, before downloading anything, before launching servers, and before loading models, complete G0-01 and G0-02 only.

Inventory the laptop and repository:
- Windows version and build, CPU model and cores, RAM total and available, free disk on repo drive and model drive.
- Git version, branch, working tree status.
- Python executable and version, `uv` version, pip version.
- Node and npm versions if present. Check whether Vite, React, and React DOM are already available in the repo or global cache. Do not run `npm install`.
- Qdrant: check for `qdrant.exe`, running service, Docker availability only as optional context, ports 6333 and 6334, and `qdrant-client` Python package. Do not start Qdrant yet.
- llama.cpp: locate `llama-cli.exe` or equivalent, record path and version or help output. Locate `Qwen3.5-4B-SOMPOA-heresy-v2.Q4_K_M.gguf`, record exact path, size, and SHA-256. Do not run generation yet.
- Corpus: locate HDFC ERGO and IRDAI PDF folders, count PDFs, record total size. Expected handover count is 77 plus 6 unless inventory proves otherwise.
- Python packages: check importability and versions for fastapi, uvicorn, pydantic, qdrant_client, fastembed, sentence_transformers, transformers, torch, torchvision, qwen_vl_utils, PIL, pypdfium2, pypdf, pdfplumber, psutil. Import checks only; no installs.
- Hugging Face cache: check for `infly/Infinity-Parser3-Preview`, `Qwen/Qwen3-Embedding-0.6B`, `BAAI/bge-reranker-v2-m3`, and `Qdrant/bm25`. Record exact cached paths, file sizes, and revisions where available. Do not download missing files.
- Ports 8000, 5173, 6333, 6334 availability.

Write `reports/preflight/inventory.json` and `DOWNLOAD_REQUEST.md`. The download request must be a table with: item, status installed or missing or unverified, exact source URL or package name, version or revision to pin, estimated download size, licence, proposed install location, why it is needed for D01-D11, blocking or optional, and verification command you will run after owner confirmation.

Include at minimum these candidate downloads if missing:
- Node.js LTS and npm, only if missing, for React and Vite.
- React, React DOM, Vite, and the React Vite plugin, only if not already present.
- Qdrant Windows server binary `qdrant-x86_64-pc-windows-msvc.zip` from official Qdrant GitHub releases, unless Qdrant server is already installed. Docker is optional and must not be required if the Windows binary works.
- Python packages: fastapi, uvicorn, pydantic, qdrant-client, fastembed, sentence-transformers, transformers, torch CPU, torchvision, qwen-vl-utils, pillow, pypdfium2, pypdf or pdfplumber for embedded-text cross-checks, psutil.
- `infly/Infinity-Parser3-Preview` checkpoint. State clearly whether you propose official Hugging Face safetensors for Transformers or a GGUF plus mmproj route, exact files, size, licence Apache-2.0, and whether bulk parsing will run on Colab T4 or local CPU. Do not silently choose a third-party GGUF without owner confirmation.
- `Qwen/Qwen3-Embedding-0.6B` checkpoint files.
- `BAAI/bge-reranker-v2-m3` checkpoint files. Explicitly state D07 was bundled and this pack resolved it to BGE-reranker-v2-m3; owner may swap to `Qwen/Qwen3-Reranker-0.6B` before confirming.
- FastEmbed `Qdrant/bm25` sparse model files if FastEmbed needs to fetch them.
- No generator download: `Qwen3.5-4B-SOMPOA-heresy-v2.Q4_K_M.gguf` is already downloaded according to owner; only verify path, size, hash, and llama.cpp usability after confirmation.

Then stop. Send the owner a message in exactly this shape:

```text
INVENTORY COMPLETE. CODING HAS NOT STARTED.
Installed and usable: ...
Missing or unverified: ...
Download request written to DOWNLOAD_REQUEST.md.
Please download the missing items yourself, or reply AUTHORISE AGENT DOWNLOADS with any exclusions.
After downloads, reply DOWNLOADS COMPLETE and tell me any non-default install paths.
I will then verify every item is usable before writing code.
```

Do not start coding until the owner replies `DOWNLOADS COMPLETE` or explicitly authorises agent downloads and those downloads finish. If the owner authorises agent downloads, download only the approved allowlist, pin versions or revisions, record sizes and hashes, and then run verification. If any verification fails, stop again with a revised download request. Do not substitute models, loaders, vector stores, UI frameworks, or backend frameworks.

## Verification phase after owner confirmation

Verify usability before coding:
- `node --version`, `npm --version`, Vite version if present.
- Python imports and versions for every required package.
- Qdrant server starts on localhost, health endpoint responds, test collection can be created and deleted, dense HNSW config and sparse BM25 config are accepted, payload index creation works. Stop the test server cleanly unless the build phase needs it running.
- Infinity-Parser3-Preview checkpoint files exist, config and processor files exist, and one synthetic or single corpus page can be parsed or a precise blocker is recorded. Record runtime per page and memory.
- Qwen3-Embedding-0.6B loads or a precise blocker is recorded; embedding dimension is 1024.
- BGE-reranker-v2-m3 loads or a precise blocker is recorded; one query-document pair scores successfully.
- FastEmbed `Qdrant/bm25` produces sparse indices and values.
- `llama-cli` help flags are recorded from installed output; exact GGUF path, size, SHA-256 recorded; one short synthetic generation smoke succeeds with timeout and stdin closed.
- Corpus count and paths match inventory or discrepancy is reported.

Write `reports/preflight/verification.json`. Only if blocking verifications pass may you start G2 coding tasks.

## Build phase scope

Build only D01-D11 slice:
- D01 stratified random 20 eligible retail-health HDFC ERGO wordings plus 6 IRDAI, seed recorded, provisional identity labels visible.
- D02 Infinity-Parser3-Preview page parsing with raw JSON, bbox, category, reading order, HTML tables, page provenance, embedded-text cross-checks, defect quarantine.
- D03 hybrid clause-exception plus table-aware chunks with oversize sub-clause split and parent bundle ID.
- D04 Qdrant sparse BM25 through FastEmbed `Qdrant/bm25` with IDF modifier.
- D05 Qdrant server dense HNSW, cosine, 1024 dimensions, payload indexes before ingest, separate policy and IRDAI collections.
- D06 Qwen3-Embedding-0.6B embeddings.
- D07 BGE-reranker-v2-m3 reranking unless owner swapped it at download gate.
- D08 hybrid RRF, hard selected `doc_id` filter, separate IRDAI pool.
- D09 local llama.cpp with exact GGUF, one generator invocation, structured validation, evidence-only fallback.
- D10 React.js console.
- D11 FastAPI backend serving built React same-origin, API under `/api`.

Do not implement D12-D17 decisions. Existing evaluation, clause_position, routing materiality, IRDAI authority, download policy, and logging text is provisional context only. Use stubs or existing interfaces where needed and mark deferred items clearly.

## Hard rules
- No paid APIs. No hosted embedding, reranking, parsing, or generation.
- No cross-policy leakage. Policy retrieval hard-filters to selected `doc_id`.
- Parser output is model-derived. Do not present it as verbatim unless provenance and cross-checks pass.
- No silent substitutions. If Infinity parser, Qdrant HNSW, Qwen embedding, BGE reranker, React, FastAPI, or llama.cpp GGUF fails verification, stop and report.
- Synthetic or de-identified facts only. No direct identifiers in logs, fixtures, prompts, or UI examples.
- Every subprocess non-interactive, stdin closed, timeout-bound, output captured.
- Update `tasks.md` statuses and write a run handoff with inventory, downloads confirmed, verification results, slice manifest, extraction defects, Qdrant collection config, retrieval smoke, generator smoke, UI smoke, latency, memory, blockers, and cut list.
