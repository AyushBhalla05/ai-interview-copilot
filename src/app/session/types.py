"""Session domain models, lifecycle states, and domain exceptions."""

import time
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class SessionStatus(StrEnum):
    """Lifecycle status of an interview preparation session."""

    CREATED = "CREATED"
    ACTIVE = "ACTIVE"
    ENDED = "ENDED"


class SessionError(Exception):
    """Base domain exception for session operations."""


class SessionNotFoundError(SessionError):
    """Raised when a requested session ID does not exist."""


class SessionNotActiveError(SessionError):
    """Raised when an operation requires an ACTIVE session but status differs."""


class SessionAlreadyEndedError(SessionError):
    """Raised when attempting an operation on an ENDED session."""


class SessionMismatchError(SessionError):
    """Raised when an incoming event session ID does not match the active session."""


class InvalidSessionTransitionError(SessionError):
    """Raised when attempting an invalid session lifecycle transition."""


class DuplicateUtteranceError(SessionError):
    """Raised when a TurnEvent has an utterance_id already processed in the session."""


class InvalidQuestionError(SessionError):
    """Raised when a TurnEvent contains an empty or malformed transcript."""


class StaleEventError(SessionError):
    """Raised when a TurnEvent is stale or superseded."""


@dataclass
class Session:
    """Represents an interview preparation session."""

    session_id: str
    created_at: float = field(default_factory=time.time)
    status: SessionStatus = SessionStatus.CREATED
    job_role: str | None = None
    question_count: int = 0
    current_question_id: str | None = None
    started_at: float | None = None
    ended_at: float | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
