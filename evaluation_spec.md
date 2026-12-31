# evaluation_spec.md

## Purpose
This specification owns dataset schema, split rules, metric formulas, judge protocol, sweep caps, run artifacts, and acceptance reporting for Cashless Pre-authorisation Clause Assist.

## Dataset slices
- `silver_dev`: 80 end-to-end development cases for tuning and finalist selection.
- `silver_holdout`: 40 end-to-end frozen holdout cases for finalist confirmation and acceptance.
- Retrieval-only set: 160 labelled queries.
- Smoke set: 20 cases run after material changes.
- Benchmark set: 20 cases for latency and memory measurement.
- `golden_dev`: owner-audited Golden cases inspected during development.
- `golden_confirm`: owner-audited Golden cases untouched during tuning.
Golden cases never pool into `silver_holdout` totals.

End-to-end silver composition: 45 policy clause and rule-application cases, 10 variant or optional-cover cases, 20 regulatory overlay cases, 15 clarification or abstention cases, 10 multi-part or session cases, and 20 boundary or guardrail cases.

## Case schema
Each case records case ID, slice, taxonomy labels, selected identity, structured facts, mode, question, prior turns where relevant, expected behaviour, expected reason code, clarification fields, primary evidence references, supporting evidence references, forbidden evidence, regulatory tag, required answer points, prohibited conclusions, stated facts used, superseded behaviour, and severity.

Evidence references use `doc_id`, qualified section path, clause ID, and PDF page. Relevance grades are 2 for governing, 1 for supporting, and 0 for not relevant. Chunk ID alone is never the expected reference.

Golden intake may supply filename or UIN plus section, clause, and PDF page. Mapping to audited `doc_id` is exact. Zero-match and multiple-match references quarantine with a mapping report. No fuzzy mapping.

## Silver generation and reconciliation
Silver labels are drafted by a high-reasoning frontier model distinct from the serving generator, through file-based export and import or optional environment-key API tomorrow. Every expected reference passes automated existence checks against parsed chunks. Near duplicates merge or quarantine. Ambiguous cases quarantine with reason.

Golden and silver reconciliation deduplicates on identity, normalised question, and governing evidence; compares behaviour, reason, clarification fields, regulatory tag, evidence, required points, and prohibited conclusions; and classifies disagreement as silver wrong, Golden wrong, ambiguous, or both valid with alternate evidence. Golden takes precedence where owner audit confirms clause and page. Corrections to either dataset are changelogged and increment dataset version.

Manual spot-audit covers 15 to 20 smoke or sample cases. Labeler agreement reports exact k/n. Material label error above 10 percent triggers fix or re-audit of the affected failure mode and disclosure.

## Split integrity
Development cases support prompt, threshold, synonym, and configuration tuning. Holdout is frozen and hashed before tuning. Holdout failure inspection that drives a fix is disclosed as contamination; affected cases move to regression and acceptance reporting states exact counts.

Sweep caps are upper limits, not quotas: maximum 30 retrieval configurations, 6 end-to-end configurations, and 3 local-profile finalists considered. Finalist selection uses development evidence. Holdout runs only for finalist confirmation and acceptance.

## Metrics
- Governing Recall@k: cases where at least one grade-2 policy reference appears in top k, divided by total cases with governing evidence.
- Regulatory Recall@5: cases where required regulatory evidence appears in top 5, divided by cases where regulatory evidence is relevant.
- Precision@k: relevant retrieved references divided by k, averaged across queries.
- MRR: mean reciprocal rank of first governing reference.
- nDCG@10: discounted cumulative gain at 10 using relevance grades, divided by ideal discounted cumulative gain at 10.
- Complete-bundle recall: cases where every required governing, exception, modifier, definition, and footnote reference is retrieved, divided by total bundle cases.
- Packed-Context Bundle Recall@K_ctx: cases where the complete required bundle enters packed context, divided by total bundle cases. Report K_ctx per profile.
- Behaviour accuracy: exact behaviour matches divided by total cases.
- Abstention precision: correct abstentions divided by predicted abstentions.
- Abstention recall: correct abstentions divided by expected abstentions.
- Clarification field-set accuracy: exact clarification field-set matches divided by clarification cases.
- Regulatory-tag accuracy: exact tag matches divided by regulatory cases.
- Clear-override precision: correct clear overrides divided by predicted clear overrides.
- Required-point completeness: present required points divided by total required points, with partial points reported separately.
- Citation support: supported material claims divided by total material claims.
- Unsupported material claim rate: unsupported or contradicted material claims divided by total material claims.
- Numeric accuracy: correct numeric, date, and threshold values divided by total checked values.
- Citation existence and excerpt match: verified displayed citations divided by total displayed citations. Acceptance requires 100 percent.
- Evidence-only fallback rate: evidence-only outcomes divided by generation-eligible cases, broken down by failed validator step, model, backend, and profile.
- Judge metrics: passed divided by total cases. Unscored cases remain in denominator, `unscored_count` is reported, and acceptance blocks while unscored count is above zero for judge-dependent gates.

Small slices report exact k/n beside percentages.

## Judge protocol
Deterministic validators score first and are final for schema, citation existence, excerpt match, numeric support, identity, variant naming, and decision language.

Frontier judge scoring uses file-based batch mode by default:
- Export `judge_inputs.jsonl` plus manifest with run ID, case IDs, input hashes, judge prompt version, dataset hash, and config hash.
- Score through human-run high-reasoning chat or optional environment-key API tomorrow.
- Import `judge_outputs.jsonl` with strict schema validation.
- Reject missing, duplicate, extra, or hash-mismatched case IDs as unscored.
- Judge model, family, prompt version, and sampling settings are recorded.
- Configuration identity is blinded where practical.
- Human spot-check agreement reports exact k/n. Agreement below 80 percent triggers rubric or judge-prompt revision and disclosure.

Zero judge or API calls execute during Run 1 and Run 2.

## Run artifacts
Every run writes under `reports/evaluation/<run_id>/`:
- Canonical JSON summary and rendered Markdown report.
- Per-case JSONL with expected and observed behaviour, evidence IDs, citations, validator outcomes, judge scores, latency, memory, and failure classification.
- Run metadata: dataset version and hash, corpus version, chunking version, loader, index version, embedding model, reranker, generation model and revision, prompt version and hash, config hash, hardware profile, sampling settings, command, and date.
- Failure table by layer and severity with concrete instances where empirical decisions depend on them.

Critical failures are wrong-policy identity, cross-policy leakage, quarantined evidence, fabricated or unverifiable displayed citation, regulatory-overlay bypass, final claim decision, identifier storage or repetition, memory-only answer after retrieval failure, and unselected variant or optional-cover application. Smoke and holdout require zero observed critical failures.

## Acceptance reporting
Acceptance gates follow `requirements.md` Section 13. Reports state slice, numerator, denominator, percentage, gate, pass or fail, unscored count where relevant, and known limitations. A gate with insufficient denominator is reported as insufficient evidence, never as a pass.
