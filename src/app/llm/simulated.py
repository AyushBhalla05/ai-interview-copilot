"""Simulated LLM service for deterministic offline testing."""

import asyncio
import time
from collections.abc import AsyncIterator
from typing import Any

from src.app.llm.base import LLMProvider
from src.app.llm.prompt import PromptBuilder
from src.app.llm.types import (
    AnswerChunkEvent,
    LLMAuthenticationError,
    LLMConfig,
    LLMProviderError,
    LLMTimeoutError,
)
from src.app.logging.logger import get_logger
from src.app.question.types import QuestionEvent

logger = get_logger("llm.simulated")


class SimulatedLLMService(LLMProvider):
    """Deterministic simulated LLM provider for unit and integration testing."""

    def __init__(
        self,
        config: LLMConfig | None = None,
        chunk_delay_ms: float = 10.0,
        preset_responses: dict[str, str] | None = None,
        simulate_error: str | None = None,
    ) -> None:
        self.config = config or LLMConfig(api_key="simulated-test-key")
        self.chunk_delay_ms = chunk_delay_ms
        self.preset_responses = preset_responses or {}
        self.simulate_error = simulate_error
        self.prompt_builder = PromptBuilder()
        self._cancellation_flags: dict[str, bool] = {}
        self._active_generations: dict[str, str] = {}

    def cancel_generation(self, session_id: str, question_id: str | None = None) -> None:
        """Cancel ongoing generation for a session or question."""
        if question_id:
            self._cancellation_flags[question_id] = True
        elif session_id in self._active_generations:
            active_qid = self._active_generations[session_id]
            self._cancellation_flags[active_qid] = True

    def is_cancelled(self, session_id: str, question_id: str) -> bool:
        """Check if generation was cancelled."""
        if self._cancellation_flags.get(question_id, False):
            return True
        active_qid = self._active_generations.get(session_id)
        if active_qid and active_qid != question_id:
            return True
        return False

    async def generate_stream(
        self,
        question_event: QuestionEvent,
        question_history: list[QuestionEvent] | None = None,
        search_results: list[Any] | None = None,
        search_error: str | None = None,
        conversation_history: list[dict[str, str]] | None = None,
    ) -> AsyncIterator[AnswerChunkEvent]:
        """Stream simulated answer chunks for a question."""
        if self.simulate_error == "auth":
            raise LLMAuthenticationError("Simulated authentication error")
        elif self.simulate_error == "timeout":
            raise LLMTimeoutError("Simulated timeout error")
        elif self.simulate_error == "provider":
            raise LLMProviderError("Simulated provider failure")

        session_id = question_event.session_id
        question_id = question_event.question_id
        self._active_generations[session_id] = question_id
        self._cancellation_flags[question_id] = False

        # Determine response text
        transcript = question_event.transcript.strip()
        default_response = (
            f"In an interview setting, answering '{transcript}': "
            f"The key principle is to clearly state the core architecture, discuss key tradeoffs, "
            f"and illustrate with a concrete example tailored to the role."
        )
        response_text = self.preset_responses.get(transcript, default_response)
        words = response_text.split()

        source_metadata = (
            {
                "search_results": [
                    {
                        "title": getattr(r, "title", str(r)),
                        "url": getattr(r, "url", ""),
                        "domain": getattr(r, "domain", ""),
                        "published_date": getattr(r, "published_date", None),
                        "is_authoritative": getattr(r, "is_authoritative", False),
                    }
                    for r in (search_results or [])
                ]
            }
            if search_results
            else {}
        )

        t1 = time.time()
        time_to_first_token_ms: float | None = None
        seq = 0

        try:
            for i, word in enumerate(words):
                if self.is_cancelled(session_id, question_id):
                    seq += 1
                    t_now = time.time()
                    yield AnswerChunkEvent(
                        session_id=session_id,
                        question_id=question_id,
                        chunk_id=f"chunk_{question_id}_{seq}",
                        sequence_number=seq,
                        delta="",
                        is_final=True,
                        finish_reason="cancelled",
                        timestamp=t_now,
                        time_to_first_token_ms=time_to_first_token_ms,
                        total_generation_time_ms=(t_now - t1) * 1000,
                        raw_metadata=source_metadata,
                    )
                    return

                if self.chunk_delay_ms > 0:
                    await asyncio.sleep(self.chunk_delay_ms / 1000.0)

                now = time.time()
                if time_to_first_token_ms is None:
                    time_to_first_token_ms = (now - t1) * 1000

                seq += 1
                is_last = i == len(words) - 1
                delta_text = word + (" " if not is_last else "")
                finish_reason = "stop" if is_last else None
                total_time_ms = (now - t1) * 1000 if is_last else None

                yield AnswerChunkEvent(
                    session_id=session_id,
                    question_id=question_id,
                    chunk_id=f"chunk_{question_id}_{seq}",
                    sequence_number=seq,
                    delta=delta_text,
                    is_final=is_last,
                    finish_reason=finish_reason,
                    timestamp=now,
                    time_to_first_token_ms=time_to_first_token_ms,
                    total_generation_time_ms=total_time_ms,
                    raw_metadata=source_metadata,
                )

        finally:
            if self._active_generations.get(session_id) == question_id:
                self._active_generations.pop(session_id, None)
            self._cancellation_flags.pop(question_id, None)
