"""Search and Freshness domain models, result types, configuration, and domain exceptions."""

import time
from dataclasses import dataclass, field
from typing import Any


class SearchError(Exception):
    """Base exception for all search and freshness errors."""

    def __init__(self, message: str = "Search error occurred") -> None:
        super().__init__(message)
        self.message = message


class SearchConfigurationError(SearchError):
    """Raised when search configuration is invalid or API key is missing."""

    pass


class SearchAuthenticationError(SearchError):
    """Raised when search provider authentication fails."""

    pass


class SearchTimeoutError(SearchError):
    """Raised when an external search request times out."""

    pass


class SearchRateLimitError(SearchError):
    """Raised when search provider rate limits are exceeded."""

    pass


class SearchProviderError(SearchError):
    """Raised when search provider returns a server error or unexpected payload."""

    pass


class SearchCancelledError(SearchError):
    """Raised when an in-flight search task is cancelled."""

    pass


class SearchEmptyResultsError(SearchError):
    """Raised when search is required but returns zero results."""

    pass


class SearchMalformedResponseError(SearchError):
    """Raised when search response format is invalid or unparseable."""

    pass


@dataclass(frozen=True)
class FreshnessDecision:
    """Decision output from FreshnessRouter indicating whether external search is required."""

    requires_search: bool
    reason: str
    confidence: float = 1.0
    query: str = ""
    category: str = "static_technical"
    decision_latency_ms: float = 0.0

    @property
    def search_query(self) -> str:
        """Alias for query."""
        return self.query


@dataclass(frozen=True)
class SearchResult:
    """Normalized external search result representation."""

    title: str
    url: str
    snippet: str
    domain: str
    published_date: str | None = None
    score: float | None = None
    relevance_score: float | None = None
    is_authoritative: bool = False
    raw_metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Ensure score and relevance_score are synchronized."""
        if self.score is not None and self.relevance_score is None:
            object.__setattr__(self, "relevance_score", self.score)
        elif self.relevance_score is not None and self.score is None:
            object.__setattr__(self, "score", self.relevance_score)


@dataclass(frozen=True)
class SearchResponse:
    """Container for normalized search results and execution metadata."""

    query: str
    results: list[SearchResult] = field(default_factory=list)
    total_results: int = 0
    latency_ms: float = 0.0
    search_timestamp: float = field(default_factory=time.time)
    first_result_time: float | None = None
    error: str | None = None

    @property
    def is_empty(self) -> bool:
        """True if search returned 0 results."""
        return len(self.results) == 0

    @property
    def search_latency_ms(self) -> float:
        """Alias for latency_ms."""
        return self.latency_ms


@dataclass
class SearchConfig:
    """Strongly typed configuration for Exa search provider."""

    api_key: str | None = None
    base_url: str = "https://api.exa.ai"
    max_results: int = 5
    timeout_seconds: float = 10.0
    use_autoprompt: bool = True

    def sanitize_for_log(self) -> dict[str, Any]:
        """Return safe representation with masked credentials."""
        return {
            "base_url": self.base_url,
            "api_key_configured": bool(self.api_key),
            "max_results": self.max_results,
            "timeout_seconds": self.timeout_seconds,
            "use_autoprompt": self.use_autoprompt,
        }
