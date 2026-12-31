from __future__ import annotations

import threading
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Final
from uuid import uuid4

from clause_assist.contracts import SessionState

IDLE_TIMEOUT: Final = timedelta(minutes=30)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def normalize_datetime(value: datetime | None) -> datetime:
    result = value or utc_now()
    if result.tzinfo is None:
        raise ValueError("Session clock values must include a timezone.")
    return result.astimezone(timezone.utc)


def parse_timestamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Session timestamps must include a timezone.")
    return parsed.astimezone(timezone.utc)


class SessionExpiredError(ValueError):
    pass


class SessionNotFoundError(KeyError):
    pass


class SessionVersionConflictError(RuntimeError):
    pass


class SessionStore:
    """In-memory only session storage; no persistence adapter is provided."""

    def __init__(self) -> None:
        self._states: dict[str, SessionState] = {}
        self._lock = threading.RLock()

    def create(self, now: datetime | None = None) -> SessionState:
        timestamp = normalize_datetime(now).isoformat()
        state = SessionState(
            session_id=str(uuid4()),
            created_at=timestamp,
            last_activity_at=timestamp,
        )
        with self._lock:
            self._states[state.session_id] = state
        return deepcopy(state)

    def load(self, session_id: str, now: datetime | None = None) -> SessionState:
        current_time = normalize_datetime(now)
        with self._lock:
            state = self._states.get(session_id)
            if state is None:
                raise SessionNotFoundError(session_id)
            if current_time - parse_timestamp(state.last_activity_at) >= IDLE_TIMEOUT:
                del self._states[session_id]
                raise SessionExpiredError(session_id)
            return deepcopy(state)

    def save(
        self,
        state: SessionState,
        *,
        expected_state_version: int,
    ) -> SessionState:
        with self._lock:
            current = self._states.get(state.session_id)
            if current is None:
                raise SessionNotFoundError(state.session_id)
            if current.state_version != expected_state_version:
                raise SessionVersionConflictError(
                    f"Expected version {expected_state_version}; current version is {current.state_version}."
                )
            if state.state_version != expected_state_version + 1:
                raise ValueError("A saved state must advance state_version by exactly one.")
            if parse_timestamp(state.last_activity_at) < parse_timestamp(current.last_activity_at):
                raise ValueError("last_activity_at cannot move backwards.")
            self._states[state.session_id] = deepcopy(state)
            return deepcopy(state)

    def reset(self, session_id: str, now: datetime | None = None) -> SessionState:
        with self._lock:
            current = self._states.get(session_id)
            if current is None:
                raise SessionNotFoundError(session_id)
            current_time = normalize_datetime(now)
            if current_time - parse_timestamp(current.last_activity_at) >= IDLE_TIMEOUT:
                del self._states[session_id]
                raise SessionExpiredError(session_id)
            timestamp = current_time.isoformat()
            fresh = SessionState(
                session_id=current.session_id,
                created_at=timestamp,
                last_activity_at=timestamp,
                state_version=current.state_version + 1,
            )
            self._states[session_id] = fresh
        return deepcopy(fresh)

    def touch(self, session_id: str, now: datetime | None = None) -> SessionState:
        state = self.load(session_id, now)
        previous_version = state.state_version
        timestamp = normalize_datetime(now).isoformat()
        state.last_activity_at = timestamp
        state.state_version += 1
        return self.save(state, expected_state_version=previous_version)

    def contains(self, session_id: str) -> bool:
        with self._lock:
            return session_id in self._states


@dataclass
class CancellationToken:
    request_id: str
    _event: threading.Event = field(default_factory=threading.Event, repr=False)

    @classmethod
    def create(cls) -> CancellationToken:
        return cls(request_id=str(uuid4()))

    @property
    def cancelled(self) -> bool:
        return self._event.is_set()

    def cancel(self) -> None:
        self._event.set()

    def raise_if_cancelled(self) -> None:
        if self.cancelled:
            raise RequestCancelledError(self.request_id)


class RequestCancelledError(RuntimeError):
    pass


@dataclass(frozen=True)
class RequestContext:
    request_id: str
    session_id: str
    state_version: int
    cancellation: CancellationToken

    @classmethod
    def create(cls, state: SessionState) -> RequestContext:
        token = CancellationToken.create()
        return cls(
            request_id=token.request_id,
            session_id=state.session_id,
            state_version=state.state_version,
            cancellation=token,
        )
