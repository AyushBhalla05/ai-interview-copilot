"""Frontend Realtime Event Protocol and serialization contracts for Step 9."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class EventType(StrEnum):
    """Authoritative event types emitted to the frontend."""

    SESSION_CONNECTED = "SESSION_CONNECTED"
    SESSION_STARTED = "SESSION_STARTED"
    SESSION_ENDED = "SESSION_ENDED"

    LISTENING_STARTED = "LISTENING_STARTED"
    LISTENING_STOPPED = "LISTENING_STOPPED"

    QUESTION_PARTIAL = "QUESTION_PARTIAL"
    QUESTION_FINAL = "QUESTION_FINAL"

    SEARCH_STARTED = "SEARCH_STARTED"
    SEARCH_COMPLETED = "SEARCH_COMPLETED"

    ANSWER_STARTED = "ANSWER_STARTED"
    ANSWER_CHUNK = "ANSWER_CHUNK"
    ANSWER_COMPLETED = "ANSWER_COMPLETED"

    ERROR = "ERROR"
    PONG = "PONG"


class ClientAction(StrEnum):
    """Actions received from the frontend client."""

    START_SESSION = "START_SESSION"
    END_SESSION = "END_SESSION"
    START_LISTENING = "START_LISTENING"
    STOP_LISTENING = "STOP_LISTENING"
    SUBMIT_QUESTION = "SUBMIT_QUESTION"
    PING = "PING"


@dataclass(frozen=True)
class RealtimeEvent:
    """Base dataclass for typed frontend serialized events."""

    type: str
    session_id: str | None = None
    question_id: str | None = None
    timestamp: float = 0.0
    payload: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Serialize event to a JSON-compatible dictionary."""
        data = {
            "type": self.type,
            "session_id": self.session_id,
            "question_id": self.question_id,
            "timestamp": self.timestamp,
        }
        data.update(self.payload)
        return data


def create_session_connected_event(
    session_id: str,
    timestamp: float,
    client_id: str = "default",
) -> RealtimeEvent:
    """Create a SESSION_CONNECTED event."""
    return RealtimeEvent(
        type=EventType.SESSION_CONNECTED,
        session_id=session_id,
        timestamp=timestamp,
        payload={"client_id": client_id, "status": "connected"},
    )


def create_session_started_event(
    session_id: str,
    job_role: str,
    timestamp: float,
) -> RealtimeEvent:
    """Create a SESSION_STARTED event."""
    return RealtimeEvent(
        type=EventType.SESSION_STARTED,
        session_id=session_id,
        timestamp=timestamp,
        payload={"job_role": job_role, "status": "active"},
    )


def create_session_ended_event(
    session_id: str,
    timestamp: float,
) -> RealtimeEvent:
    """Create a SESSION_ENDED event."""
    return RealtimeEvent(
        type=EventType.SESSION_ENDED,
        session_id=session_id,
        timestamp=timestamp,
        payload={"status": "ended"},
    )


def create_listening_started_event(
    session_id: str,
    timestamp: float,
) -> RealtimeEvent:
    """Create a LISTENING_STARTED event."""
    return RealtimeEvent(
        type=EventType.LISTENING_STARTED,
        session_id=session_id,
        timestamp=timestamp,
        payload={"is_listening": True},
    )


def create_listening_stopped_event(
    session_id: str,
    timestamp: float,
) -> RealtimeEvent:
    """Create a LISTENING_STOPPED event."""
    return RealtimeEvent(
        type=EventType.LISTENING_STOPPED,
        session_id=session_id,
        timestamp=timestamp,
        payload={"is_listening": False},
    )


def create_question_partial_event(
    session_id: str,
    transcript: str,
    timestamp: float,
) -> RealtimeEvent:
    """Create a QUESTION_PARTIAL event."""
    return RealtimeEvent(
        type=EventType.QUESTION_PARTIAL,
        session_id=session_id,
        timestamp=timestamp,
        payload={"transcript": transcript, "is_final": False},
    )


def create_question_final_event(
    session_id: str,
    question_id: str,
    transcript: str,
    sequence_number: int,
    timestamp: float,
    confidence: float = 1.0,
) -> RealtimeEvent:
    """Create a QUESTION_FINAL event."""
    return RealtimeEvent(
        type=EventType.QUESTION_FINAL,
        session_id=session_id,
        question_id=question_id,
        timestamp=timestamp,
        payload={
            "transcript": transcript,
            "sequence_number": sequence_number,
            "confidence": confidence,
            "is_final": True,
        },
    )


def create_search_started_event(
    session_id: str,
    question_id: str,
    query: str,
    timestamp: float,
) -> RealtimeEvent:
    """Create a SEARCH_STARTED event."""
    return RealtimeEvent(
        type=EventType.SEARCH_STARTED,
        session_id=session_id,
        question_id=question_id,
        timestamp=timestamp,
        payload={"query": query},
    )


def create_search_completed_event(
    session_id: str,
    question_id: str,
    query: str,
    sources: list[dict[str, Any]],
    search_latency_ms: float,
    timestamp: float,
) -> RealtimeEvent:
    """Create a SEARCH_COMPLETED event."""
    return RealtimeEvent(
        type=EventType.SEARCH_COMPLETED,
        session_id=session_id,
        question_id=question_id,
        timestamp=timestamp,
        payload={
            "query": query,
            "sources": sources,
            "results_count": len(sources),
            "search_latency_ms": round(search_latency_ms, 2),
        },
    )


def create_answer_started_event(
    session_id: str,
    question_id: str,
    timestamp: float,
) -> RealtimeEvent:
    """Create an ANSWER_STARTED event."""
    return RealtimeEvent(
        type=EventType.ANSWER_STARTED,
        session_id=session_id,
        question_id=question_id,
        timestamp=timestamp,
        payload={"status": "streaming"},
    )


def create_answer_chunk_event(
    session_id: str,
    question_id: str,
    chunk: str,
    sequence_number: int,
    is_final: bool,
    timestamp: float,
    source_metadata: dict[str, Any] | None = None,
) -> RealtimeEvent:
    """Create an ANSWER_CHUNK event."""
    payload: dict[str, Any] = {
        "chunk": chunk,
        "sequence_number": sequence_number,
        "is_final": is_final,
    }
    if source_metadata:
        payload["source_metadata"] = source_metadata

    return RealtimeEvent(
        type=EventType.ANSWER_CHUNK,
        session_id=session_id,
        question_id=question_id,
        timestamp=timestamp,
        payload=payload,
    )


def create_answer_completed_event(
    session_id: str,
    question_id: str,
    full_answer: str,
    finish_reason: str,
    ttft_ms: float,
    total_latency_ms: float,
    timestamp: float,
    sources: list[dict[str, Any]] | None = None,
) -> RealtimeEvent:
    """Create an ANSWER_COMPLETED event."""
    return RealtimeEvent(
        type=EventType.ANSWER_COMPLETED,
        session_id=session_id,
        question_id=question_id,
        timestamp=timestamp,
        payload={
            "full_answer": full_answer,
            "finish_reason": finish_reason,
            "ttft_ms": round(ttft_ms, 2),
            "total_latency_ms": round(total_latency_ms, 2),
            "sources": sources or [],
        },
    )


def create_error_event(
    error_code: str,
    message: str,
    timestamp: float,
    session_id: str | None = None,
    question_id: str | None = None,
) -> RealtimeEvent:
    """Create a sanitized ERROR event without secret leakage."""
    return RealtimeEvent(
        type=EventType.ERROR,
        session_id=session_id,
        question_id=question_id,
        timestamp=timestamp,
        payload={
            "error_code": error_code,
            "message": message,
        },
    )
