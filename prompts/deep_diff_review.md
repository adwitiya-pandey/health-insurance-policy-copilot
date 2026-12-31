# Deep Diff Review Prompt

Review the supplied diff for Cashless Pre-authorisation Clause Assist against `requirements.md` v1.1, `design.md`, `decision_log.md`, `AGENTS.md`, `tasks.md`, `field_schema.yaml`, and `evaluation_spec.md`.

Do not summarise the diff generically. Hunt for concrete failure modes.

## Review lenses
1. Identity and corpus: wrong-policy leakage, unresolved duplicate exposure, quarantined evidence retrieval, rider or addendum treated as base policy, non-health or group-policy leakage.
2. Retrieval and packing: hard filter bypass, variant or optional-cover exclusion of base clauses, topic tag used as hard filter, regulatory pool crowding, incomplete governing bundle, retrieval text presented as verbatim evidence.
3. Routing and session: clarification interrogation, abstention excerpt leakage, evidence-only conclusion tags, hypothetical mutation, supersession under-reporting, identity reset scope error, expiry or refresh persistence.
4. Generation and validation: second LLM call, repair loop, citation transcription by LLM, unsupported numbers, unselected variant naming, final-decision language, arithmetic computed by LLM, unstated convention silently chosen.
5. IRDAI handling: clear override without audited mandatory authority, wrong scope or period, missing same-subject evidence, exception ignored, potential conflict suppressed, none-retrieved wording overstated.
6. Runtime and stop-mode: WSL2 assumption, Unix-only memory API, model co-residency on local CPU, download or server launch in autonomous path, interactive subprocess, missing timeout, retry loop, git push, secret or model commit.
7. UI and accessibility: event-loop blocking, cancel acknowledgement delay, modal cancel not reverting, colour-only state, focus loss, raw HTML rendering, identifier warning drift between client and server.
8. Evaluation integrity: fuzzy Golden mapping, Golden pooled into holdout, holdout inspection for tuning, unscored judge denominator exclusion, percentage without k/n, fabricated disagreement evidence.
9. Traceability: ADR renumbering, controlled-tag invention, requirement ID mismatch, task marked done without owner review, spike evidence missing options matrix or failure instances.

## Output
List findings by severity: critical, major, minor. For each finding give file and line or section, violated locked rule, concrete input or state that triggers failure, user-visible consequence, and smallest correct fix. End with merge recommendation: block, fix then review, or ready for owner review. Name exact tests that must be added or re-run.
