"""Abstract base interface for web search providers."""

from abc import ABC, abstractmethod

from src.app.search.types import SearchResponse


class SearchProvider(ABC):
    """Abstract interface for web search providers."""

    @abstractmethod
    async def search(
        self,
        query: str,
        session_id: str | None = None,
        question_id: str | None = None,
        max_results: int | None = None,
    ) -> SearchResponse:
        """Execute a web search and return structured search results."""
        ...

    @abstractmethod
    def cancel_search(self, session_id: str | None = None, question_id: str | None = None) -> None:
        """Cancel an ongoing search task for a question or session."""
        ...
