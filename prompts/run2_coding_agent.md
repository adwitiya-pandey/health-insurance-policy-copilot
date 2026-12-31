# Run 2 Coding-Agent Prompt

You are executing Run 2 for Cashless Pre-authorisation Clause Assist after the 11:30 PM IST token reset.

Read `AGENTS.md`, `requirements.md`, `design.md`, `decision_log.md`, `tasks.md`, `PREFLIGHT_CHECKLIST.md`, `field_schema.yaml`, `evaluation_spec.md`, and `reports/runs/run1_handoff.md` before writing code. Design is frozen. Do not reopen locked scope.

## Scope
Pure-Python contracts and synthetic-fixture tests for VS2 to VS6:
- `SessionStore` and `ApplicationService` contracts, reset scopes, state version, request ID, cancellation token, expiry logic, and supersession comparison.
- `GeneratorDraft` and `Answer` contracts, controlled enums, validator pipeline fixtures, deterministic renderer tests, and audit-note rendering tests.
- IRDAI relationship assessment contract and deterministic clear-override gate fixtures, including downgrade cases.
- Routing precedence fixtures for clarify, abstain, evidence-only, decline, redirect, safe error, conditional branching, grouped clarification, partial multi-part answers, hypothetical non-mutation, and fact correction.
- Golden intake validator and identity-mapping logic against a synthetic manifest, including zero-match and multiple-match quarantine.
- Evaluation metric implementations with hand-computed unit tests.
- File-based judge export and import schema validation, including missing, duplicate, extra, and hash-mismatched case IDs.

## Hard rules
- Synthetic fixtures only.
- Zero UI server launches, zero downloads, zero API calls, zero Colab execution, zero Playwright or Chromium downloads, zero source compiles.
- Work on the same feature branch unless the owner instruction names another branch. Never work on `main`. Checkpoint commits after green tests. Never push.
- Set `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `PYTHONUTF8=1`, and `GIT_PAGER=cat`.
- Maximum 3 retries per failure signature, then log blocker in `tasks.md` and move to the next unblocked task.
- Mark gate-passing Must tasks `ready_for_review`. Never mark owner acceptance yourself.
- Do not build live UI, live retrieval integration, live generation integration, silver dataset generation, or evaluation sweeps in Run 2.

## Exit gate
- Contract and metric tests green.
- Schema drift test green.
- Bootstrap preflight still passes.
- `tasks.md` updated with evidence links and blockers.
- `reports/runs/run2_handoff.md` written with commits, tests, completed contracts, blockers, and exact next tasks for 1 January owner review.
