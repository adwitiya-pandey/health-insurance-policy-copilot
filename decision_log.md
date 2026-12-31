# decision_log.md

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
Status: Proposed (Provisional), Run 1 local spike
Evidence path: `reports/spikes/adr-02/`

Context: multi-column layouts, tables, definition tables, symbols, headers, footers, and cross-page rules determine citation quality.

Options matrix:
- pdfplumber thin-border baseline: strong table and layout control, pure Python path. Baseline candidate.
- pdfplumber default: simpler, weaker border handling. Empirical candidate.
- pypdf: lightweight text extraction, weaker layout and table structure. Empirical candidate.
- pypdfium2: fast rendering and text access, layout logic still custom. Empirical candidate.
- Docling class heavy loader: deferred out of Run 1 due install and runtime weight; reconsider tomorrow only if local candidates fail gates.

Run 1 evidence: the selected 61-page torture set is `day2day-pw-476258543812` (20 pages), `critical-illness-policy-wordings-361994503788` (23 pages), and `irdai-insurance-products-regulations-2024` (18 pages). Dataset SHA-256: `94c475140c21e7f9a72236e84a2c280f048c4320eee5f408980090b8afc8dede`. `pdfplumber` thin-border mode found 41 tables and 487 non-empty cells with zero page errors; `pdfplumber` default found zero tables and zero page errors. pypdf extracted 176,749 characters in 5.099 seconds; pypdfium2 extracted 176,753 characters in 0.830 seconds. Thin-border pdfplumber extracted 172,671 characters in 15.343 seconds. These are mechanics, not correctness labels.

Decision: `pdfplumber_thin_border` is the Run 1 provisional loader baseline because it uniquely preserved table structure in the measured candidates and had no page extraction errors. Status remains `Proposed (Provisional)`; extracted table correctness, column order, and policy clause fidelity require owner page review before approval. Evidence: `reports/spikes/adr-02/run1.json` and `reports/spikes/adr-02/run1.md`. Package versions and installed licence metadata are recorded there; primary licence-source verification remains an owner review item.

Interview Defense: loader choice is proven on pages that break insurance wordings, not on average text volume. Defect flags matter as much as extracted characters because defective governing evidence must abstain.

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

Run 1 evidence: the same three-document 18-24 page subset yielded 78 clause-boundary chunks, 74 clause-plus-exception bundles, 175 section windows, and 115 table-aware candidates. The clause-plus-exception candidate had 71/74 chunks with a detected clause ID and 68/74 with a detected section path; table-aware produced 71/115 and 68/115. Max chunk lengths reached 55,827 characters, so large/unqualified chunks are not acceptable retrieval evidence and require rule-aware splitting or quarantine. FTS5 and rank_bm25 build/query timings and runtime versions are in `reports/spikes/adr-03/run1.json` and `reports/spikes/adr-03/run1.md`; no independent relevance labels were available.

Decision: `clause_plus_exception_bundle` is the Run 1 provisional chunker because it best aligns with the locked governing-rule completeness unit; oversized, unqualified, and table-only chunks remain excluded until metadata and rule structure are audited. `SQLite FTS5` is the provisional lexical index because it provides embedded persistence and metadata filtering without another service. These are provisional architecture baselines, not measured relevance winners. Status remains `Proposed (Provisional)` pending owner review.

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

Run 2 contract checkpoint: `regulatory_tag` is constrained to the four values `IRDAI_CLEAR_OVERRIDE`, `IRDAI_POTENTIAL_CONFLICT`, `IRDAI_APPLICABLE_NO_CONFLICT`, and `NO_APPLICABLE_IRDAI_PROVISION_RETRIEVED`. The contract currently uses `CLAUSE_POSITION_SUPPORTED`, `CONDITIONALLY_SUPPORTED`, `POLICY_SILENCE`, and `NOT_ASSESSED` for `clause_position`. Requirements v1.1 and the frozen design name the field but do not enumerate its values; this clause-position set is an implementation proposal pending owner confirmation, not a scope change.

Interview Defense: the LLM proposes language and relationships; deterministic code owns identity, citations, excerpts, arithmetic results, regulatory banner, and final display. False clear override is prevented by construction on authority, scope, and dates.

## ADR-06: UI framework, console interaction, and session implementation
Status: Proposed (Provisional), 60-minute hard-gate spike tomorrow
Evidence path: `reports/spikes/adr-06/`

Context: dense operations console must run offline on native Windows and live over Colab port serving, with modal revert, grouped clarification, progress, cancellation, supersession, expiry, debug drawer, and keyboard access.

Options matrix:
- NiceGUI: real dialogs, timers, drawer, chips, async interaction; offline assets and Colab WebSocket must be proven. Provisional baseline.
- Streamlit: fastest build and familiar Colab path; rerun model fights modal revert, timers, cancellation, clipboard, and focus control. Fallback.
- Gradio Blocks: strong ML demo path, weak dense console state model. Desk-check elimination.
- FastHTML plus HTMX: explicit HTML and accessibility control, highest hand-built interaction cost. Runner-up only.
- Reflex and React plus FastAPI: rejected by toolchain and schedule gates.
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
