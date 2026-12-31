# Run 1 Handoff

Date: 31 December 2026 (IST)
Branch: `feat/vs1-corpus-foundation`
Checkpoint commit: `e27a7b8` (`Build Run 1 corpus foundation`)
Push: none

## Outcome

Task 0 scaffolding, contracts, generated schemas, bootstrap preflight, corpus inventory, and both local spikes are complete and marked `ready_for_review`. VS1 corpus retrieval is **blocked pending owner audit**. No document was marked audited based only on filenames or automated text signals.

The corpus contains 92 HDFC ERGO PDFs and 6 IRDAI PDFs (98 total). This is 15 more than the frozen 83-document estimate. The Run 1 launch override is implemented in preflight and inventory; `requirements.md` v1.1 remains unchanged.

## Commit and verification

- Checkpoint: `e27a7b8` on `feat/vs1-corpus-foundation`.
- `uv lock --check --offline`: passed.
- `uv run --frozen --python 3.12 pytest`: **7 passed**.
- Bootstrap preflight: passed; report at [bootstrap_local_cpu.json](../preflight/bootstrap_local_cpu.json).
- Retrieval preflight: failed safely because there are 0 audited chunks and the index pointer is blocked; report at [retrieval_local_cpu.json](../preflight/retrieval_local_cpu.json).
- Acceptance preflight: blocked by missing generator/prompt artifacts, no offline-network smoke evidence, and the same retrieval blocker; report at [acceptance_local_cpu.json](../preflight/acceptance_local_cpu.json).
- Lockfile was resolved and installed with light prebuilt dependencies. No model download, API call, Colab run, UI server, browser download, or push occurred.
- The existing workspace edit to `prompts/run1_coding_agent.md` was preserved and excluded from the checkpoint. PDFs and generated index binaries remain ignored.

## Manifest and quarantine

- Manifest: [manifest.json](../corpus/manifest.json); SHA-256 dataset identity `94c475140c21e7f9a72236e84a2c280f048c4320eee5f408980090b8afc8dede`.
- Coverage: 98/98 records with file SHA-256, page count, text-layer density, and an explicit audit status.
- Exact byte-identical duplicate groups: 0.
- Text-layer check: 19 pages across 4 documents yielded no extracted text; 0 documents were entirely textless. These are scan/image-only candidates, not OCR-confirmed scans.
- Filename-only review hints (overlapping, not audited classifications): 9 possible non-health, 14 possible group-policy, 10 possible rider/addendum, and 3 possible non-policy/out-of-scope documents.
- Quarantine report: [quarantine_report.md](../corpus/quarantine_report.md). All 98 documents remain `pending` and quarantined until owner audit establishes exact identity, role, LOB, applicability, and relationships. Hint counts must not be interpreted as confirmed role counts.

## Extraction, chunking, and index

- Extraction report: [extraction.md](../corpus/extraction.md).
- Approved non-quarantined inputs: 0. Extraction quality and defect counts are therefore **not assessed**; no raw document text was admitted as retrievable content.
- Per-document chunk count: 0 for each of the 98 documents. No retrievable chunk exists without audited source identity and qualified citation metadata.
- A local SQLite FTS5 database and profile pointer were created with 0 chunks and status `blocked_no_audited_chunks`. This is not a usable full-corpus lexical index. Retrieval preflight correctly fails on the blocked pointer and empty chunk set.
- Vector smoke: [vector_smoke_run1.json](vector_smoke_run1.json) records `SKIPPED_NOT_CACHED`; `%USERPROFILE%\\.cache\\huggingface\\hub` was absent. No download was attempted.

## ADR evidence

### ADR-02

Evidence: [run1.md](../spikes/adr-02/run1.md) and [run1.json](../spikes/adr-02/run1.json). The measured set is 61 pages across two HDFC ERGO documents and one IRDAI document, each 18-24 pages. No loader page errors occurred.

- `pdfplumber_thin_border` provisionally leads for table capture: 41 tables / 487 non-empty cells, versus 0 tables from pdfplumber default. It took 15.343 seconds and extracted 172,671 characters.
- pdfplumber default: 15.054 seconds, 172,671 characters.
- pypdf 6.21.4: 5.099 seconds, 176,749 characters.
- pypdfium2 4.30.0: 0.830 seconds, 176,753 characters.
- Provisional choice: `pdfplumber_thin_border`, **not approved**. Table correctness, column order, clause fidelity, and primary-source licence verification still require owner review. The evidence does not claim that character count proves extraction quality.

### ADR-03

Evidence: [run1.md](../spikes/adr-03/run1.md) and [run1.json](../spikes/adr-03/run1.json). Versions recorded: Python 3.12.14, SQLite 3.53.1, pdfplumber 0.11.9, rank_bm25 0.2.2. No independent relevance labels were available.

- Clause-boundary: 78 candidates; clause ID detected on 75; section path on 72.
- Clause-plus-exception bundle: 74 candidates; clause ID on 71; section path on 68.
- Section windows: 175 candidates; 1,200-character cap; no clause IDs or qualified sections detected.
- Table-aware rules: 115 candidates; clause ID on 71; section path on 68.
- The longest candidate was 55,827 characters. It is not safe to index as-is; the full-corpus builder excludes chunks over 8,192 characters for rule-aware split or quarantine.
- Provisional choices: `clause_exception_bundle` and SQLite FTS5. These are architecture/completeness choices, not proven relevance winners. Quality and metadata require owner review.

## Tasks and owner decisions

`ready_for_review`: T0-01, T0-02, T0-03, T0-04, VS1-01, VS1-03, VS1-06, VS1-08.
`blocked`: VS1-02, VS1-04, VS1-05, VS1-07.
VS1-09 is this handoff and is ready after this report is committed.

Exact owner decisions requested for 1 January:

1. Review the 98 manifest records and confirm product, UIN, wording/effective version, retail/group scope, document role, LOB, plan variants, optional covers, and any same-UIN/revision relationships. Confirm which exact `doc_id` values may leave quarantine.
2. Resolve the 19 pages without extracted text across 4 documents: confirm scan/image-only status and quarantine or replace through the separately approved corpus process. No OCR was run.
3. Review the three ADR-02 PDFs page-by-page for table structure, reading order, and governing-rule fidelity; confirm or change the provisional loader. Verify licences against primary sources.
4. Review ADR-03 chunk samples and metadata, especially the 55,827-character candidate. Confirm bundle rules and qualify section/clause/page provenance before selecting any chunking baseline.
5. Confirm IRDAI document health scope, authority tier, effective/transitional dates, and supersession metadata; only then rerun extraction/chunking, build a non-empty FTS5 index, and rerun retrieval preflight.

No human or ADR approval was requested during this autonomous run. Provisional decisions do not constitute owner acceptance.
