"""Abstract base interface for downstream question consumers (Step 7 LLM Boundary)."""

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from typing import Any

from src.app.question.types import QuestionEvent


class QuestionConsumer(ABC):
    """Abstract interface that downstream components (e.g. Step 7 NVIDIA LLM) implement."""

    @abstractmethod
    async def process_question(self, question_event: QuestionEvent) -> None:
        """Process a validated question event."""
        ...

    @abstractmethod
    async def stream_questions(
        self, question_stream: AsyncIterator[QuestionEvent]
    ) -> AsyncIterator[Any]:
        """Asynchronously process a stream of question events."""
        ...
