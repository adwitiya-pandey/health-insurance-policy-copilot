# D01-D11 Pipeline Handoff

- Date: 1 January 2027
- Branch: `feat/d01-d11-pipeline-20270101`
- Commit: none
- Scope: loader through generator pipeline only; UI and component-switch evaluation remain separate milestones.

## Outcome

The pipeline code and synthetic integration path are implemented. The full Python test suite passes, and a temporary Qdrant server was used for a synthetic retrieval smoke. This is not a real-model or real-corpus end-to-end pass: no corpus PDF was ingested, Qwen and BGE were not loaded, and the GGUF was not run. G1 and the model-backed portion of G2-08 remain blocked until the Colab runtime checks pass.

## Inventory and download confirmation

- Owner confirmed `DOWNLOADS COMPLETE`; no downloads were performed by the agent.
- Inventory and exact local software/checkpoint records are in [inventory.json](../preflight/inventory.json) and [verification.json](../preflight/verification.json); the original request is [DOWNLOAD_REQUEST.md](../../DOWNLOAD_REQUEST.md).
- The verified local environment includes Python 3.12.14, Qdrant server/client 1.21.0, FastEmbed 0.10.1, SentenceTransformers 6.3.0, and pdfplumber 0.11.9. Required React/Vite packages were present, but no UI was implemented or launched.
- The exact GGUF is present at the recorded local path and its SHA-256 is `E0949E3BB57F790A992B05294C234FA6FC32C74AC139DD5C63E745B4F251EE93`. `llama-cli` help/version were verified. Actual generation was not run.
- Local hardware had 7.92 GiB RAM total and 2.49 GiB available at model check; real model loads and peak application memory were therefore deferred. No network model requests, API calls, Colab execution, or UI server launch occurred.

## Slice and ingestion

- Inventory found 92 HDFC ERGO PDFs and 6 IRDAI PDFs, not the expected 77 plus 6.
- The reproducible D01 manifest is [d01-provisional-slice.json](../preflight/d01-provisional-slice.json): seed `20270101`, 59 filename/manifest-hint eligible policy candidates, 20 selected policies, and all 6 IRDAI documents.
- Every selected identity remains provisional and quarantined; answering is disabled. The remaining corpus is outside this slice. No PDF from the corpus was extracted or indexed.
- A synthetic blank-page fixture produced a `no_text_layer` defect and was quarantined. No real-corpus extraction defects are claimed.
- The default D02 implementation is the owner-approved pdfplumber embedded-text/table path. Current limits include header/footer and boilerplate hygiene, reading-order correction, cross-page table continuation, and definition/footnote attachment; see the parser-selector follow-up below for the explicit Infinity option.

## Pipeline and retrieval smoke

- Pipeline modules: [pdf_loader.py](../../src/clause_assist/pdf_loader.py), [chunking.py](../../src/clause_assist/chunking.py), [embeddings.py](../../src/clause_assist/embeddings.py), [vector_store.py](../../src/clause_assist/vector_store.py), [retrieval.py](../../src/clause_assist/retrieval.py), [augmenter.py](../../src/clause_assist/augmenter.py), [pipeline.py](../../src/clause_assist/pipeline.py), and [local_llama.py](../../src/clause_assist/generation/local_llama.py).
- Qdrant was tested in server mode, then stopped and its temporary data removed. Configuration uses separate `clause_assist_policy` and `clause_assist_regulatory` collections; 1024-dimensional cosine dense vectors with HNSW (`m=16`, `ef_construct=100`); FastEmbed `Qdrant/bm25` sparse vectors with IDF; and payload indexes for `doc_id`, `source_type`, `document_role`, `variant_applicability`, and `audit_status`.
- Synthetic Qdrant smoke indexed 4 chunks and returned one selected-policy hit and one regulatory hit in their separate pools. The selected-policy filter excluded non-selected/quarantined test data. Context packing assigned `P1` and `R1`; a stub generator was invoked exactly once.
- The real Qwen encoder, BGE reranker, and llama.cpp generation were not exercised. The generator adapter was tested with a mocked subprocess only; no real generator smoke result is claimed.

## Validation and runtime measurements

- `python -m pytest`: **74 passed**.
- `scripts/run_pipeline.py --help` and `scripts/build_corpus.py --help`: passed.
- Pylance diagnostics for the checked changed pipeline/CLI files: no errors. Chunker signature compatibility passed for 7 call sites.
- `git diff --check`: passed; Git emitted only line-ending normalization warnings.
- Pipeline latency, app peak memory, extraction throughput, Qwen dimension at runtime, reranker score, and real generator latency were not measured.
- UI smoke: not run. D10 remains unimplemented in this pipeline-only scope; no UI server was launched.

## Blockers and cut list

1. On Colab, start a Linux Qdrant **server** on the configured endpoint; do not substitute Qdrant local exact mode.
2. Verify the pinned Qwen embedding checkpoint loads and returns 1024 dimensions, BGE reranker scores a query/document pair, FastEmbed BM25 returns sparse indices/values offline, and the exact GGUF produces one bounded llama.cpp generation.
3. Place the corpus, source manifest, D01 slice manifest, and checkpoints at the paths in [colab_t4.yaml](../../configs/colab_t4.yaml), then run `python scripts/run_pipeline.py ingest --profile colab_t4`. Record extraction defects and runtime/memory measurements.
4. Do not use `ask` with a provisional or quarantined wording. The CLI intentionally rejects it. Only after owner audit releases a specific exact `doc_id` can the real answering path be exercised.
5. UI, evaluation, guardrail/refinement work, broad corpus ingestion, and D12-D17 decisions remain out of scope or deferred. No acceptance or owner audit is claimed.

The current gate record is [verification.json](../preflight/verification.json), and task states are tracked in [tasks.md](../../tasks.md).

## Parser selector follow-up

The owner requested an explicit switch while retaining pdfplumber as the default. Set `parser.type` in [base.yaml](../../configs/base.yaml) to `infinity`, or pass `--parser-type infinity` to `scripts/run_pipeline.py ingest`. The Colab profile points to `/content/models/Infinity-Parser3-Preview` and configures CUDA/float16. No automatic fallback occurs.

The optional adapter is [infinity_parser.py](../../src/clause_assist/infinity_parser.py). It uses the cached Apache-2.0 Transformers checkpoint at the configured path, checks the pinned `model.safetensors` SHA-256, renders pages individually, and records raw model output/JSON, layout categories, normalized bounding boxes, reading order, model revision, and prompt version. Generated text remains model-derived; the existing pypdf key-token cross-check must pass or the page stays quarantined.

Synthetic parser dispatch/conversion and mocked adapter tests pass. The actual checkpoint was not loaded: the local guard detects available system RAM below the 4,426,558,832-byte weight file and stops before model loading. Run the model-backed parser smoke on Colab; no successful Infinity generation is claimed here.

## Component-switch and React/FastAPI checkpoint

- Added a shared Pydantic experiment schema and component registry/factory surface.
- Added nine named experiment configs and thin list, validation, index, retrieval, e2e, and run-comparison scripts.
- Added FastAPI routes under `/api`, synthetic audited and provisional fixtures, in-memory sessions, and quarantine rejection.
- Added a working React/Vite console with exact-identity fields, claim context, evidence cards, answer states, and debug drawer.
- Frontend production build passed.
- Full Python suite passed with 82 tests.
- No real corpus PDF, model weight, Qdrant collection, Colab runtime, or generation smoke is claimed.
