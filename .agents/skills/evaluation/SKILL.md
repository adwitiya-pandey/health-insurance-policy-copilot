---
name: evaluation
description: Run Clause Assist evaluation with Golden and silver slice isolation, frozen holdout integrity, file-based judge scoring, deterministic-first metrics, and exact k/n acceptance reporting.
---

# Evaluation Skill

Use this skill for Golden mapping, silver generation, reconciliation, staged sweeps, judge scoring, holdout confirmation, and acceptance reporting.

## Authoritative source
`evaluation_spec.md` owns dataset schema, metric formulas, judge protocol, sweep caps, and acceptance reporting. This skill owns workflow and guardrails only. Do not copy formulas into run notes where they can drift.

## Workflow
1. Run staged preflight for the profile and stage that match the work: `bootstrap` for synthetic contract tests, `retrieval` for retrieval sweeps, `acceptance` for demo and evaluation acceptance.
2. Verify dataset version, dataset hash, corpus version, index pointer, config hash, prompt hash, and model revisions before scoring.
3. Map Golden filename or UIN references to audited `doc_id` values exactly. Quarantine zero-match and multiple-match references. Never fuzzy-map.
4. Keep slices separate: `silver_dev`, `silver_holdout`, `golden_dev`, and `golden_confirm`. Never pool Golden into `silver_holdout`.
5. Tune only on development evidence. Verify holdout hash before finalist confirmation. Do not inspect holdout failures for tuning.
6. Run deterministic validators before judge scoring.
7. Export judge inputs as `judge_inputs.jsonl` with manifest and input hashes. Import `judge_outputs.jsonl` only after strict schema and hash validation.
8. Report judge metrics as passed divided by total cases, with `unscored_count` explicit. Block acceptance while unscored count is above zero for judge-dependent gates.
9. Report every small-slice metric as exact k/n beside percentage.
10. Write run artifacts under `reports/evaluation/<run_id>/` with per-case JSONL, summary JSON, Markdown report, failure table, and run metadata.

## Guardrails
- Zero API calls during Run 1 and Run 2.
- Evaluation labels never enter corpus, index, or prompt.
- Silver-only conclusions are never presented as ground truth.
- Golden precedence applies only where owner audit confirms clause and page; corrections are changelogged.
- Critical failures stop acceptance regardless of aggregate score.
- A gate with insufficient denominator reports insufficient evidence, never a pass.

## Handoff
Report slice counts, mapping quarantine counts, reconciliation disagreements, sweep configurations used against caps, finalist selection evidence, holdout hash verification, judge unscored count, acceptance gates with k/n, critical failures, and exact owner decisions needed.
