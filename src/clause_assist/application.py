from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
from typing import Literal, Mapping

from clause_assist.contracts import Answer, ChatFact, SessionAnswer, SessionState, SessionTurn
from clause_assist.routing import RoutingDecision, RoutingSignals, route_question
from clause_assist.privacy import require_deidentified_text
from clause_assist.sessions import (
    CancellationToken,
    RequestContext,
    SessionStore,
    SessionVersionConflictError,
    normalize_datetime,
)

FollowUpRoute = Literal[
    "new_decision_point",
    "follow_up_on_prior_answer",
    "fact_correction",
    "hypothetical",
]


class StaleRequestError(RuntimeError):
    pass


class ApplicationService:
    """Framework-independent coordinator; retrieval and generation are injected elsewhere."""

    def __init__(self, session_store: SessionStore) -> None:
        self._sessions = session_store

    def create_session(self, now: datetime | None = None) -> SessionState:
        return self._sessions.create(now)

    def get_session(self, session_id: str, now: datetime | None = None) -> SessionState:
        return self._sessions.load(session_id, now)

    def update_structured_fields(
        self,
        session_id: str,
        updates: Mapping[str, str],
        *,
        now: datetime | None = None,
    ) -> SessionState:
        require_deidentified_text(" ".join(updates.keys()))
        for value in updates.values():
            require_deidentified_text(value)
        state = self._sessions.load(session_id, now)
        expected_version = state.state_version
        state.facts.update(updates)
        state.state_version += 1
        state.last_activity_at = normalize_datetime(now).isoformat()
        return self._sessions.save(state, expected_state_version=expected_version)

    def change_identity(
        self,
        session_id: str,
        new_doc_id: str,
        *,
        confirmed: bool,
        now: datetime | None = None,
    ) -> SessionState:
        state = self._sessions.load(session_id, now)
        if not confirmed:
            return state
        if not new_doc_id.strip():
            raise ValueError("A confirmed identity change requires a non-empty doc_id.")
        cleared = self._sessions.reset(session_id, now)
        expected_version = cleared.state_version
        cleared.identity_doc_id = new_doc_id.strip()
        cleared.state_version += 1
        cleared.last_activity_at = normalize_datetime(now).isoformat()
        return self._sessions.save(cleared, expected_state_version=expected_version)

    def add_chat_fact(
        self,
        session_id: str,
        *,
        field_name: str,
        value: str,
        source_turn_id: str,
        now: datetime | None = None,
    ) -> SessionState:
        require_deidentified_text(field_name)
        require_deidentified_text(value)
        state = self._sessions.load(session_id, now)
        expected_version = state.state_version
        state.chat_facts.append(
            ChatFact(
                fact_id=f"fact-{len(state.chat_facts) + 1}",
                field_name=field_name,
                value=value,
                source_turn_id=source_turn_id,
            )
        )
        state.state_version += 1
        state.last_activity_at = normalize_datetime(now).isoformat()
        return self._sessions.save(state, expected_state_version=expected_version)

    def correct_facts(
        self,
        session_id: str,
        corrections: Mapping[str, str],
        *,
        now: datetime | None = None,
    ) -> SessionState:
        state = self._sessions.load(session_id, now)
        require_deidentified_text(" ".join(corrections.keys()))
        for value in corrections.values():
            require_deidentified_text(value)
        expected_version = state.state_version
        changed = {
            key: value
            for key, value in corrections.items()
            if state.facts.get(key) != value
        }
        if not changed:
            return state
        state.facts.update(changed)
        for record in state.answers:
            if any(
                field_name in record.stated_facts_used
                and record.stated_facts_used[field_name] != state.facts.get(field_name)
                for field_name in changed
            ):
                record.superseded = True
        state.state_version += 1
        state.last_activity_at = normalize_datetime(now).isoformat()
        return self._sessions.save(state, expected_state_version=expected_version)

    def hypothetical(
        self,
        session_id: str,
        proposed_facts: Mapping[str, str],
        *,
        now: datetime | None = None,
    ) -> SessionState:
        for value in proposed_facts.values():
            require_deidentified_text(value)
        state = deepcopy(self._sessions.load(session_id, now))
        state.facts.update(proposed_facts)
        return state

    def begin_request(
        self,
        session_id: str,
        signals: RoutingSignals,
        *,
        now: datetime | None = None,
    ) -> tuple[RequestContext, RoutingDecision]:
        state = self._sessions.load(session_id, now)
        return RequestContext.create(state), route_question(signals)

    def submit_question(
        self,
        session_id: str,
        question: str,
        signals: RoutingSignals,
        *,
        now: datetime | None = None,
    ) -> tuple[RequestContext, RoutingDecision]:
        require_deidentified_text(question)
        state = self._sessions.load(session_id, now)
        expected_version = state.state_version
        token = CancellationToken.create()
        state.turns.append(
            SessionTurn(
                turn_id=f"turn-{len(state.turns) + 1}",
                role="agent",
                text=question,
                created_at=normalize_datetime(now).isoformat(),
                request_id=token.request_id,
            )
        )
        state.state_version += 1
        state.last_activity_at = normalize_datetime(now).isoformat()
        stored = self._sessions.save(state, expected_state_version=expected_version)
        return (
            RequestContext(
                request_id=token.request_id,
                session_id=stored.session_id,
                state_version=stored.state_version,
                cancellation=token,
            ),
            route_question(signals),
        )

    def record_turn(
        self,
        context: RequestContext,
        *,
        role: Literal["agent", "assistant"],
        text: str,
        now: datetime | None = None,
    ) -> SessionState:
        require_deidentified_text(text)
        context.cancellation.raise_if_cancelled()
        state = self._sessions.load(context.session_id, now)
        if state.state_version != context.state_version:
            raise StaleRequestError("Request state version no longer matches the session.")
        expected_version = state.state_version
        state.turns.append(
            SessionTurn(
                turn_id=f"turn-{len(state.turns) + 1}",
                role=role,
                text=text,
                created_at=normalize_datetime(now).isoformat(),
                request_id=context.request_id,
            )
        )
        state.state_version += 1
        state.last_activity_at = normalize_datetime(now).isoformat()
        try:
            return self._sessions.save(state, expected_state_version=expected_version)
        except SessionVersionConflictError as exc:
            raise StaleRequestError("Session changed while the request was being recorded.") from exc

    def record_answer(
        self,
        context: RequestContext,
        answer: Answer,
        *,
        stated_facts_used: Mapping[str, str],
        now: datetime | None = None,
    ) -> SessionState:
        texts = [
            *answer.short_answer,
            *answer.conditions,
            *answer.stated_facts_used,
            *answer.what_could_change,
            *stated_facts_used.values(),
        ]
        for sub_answer in answer.sub_answers:
            texts.extend(sub_answer.short_answer)
            texts.extend(sub_answer.conditions)
            texts.append(sub_answer.question)
        if answer.override_banner is not None:
            texts.append(answer.override_banner)
        for text in texts:
            require_deidentified_text(text)
        context.cancellation.raise_if_cancelled()
        state = self._sessions.load(context.session_id, now)
        if state.state_version != context.state_version:
            raise StaleRequestError("Request state version no longer matches the session.")
        expected_version = state.state_version
        state.answers.append(
            SessionAnswer(
                answer_id=f"answer-{len(state.answers) + 1}",
                answer=answer,
                stated_facts_used=dict(stated_facts_used),
            )
        )
        state.state_version += 1
        state.last_activity_at = normalize_datetime(now).isoformat()
        try:
            return self._sessions.save(state, expected_state_version=expected_version)
        except SessionVersionConflictError as exc:
            raise StaleRequestError("Session changed while the answer was being recorded.") from exc

    def cancel(self, token: CancellationToken) -> None:
        token.cancel()

    def reset(self, session_id: str, now: datetime | None = None) -> SessionState:
        return self._sessions.reset(session_id, now)
