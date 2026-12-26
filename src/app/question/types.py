"""Question domain models for the interview preparation pipeline."""

import time
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class QuestionEvent:
    """Immutable event representing a validated question ready for LLM consumption."""

    session_id: str
    question_id: str
    utterance_id: str
    stream_id: str
    transcript: str
    timestamp: float = field(default_factory=time.time)
    sequence_number: int = 1
    duration: float = 0.0
    confidence: float | None = None
    job_role: str | None = None
    raw_metadata: dict[str, Any] = field(default_factory=dict)
