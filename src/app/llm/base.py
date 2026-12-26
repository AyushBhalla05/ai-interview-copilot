"""Abstract base interfaces for LLM providers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from typing import TYPE_CHECKING

from src.app.llm.types import AnswerChunkEvent
from src.app.question.base import QuestionConsumer
from src.app.question.types import QuestionEvent

if TYPE_CHECKING:
    from src.app.search.types import SearchResult


class LLMProvider(QuestionConsumer, ABC):
    """Abstract interface for LLM streaming providers."""

    @abstractmethod
    async def generate_stream(
        self,
        question_event: QuestionEvent,
        question_history: list[QuestionEvent] | None = None,
        search_results: list[SearchResult] | None = None,
        search_error: str | None = None,
        conversation_history: list[dict[str, str]] | None = None,
    ) -> AsyncIterator[AnswerChunkEvent]:
        """Generate a stream of answer chunk events for a single question."""
        ...

    @abstractmethod
    def cancel_generation(self, session_id: str, question_id: str | None = None) -> None:
        """Cancel any ongoing generation for a session or specific question."""
        ...

    async def process_question(self, question_event: QuestionEvent) -> None:
        """Process a single question event and consume all answer chunks."""
        async for _ in self.generate_stream(question_event):
            pass

    async def stream_questions(
        self, question_stream: AsyncIterator[QuestionEvent]
    ) -> AsyncIterator[AnswerChunkEvent]:
        """Consume a stream of questions and yield answer chunks."""
        async for question in question_stream:
            async for chunk in self.generate_stream(question):
                yield chunk
