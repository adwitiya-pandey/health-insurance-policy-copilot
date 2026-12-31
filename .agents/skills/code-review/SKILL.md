---
name: code-review
description: Review Clause Assist changes for locked-scope drift, citation and regulatory safety, session correctness, offline runtime rules, and evidence quality before owner review.
---

# Code Review Skill

Use this skill when reviewing a diff, checkpoint commit, slice handoff, or spike report for Cashless Pre-authorisation Clause Assist.

## Review order
1. Confirm branch is not `main`, changed files match task scope, and no PDFs, indexes, models, secrets, or real patient data are tracked.
2. Check requirements traceability: every changed behaviour maps to requirement IDs in `tasks.md`.
3. Check locked product rules: exact identity, no cross-policy leakage, IRDAI overlay on every policy question, no final claim decision, evidence-only answering, ephemeral session, synthetic facts only.
4. Check architecture boundaries: UI contains no pipeline logic, `SessionStore` stays framework-independent, generator writes draft only, deterministic code renders citations and excerpts.
5. Check routing precedence, grouped clarification, abstention without nearest-excerpt leakage, evidence-only without conclusion tags, hypothetical non-mutation, supersession through `stated_facts_used`, and identity reset scope.
6. Check validators: schema, citation existence, material-claim coverage, bundle completeness, numeric support, variant naming, decision language, stated-facts integrity, IRDAI gate downgrade, renderer invariants.
7. Check runtime rules: native Windows and Colab profiles, exclusive local residency, `psutil` memory measurement, subprocess termination, offline flags, no downloads or server launches in autonomous runs.
8. Check evaluation integrity: no holdout inspection for tuning, Golden slices separate from `silver_holdout`, unscored judge cases in denominator, exact k/n reporting.
9. Check evidence quality: ADR options matrices complete, hard-gate eliminations cite gate evidence, empirical rejections include `doc_id`, PDF page, and capped snippets.
10. Check tests: synthetic fixtures, hand-computed metric examples, schema drift test, bootstrap preflight result.

## Output format
Report findings by severity: critical, major, minor. Each finding names file, line or section, violated rule, concrete failure mode, and required fix. End with tasks safe to mark `ready_for_review`, tasks blocked, and exact owner decisions needed.

## Hard stops
Flag as critical any fabricated citation path, cross-policy evidence path, final-decision language path, identifier storage or repetition, regulatory-overlay bypass, holdout contamination, secret commit, model or PDF commit, or autonomous download, API call, server launch, or git push.
