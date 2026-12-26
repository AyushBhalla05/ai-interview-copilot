"""Exa Web Search Provider implementation using official Exa REST API."""

import asyncio
import time
from urllib.parse import urlparse

import httpx

from src.app.config.settings import get_settings
from src.app.logging.logger import get_logger
from src.app.search.base import SearchProvider
from src.app.search.types import (
    SearchAuthenticationError,
    SearchCancelledError,
    SearchConfig,
    SearchConfigurationError,
    SearchProviderError,
    SearchRateLimitError,
    SearchResponse,
    SearchResult,
    SearchTimeoutError,
)

logger = get_logger("search.exa")

# Authoritative top-level or domain patterns for technical knowledge
AUTHORITATIVE_DOMAIN_SUFFIXES = (".gov", ".edu", ".org")
AUTHORITATIVE_HOSTS = {
    "docs.python.org",
    "react.dev",
    "nodejs.org",
    "kubernetes.io",
    "docs.nvidia.com",
    "developer.nvidia.com",
    "nvidianews.nvidia.com",
    "nvidia.com",
    "go.dev",
    "rust-lang.org",
    "developer.mozilla.org",
    "github.com",
    "aws.amazon.com",
    "cloud.google.com",
    "learn.microsoft.com",
}


def is_domain_authoritative(url: str) -> bool:
    """Determine whether a URL originates from a recognized authoritative domain."""
    try:
        parsed = urlparse(url)
        host = parsed.netloc.lower()
        if host.startswith("www."):
            host = host[4:]
        if (
            host in AUTHORITATIVE_HOSTS
            or host.startswith("docs.")
            or host.endswith(AUTHORITATIVE_DOMAIN_SUFFIXES)
        ):
            return True
        return False
    except Exception:
        return False


class ExaSearchService(SearchProvider):
    """Exa Neural Search provider executing structured web queries."""

    def __init__(
        self,
        config: SearchConfig | None = None,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        settings = get_settings()
        self.config = config or SearchConfig(
            api_key=settings.exa_api_key,
            base_url=settings.exa_base_url,
            max_results=settings.exa_max_results,
            timeout_seconds=settings.exa_timeout_seconds,
        )
        self._external_client = client
        self._cancellation_flags: dict[str, bool] = {}

    def _ensure_api_key(self) -> str:
        """Verify presence of EXA_API_KEY without exposing it."""
        if not self.config.api_key:
            raise SearchConfigurationError(
                "EXA_API_KEY is not configured. Web search requires a valid Exa API key."
            )
        return self.config.api_key

    def cancel_search(self, session_id: str | None = None, question_id: str | None = None) -> None:
        """Cancel ongoing search task for a question."""
        if question_id:
            self._cancellation_flags[question_id] = True
            logger.info(f"Cancellation registered for search on question {question_id}")

    def is_cancelled(self, question_id: str | None) -> bool:
        """Check if search has been cancelled for the question."""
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
        """Execute a neural web search via Exa API and return normalized results."""
        api_key = self._ensure_api_key()
        num_results = min(max_results or self.config.max_results, 10)
        t_start = time.time()

        if self.is_cancelled(question_id):
            raise SearchCancelledError(
                f"Search cancelled before dispatch for question {question_id}"
            )

        headers = {
            "x-api-key": api_key,
            "Content-Type": "application/json",
            "User-Agent": "InterviewAssistant/0.1.0",
        }

        payload = {
            "query": query,
            "numResults": num_results,
            "useAutoprompt": self.config.use_autoprompt,
            "contents": {
                "text": {"maxCharacters": 800},
            },
        }

        endpoint = f"{self.config.base_url.rstrip('/')}/search"
        logger.info(f"Dispatching Exa search: query='{query}' (num_results={num_results})")

        try:
            client_to_use = self._external_client
            if client_to_use is None:
                async with httpx.AsyncClient(timeout=self.config.timeout_seconds) as client:
                    response = await client.post(endpoint, json=payload, headers=headers)
            else:
                response = await client_to_use.post(endpoint, json=payload, headers=headers)

            if self.is_cancelled(question_id):
                raise SearchCancelledError(
                    f"Search cancelled after response for question {question_id}"
                )

            if response.status_code == 401 or response.status_code == 403:
                logger.error("Exa API authentication failed (401/403)")
                raise SearchAuthenticationError("Exa API authentication failed: Check EXA_API_KEY")

            if response.status_code == 429:
                logger.error("Exa API rate limit exceeded (429)")
                raise SearchRateLimitError("Exa API rate limit exceeded")

            if response.status_code >= 500:
                logger.error(f"Exa upstream server error: HTTP {response.status_code}")
                raise SearchProviderError(f"Exa provider error: HTTP {response.status_code}")

            if response.status_code != 200:
                logger.error(f"Exa search returned unexpected status: HTTP {response.status_code}")
                raise SearchProviderError(f"Exa search failed with HTTP {response.status_code}")

            data = response.json()
            raw_results = data.get("results", [])

            latency_ms = (time.time() - t_start) * 1000

            if not raw_results:
                logger.warning(f"Exa search returned 0 results for query: '{query}'")
                return SearchResponse(
                    query=query,
                    results=[],
                    total_results=0,
                    latency_ms=latency_ms,
                    search_timestamp=t_start,
                )

            normalized_results: list[SearchResult] = []
            for item in raw_results:
                url = item.get("url", "")
                parsed = urlparse(url)
                domain = parsed.netloc.lower()
                text_content = item.get("text", "") or item.get("snippet", "") or ""

                result = SearchResult(
                    title=item.get("title", "Untitled"),
                    url=url,
                    snippet=text_content.strip(),
                    domain=domain,
                    published_date=item.get("publishedDate"),
                    score=item.get("score"),
                    is_authoritative=is_domain_authoritative(url),
                    raw_metadata={"id": item.get("id")},
                )
                normalized_results.append(result)

            logger.info(
                f"Exa search completed in {latency_ms:.1f}ms: found {len(normalized_results)} results"
            )

            return SearchResponse(
                query=query,
                results=normalized_results,
                total_results=len(normalized_results),
                latency_ms=latency_ms,
                search_timestamp=t_start,
                first_result_time=t_start + (latency_ms / 1000.0),
            )

        except (httpx.TimeoutException, TimeoutError):
            logger.error(
                f"Exa search timed out after {self.config.timeout_seconds}s for query: '{query}'"
            )
            raise SearchTimeoutError("Exa search request timed out") from None
        except httpx.RequestError as e:
            logger.error(f"Exa network request error: {e}")
            raise SearchProviderError(f"Exa network error: {e}") from None
        except asyncio.CancelledError:
            logger.info(f"Exa search async task cancelled for question {question_id}")
            raise SearchCancelledError(
                f"Search task cancelled for question {question_id}"
            ) from None
        finally:
            if question_id:
                self._cancellation_flags.pop(question_id, None)
