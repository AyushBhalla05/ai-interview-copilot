"""Deterministic simulated search service for offline testing."""

import asyncio
import time
from typing import Any

from src.app.search.base import SearchProvider
from src.app.search.types import (
    SearchAuthenticationError,
    SearchCancelledError,
    SearchConfig,
    SearchEmptyResultsError,
    SearchProviderError,
    SearchRateLimitError,
    SearchResponse,
    SearchResult,
    SearchTimeoutError,
)

DEFAULT_SIMULATED_DATABASE: dict[str, list[SearchResult]] = {
    "ceo of nvidia": [
        SearchResult(
            title="Jensen Huang - Founder and CEO of NVIDIA",
            url="https://www.nvidia.com/en-us/about-nvidia/corporate-information/executive-team/jensen-huang/",
            snippet="Jensen Huang founded NVIDIA in 1993 and has served as its President, Chief Executive Officer, and member of the Board of Directors.",
            domain="nvidia.com",
            published_date="2025-01-15",
            score=0.98,
            is_authoritative=True,
        )
    ],
    "latest python version": [
        SearchResult(
            title="Python 3.14 Release Notes",
            url="https://docs.python.org/3/whatsnew/3.14.html",
            snippet="Python 3.14 includes experimental free-threading and JIT enhancements.",
            domain="docs.python.org",
            published_date="2026-03-15",
            score=0.95,
            is_authoritative=True,
        )
    ],
    "latest react features": [
        SearchResult(
            title="React 19 Release Notes and New Features",
            url="https://react.dev/blog/2024/12/05/react-19",
            snippet="React 19 introduces Actions, Server Functions, useActionState, useOptimistic, and native support for async scripts.",
            domain="react.dev",
            published_date="2024-12-05",
            score=0.96,
            is_authoritative=True,
        )
    ],
}


class SimulatedSearchService(SearchProvider):
    """Deterministic mock search provider for unit and integration testing."""

    def __init__(
        self,
        config: SearchConfig | None = None,
        search_delay_ms: float = 10.0,
        delay_seconds: float | None = None,
        preset_database: dict[str, list[SearchResult]] | None = None,
        custom_results: list[SearchResult] | None = None,
        simulate_error: str | None = None,
    ) -> None:
        self.config = config or SearchConfig(api_key="simulated-exa-key")
        self.search_delay_ms = (
            delay_seconds * 1000.0 if delay_seconds is not None else search_delay_ms
        )
        self.preset_database = preset_database or DEFAULT_SIMULATED_DATABASE
        self.custom_results = custom_results
        self.simulate_error = simulate_error
        self._cancellation_flags: dict[str, bool] = {}
        self.search_history: list[dict[str, Any]] = []

    def cancel_search(self, session_id: str | None = None, question_id: str | None = None) -> None:
        """Cancel ongoing search task."""
        if question_id:
            self._cancellation_flags[question_id] = True
        elif session_id:
            self._cancellation_flags[session_id] = True

    def is_cancelled(self, question_id: str | None) -> bool:
        """Check if search was cancelled."""
        if question_id and self._cancellation_flags.get(question_id, False):
            return True
        return False

    async def search(
        self,
        query: str,
        session_id: str | None = None,
        question_id: str | None = None,
        max_results: int | None = None,
    ) -> SearchResponse:
        """Return simulated search results with realistic timing."""
        if self.simulate_error == "auth":
            raise SearchAuthenticationError("Simulated Exa authentication failure")
        elif self.simulate_error == "timeout":
            raise SearchTimeoutError("Simulated Exa timeout")
        elif self.simulate_error == "rate_limit":
            raise SearchRateLimitError("Simulated Exa rate limit exceeded")
        elif self.simulate_error == "provider":
            raise SearchProviderError("Simulated Exa provider failure")
        elif self.simulate_error == "empty":
            raise SearchEmptyResultsError(f"Simulated zero results for query: '{query}'")

        if self.is_cancelled(question_id):
            raise SearchCancelledError(f"Search cancelled for question {question_id}")

        t_start = time.time()
        if self.search_delay_ms > 0:
            await asyncio.sleep(self.search_delay_ms / 1000.0)

        if self.is_cancelled(question_id):
            raise SearchCancelledError(f"Search cancelled after delay for question {question_id}")

        self.search_history.append(
            {
                "query": query,
                "session_id": session_id,
                "question_id": question_id,
                "timestamp": t_start,
            }
        )

        matched_results: list[SearchResult] = []
        if self.custom_results is not None:
            matched_results = list(self.custom_results)
        else:
            clean_q = query.lower()
            for key, results in self.preset_database.items():
                if key in clean_q or any(word in clean_q for word in key.split()):
                    matched_results.extend(results)
                    break

            if not matched_results:
                matched_results = [
                    SearchResult(
                        title=f"Verified Information on {query}",
                        url=f"https://authoritative-source.org/news/{query.replace(' ', '-')[:30]}",
                        snippet=f"Authoritative real-time data regarding {query}: confirmed active and up to date.",
                        domain="authoritative-source.org",
                        published_date="2026-02-01",
                        score=0.90,
                        is_authoritative=True,
                    )
                ]

        latency_ms = (time.time() - t_start) * 1000
        return SearchResponse(
            query=query,
            results=matched_results[: max_results or 5],
            total_results=len(matched_results),
            latency_ms=latency_ms,
            search_timestamp=t_start,
            first_result_time=t_start + (latency_ms / 1000.0),
        )
