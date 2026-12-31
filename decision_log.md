# decision_log.md

## D01-D11 owner lock and 1 January 2027 D02 amendment

### Synthetic switch/UI checkpoint, 1 January 2027

- Component switches, experiment manifests, thin evaluation scripts, React/Vite console, and FastAPI same-origin scaffolding are implemented as synthetic/mock surfaces.
- This checkpoint does not reclassify any quarantined document, load a real embedder/reranker/generator, ingest the corpus, or claim Colab/G1 verification.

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

Each ADR records context, options matrix, hard gates, selected baseline, evidence path, consequences, and Interview Defense. Clear spike winners are marked `Proposed (Provisional)` and work proceeds without approval pause. Empirical rejection requires concrete instances with `doc_id`, PDF page, and capped snippets.

## ADR-01: Corpus manifest, audit, and quarantine
Status: Proposed (Provisional)
Evidence path: `reports/spikes/adr-01/`

Context: 77 HDFC ERGO PDFs plus 6 IRDAI PDFs contain duplicates, revised wordings, non-health products, group policies, riders, addenda, and at least one scanned regulatory file. Exact identity must resolve before answering.

Options matrix:
- Filename-only identity: fast, fails duplicate UIN and revised wording cases. Rejected by hard gate.
- Manual spreadsheet manifest: flexible, weak hash and schema enforcement. Rejected by reproducibility gate.
- Audited manifest with stable `doc_id`, SHA-256, role, line of business, applicability, audit status, and quarantine: selected baseline.

Decision: manifest-constrained identity only. Unresolved duplicates and out-of-scope documents quarantine from dropdowns and retrieval.

Interview Defense: identity is a safety boundary, not a UI convenience. Hash, role, applicability, and quarantine state make wrong-policy leakage mechanically preventable and auditable.

## ADR-02: PDF extraction loader
Status: Owner amended 1 January 2027: pdfplumber selected for this build; spike evidence remains provisional
Evidence path: `reports/spikes/adr-02/`

Context: multi-column layouts, tables, definition tables, symbols, headers, footers, and cross-page rules determine citation quality.

Options matrix:
- pdfplumber thin-border baseline: strong table and layout control, pure Python path. Baseline candidate.
- pdfplumber default: simpler, weaker border handling. Empirical candidate.
- pypdf: lightweight text extraction, weaker layout and table structure. Empirical candidate.
- pypdfium2: fast rendering and text access, layout logic still custom. Empirical candidate.
- Docling class heavy loader: deferred out of Run 1 due install and runtime weight; reconsider tomorrow only if local candidates fail gates.

Decision rule: select by torture-set extraction quality, defect transparency, runtime, licence, and reproducibility. Record failures with `doc_id` and PDF page.

Interview Defense: loader choice is proven on pages that break insurance wordings, not on average text volume. Defect flags matter as much as extracted characters because defective governing evidence must abstain.

### Owner-approved D02 amendment, 1 January 2027

- **Change:** Use pdfplumber by default for embedded PDF text and table extraction.
- **Reason:** The owner explicitly chose the already-installed text/table loader after the parser checkpoint was identified as a 4.12 GiB local weight file and local model smokes could not be run with available RAM.
- **Scope:** Read pages independently; preserve page numbers, extracted text, word/character bounding boxes, reading order, table rows plus serialized HTML, raw extraction metadata, pdfplumber version, and extraction-settings version. Use pypdf only to compare clause identifiers and numeric/date/percentage tokens.
- **Limitations:** The pdfplumber path performs no OCR or vision layout interpretation. Image-only pages are quarantined. Complex/borderless tables and multi-column ordering may be defective; pypdf is not a fallback parser. Citation use still requires provenance and cross-check success.
- **Affected requirements:** R16 extraction/provenance and R18 corpus/index readiness; `requirements.md` v1.1 is unchanged and remains the authoritative product baseline.
- **Evaluation impact:** Parser checkpoint/model latency and parser-model smoke are no longer applicable. Existing extraction-quality labels remain unreviewed; page-level table/order fidelity still requires Colab smoke and owner review before evidence is trusted.
- **Run sequencing:** Owner directed implementation before remaining embedder, reranker, and generator runtime smokes; G1 remains blocked until those smokes pass in the approved Colab workflow. This is not a claim that the pipeline is already verified end-to-end.

### Owner-requested parser selector follow-up, 1 January 2027

- **Change:** Keep `pdfplumber` as the configuration default and add explicit `parser.type` / `--parser-type` selection for `infinity`.
- **Infinity implementation:** Use the cached `infly/Infinity-Parser3-Preview` Transformers checkpoint locally, render and parse one page at a time, and record raw output/JSON, layout categories, normalized bounding boxes, reading order, model revision, and prompt version.
- **Safety:** No automatic fallback. Infinity output is model-derived; the existing pypdf token cross-check is still required, and pages without a usable embedded-text comparison or with mismatches remain quarantined.
- **Verification:** Parser conversion and dispatch are covered by synthetic tests. The checkpoint was not loaded because available local RAM is below the checkpoint weight size; model-backed parsing remains unverified and should be tested on Colab.

## ADR-03: Chunking and lexical index
Status: Proposed (Provisional), Run 1 local spike
Evidence path: `reports/spikes/adr-03/`

Context: governing rule, condition, exception, footnote, definition, and modifier must travel together without flooding context.

Options matrix:
- Clause-boundary chunks: precise citations, risk separating exception from rule.
- Clause plus exception bundle chunks: stronger completeness, larger chunks.
- Section-window chunks with clause metadata: better recall, weaker citation precision.
- Table-aware rule chunks: preserves header, row, unit, variant, and footnote; more extraction complexity.
- SQLite FTS5 lexical index: embedded, transactional, profile-scoped pointer, no extra service. Baseline candidate.
- rank_bm25: simple Python BM25, weaker persistence and filtering integration. Empirical candidate.

Decision rule: select by bundle completeness, citation precision, index build time, query latency, and metadata integrity.

Interview Defense: chunking is a legal-completeness decision disguised as a retrieval parameter. The bundle, not the nearest paragraph, is the unit of safe answering.

## ADR-04: Retrieval, embedding, fusion, and reranking stack
Status: Proposed (Provisional), Colab spike tomorrow
Evidence path: `reports/spikes/adr-04/`

Context: policy evidence hard-filters to selected `doc_id`; IRDAI evidence retrieves separately on every policy question. Local CPU and Colab T4 must share behaviour through config.

Options matrix:
- Lexical only: transparent and fast, weak paraphrase recall.
- Dense only: strong semantic recall, weak exact clause, code, and threshold matching.
- Hybrid lexical plus dense with fusion: selected architecture baseline, exact terms and paraphrase both covered.
- Hybrid plus reranker: stronger packed-context precision, added latency and memory; selected only where measured gain justifies cost.
- Hosted embedding or reranking API: rejected by offline, privacy, and no-paid-API gates.

Decision rule: staged funnel inside caps of 30 retrieval configurations, 6 end-to-end configurations, and 3 local finalists considered. Metrics include governing Recall@5 and Recall@10, regulatory Recall@5, bundle recall, Packed-Context Bundle Recall@K_ctx, MRR, nDCG@10, latency, and memory.

Interview Defense: separate policy and regulatory pools prevent either source from crowding out the other. Hard identity filtering is enforced before ranking, so relevance can never excuse cross-policy leakage.

## ADR-05: Generator, structured answering, citation validation, and IRDAI conflict handling
Status: Proposed (Provisional), Colab and native Windows spike tomorrow
Evidence path: `reports/spikes/adr-05/`

Context: one generator call must produce claims, conditions, branches, sub-answers, arithmetic structure, and IRDAI relationship proposals inside local CPU latency and memory limits.

Options matrix:
- Pure deterministic IRDAI keyword rules: transparent, misses paraphrased contradictions.
- Pure LLM override declaration: flexible, allows non-mandatory guidance, wrong periods, or out-of-scope provisions to trigger clear override. Rejected by hard safety gate.
- Hybrid LLM per-chunk proposal plus deterministic audited-metadata clear-override gate: selected baseline.
- Llama and Gemma class generators: eliminated at desk-check by permissive licence gate.
- Paid generator API: rejected by offline, privacy, and no-paid-API gates.
- Multi-agent or repair-loop generation: rejected by one-call rule and local latency.

Decision: constrained `GeneratorDraft`, alias-only citations, deterministic rendering, validator pipeline, evidence-only fallback, structured arithmetic, and metadata-gated IRDAI override. Local runtime prefers native Windows `llama-cli.exe` subprocess with verified reasoning-off flag. Colab runtime is selected by measured quality, latency, memory, and structured-output reliability.

Interview Defense: the LLM proposes language and relationships; deterministic code owns identity, citations, excerpts, arithmetic results, regulatory banner, and final display. False clear override is prevented by construction on authority, scope, and dates.

## ADR-06: UI framework, console interaction, and session implementation
Status: Proposed (Provisional), 60-minute hard-gate spike tomorrow
Evidence path: `reports/spikes/adr-06/`

Context: dense operations console must run offline on native Windows and live over Colab port serving, with modal revert, grouped clarification, progress, cancellation, supersession, expiry, debug drawer, and keyboard access.

Options matrix:
- NiceGUI: superseded by D10 React.js.
- Streamlit: superseded by D10 React.js; not a fallback unless owner reopens D10.
- Gradio Blocks: strong ML demo path, weak dense console state model. Desk-check elimination.
- FastHTML plus HTMX: explicit HTML and accessibility control, highest hand-built interaction cost. Runner-up only.
- React plus FastAPI: locked by D10 and D11.
- Application-owned `SessionStore`: selected. Framework session state, browser storage, and database sessions rejected.

Decision rule: NiceGUI must pass zero-external-request offline gate and live Colab interaction gate inside 60 minutes. Failure triggers Streamlit fallback against the same `ApplicationService` and `SessionStore`.

Interview Defense: session behaviour is domain logic, not framework state. Decoupling it makes the UI replaceable under schedule pressure without weakening reset, expiry, or supersession rules.

## ADR-07: Evaluation dataset, judging, and acceptance evidence
Status: Proposed (Provisional)
Evidence path: `reports/spikes/adr-07/`

Context: component selection needs scale, while acceptance needs owner-audited correctness and honest small-sample reporting.

Options matrix:
- Manual testing only: fast, no repeatable metrics or regression proof. Rejected.
- Silver only: scales, label errors become false ground truth. Rejected as sole evidence.
- Golden only: owner-audited, too small alone for sweeps and not blind. Rejected as sole evidence.
- Golden plus silver hybrid: selected baseline.
- Generic RAG framework as core evaluator: misses identity, variant, IRDAI override, supersession, and citation-existence gates. Desk-check elimination.
- Custom deterministic-first evaluator: selected.

Decision: exact Golden mapping with quarantine on zero-match or multiple-match, separate `golden_dev` and `golden_confirm` slices, frozen hashed `silver_holdout`, file-based frontier judge batch, unscored cases in denominator and blocking acceptance, exact k/n reporting.

Interview Defense: Golden anchors truth, silver gives sweep scale, disagreement exposes label defects, and holdout remains untouched by tuning. Percentages never hide small denominators.
