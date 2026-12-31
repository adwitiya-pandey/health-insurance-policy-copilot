from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from clause_assist.application import ApplicationService, StaleRequestError
from clause_assist.contracts import Answer
from clause_assist.privacy import IdentifierDetectedError
from clause_assist.routing import RoutingSignals
from clause_assist.sessions import (
    CancellationToken,
    RequestCancelledError,
    SessionExpiredError,
    SessionStore,
    SessionVersionConflictError,
)

NOW = datetime(2026, 12, 31, 12, 0, tzinfo=timezone.utc)


def _answer() -> Answer:
    return Answer(
        behavior="ANSWERED",
        reason_code="synthetic-test",
        clause_position="CLAUSE_POSITION_SUPPORTED",
        short_answer=["Synthetic clause position [P1]."],
        stated_facts_used=["Age 40 [F1]."],
        stated_fact_ids=["F1"],
        footer="The human TPA and insurer decide the claim.",
        corpus_version="synthetic",
        index_version="synthetic",
        config_profile="local_cpu",
        timestamp=NOW.isoformat(),
    )


def test_store_returns_copies_and_enforces_compare_and_swap() -> None:
    store = SessionStore()
    initial = store.create(NOW)
    external = store.load(initial.session_id, NOW)
    external.facts["age"] = "40"
    assert store.load(initial.session_id, NOW).facts == {}

    updated = store.load(initial.session_id, NOW)
    updated.facts["age"] = "40"
    updated.state_version += 1
    store.save(updated, expected_state_version=0)
    with pytest.raises(SessionVersionConflictError):
        store.save(updated, expected_state_version=0)


def test_idle_expiry_is_exactly_30_minutes_and_removes_state() -> None:
    store = SessionStore()
    state = store.create(NOW)
    with pytest.raises(SessionExpiredError):
        store.load(state.session_id, NOW + timedelta(minutes=30))
    assert not store.contains(state.session_id)


def test_confirmed_identity_change_clears_session_but_cancel_is_noop() -> None:
    service = ApplicationService(SessionStore())
    state = service.create_session(NOW)
    state = service.update_structured_fields(state.session_id, {"age": "40"}, now=NOW)
    state = service.add_chat_fact(
        state.session_id,
        field_name="diagnosis",
        value="Synthetic condition",
        source_turn_id="turn-1",
        now=NOW,
    )

    cancelled = service.change_identity(state.session_id, "doc-2", confirmed=False, now=NOW)
    assert cancelled.identity_doc_id is None
    assert cancelled.facts["age"] == "40"
    confirmed = service.change_identity(state.session_id, "doc-2", confirmed=True, now=NOW)
    assert confirmed.identity_doc_id == "doc-2"
    assert confirmed.facts == {}
    assert confirmed.chat_facts == []
    assert confirmed.answers == []
    assert confirmed.turns == []


def test_hypothetical_does_not_mutate_and_fact_correction_supersedes_used_answer() -> None:
    service = ApplicationService(SessionStore())
    state = service.create_session(NOW)
    state = service.update_structured_fields(state.session_id, {"age": "40", "zone": "A"}, now=NOW)
    context, _ = service.begin_request(state.session_id, RoutingSignals(), now=NOW)
    service.record_answer(
        context,
        _answer(),
        stated_facts_used={"age": "40"},
        now=NOW,
    )
    second_context, _ = service.begin_request(state.session_id, RoutingSignals(), now=NOW)
    service.record_answer(
        second_context,
        _answer(),
        stated_facts_used={"zone": "A"},
        now=NOW,
    )
    before = service.get_session(state.session_id, NOW)
    preview = service.hypothetical(state.session_id, {"age": "41"}, now=NOW)
    assert preview.facts["age"] == "41"
    assert service.get_session(state.session_id, NOW).facts == before.facts

    corrected = service.correct_facts(state.session_id, {"age": "41"}, now=NOW)
    assert corrected.answers[0].superseded
    assert not corrected.answers[1].superseded
    assert corrected.facts["zone"] == "A"


def test_submitted_question_is_screened_and_cancelled_request_cannot_record_answer() -> None:
    service = ApplicationService(SessionStore())
    state = service.create_session(NOW)
    with pytest.raises(IdentifierDetectedError) as error:
        service.submit_question(
            state.session_id,
            "Contact person@example.com",
            RoutingSignals(),
            now=NOW,
        )
    assert "person@example.com" not in str(error.value)
    assert service.get_session(state.session_id, NOW).turns == []
    with pytest.raises(IdentifierDetectedError):
        service.update_structured_fields(
            state.session_id,
            {"person@example.com": "synthetic"},
            now=NOW,
        )

    context, _ = service.submit_question(state.session_id, "Synthetic question", RoutingSignals(), now=NOW)
    service.cancel(context.cancellation)
    with pytest.raises(RequestCancelledError):
        service.record_answer(context, _answer(), stated_facts_used={}, now=NOW)


def test_generated_answer_is_screened_before_session_storage() -> None:
    service = ApplicationService(SessionStore())
    state = service.create_session(NOW)
    context, _ = service.begin_request(state.session_id, RoutingSignals(), now=NOW)
    answer = _answer().model_copy(update={"what_could_change": ["Contact person@example.com [P1]."]})
    with pytest.raises(IdentifierDetectedError):
        service.record_answer(context, answer, stated_facts_used={}, now=NOW)
    assert service.get_session(state.session_id, NOW).answers == []


def test_stale_request_is_discarded_after_session_version_changes() -> None:
    service = ApplicationService(SessionStore())
    state = service.create_session(NOW)
    context, _ = service.begin_request(state.session_id, RoutingSignals(), now=NOW)
    service.update_structured_fields(state.session_id, {"age": "40"}, now=NOW)
    with pytest.raises(StaleRequestError):
        service.record_answer(context, _answer(), stated_facts_used={}, now=NOW)


def test_cancellation_token_is_request_scoped() -> None:
    token = CancellationToken.create()
    token.cancel()
    assert token.cancelled
    with pytest.raises(Exception, match=token.request_id):
        token.raise_if_cancelled()
