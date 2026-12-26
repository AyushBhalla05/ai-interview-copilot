"""Unit tests for the Freshness Router and Exa Search Service."""

import asyncio

import httpx
import pytest

from src.app.search.exa import ExaSearchService
from src.app.search.router import FreshnessRouter
from src.app.search.simulated import SimulatedSearchService
from src.app.search.types import (
    SearchAuthenticationError,
    SearchCancelledError,
    SearchConfig,
    SearchConfigurationError,
    SearchRateLimitError,
    SearchResponse,
    SearchTimeoutError,
)

# ---------------------------------------------------------------------------
# Freshness Router Tests
# ---------------------------------------------------------------------------


class TestFreshnessRouter:
    """Test suite for deterministic FreshnessRouter decision logic."""

    @pytest.fixture
    def router(self) -> FreshnessRouter:
        return FreshnessRouter()

    @pytest.mark.parametrize(
        "question",
        [
            "What is polymorphism in Java?",
            "Explain DBMS normalization and normal forms.",
            "What is inheritance in OOP?",
            "Explain TCP vs UDP and their differences.",
            "What is a Python decorator and how does it work?",
            "How does garbage collection work in V8?",
            "Explain the difference between process and thread.",
            "What is the time complexity of QuickSort in worst case?",
            "Explain ACID properties in database transactions.",
            "How does HTTPS establish a TLS handshake?",
            "What is deadlock and what are the four Coffman conditions?",
            "Explain dynamic programming vs greedy algorithms.",
        ],
    )
    def test_static_cs_questions_do_not_search(self, router: FreshnessRouter, question: str):
        """Static technical concepts must NEVER trigger a web search."""
        decision = router.route(question)
        assert not decision.requires_search, (
            f"Static question incorrectly required search: '{question}', reason: {decision.reason}"
        )
        assert decision.reason in ("static_cs_concept", "static_definition", "no_temporal_intent")

    @pytest.mark.parametrize(
        ("question", "expected_category"),
        [
            ("Who is the current CEO of NVIDIA?", "current_office_holder"),
            ("What is the latest Python version?", "latest_software_release"),
            ("What are the latest React features in 2026?", "new_features_announcement"),
            ("What is NVIDIA's current stock price today?", "current_market_price"),
            ("What are the latest NVIDIA earnings results?", "recent_company_news"),
            ("What happened recently in the AI industry?", "recent_events_news"),
            ("Who is the president of OpenAI now?", "current_office_holder"),
            ("What is the current version of Kubernetes?", "latest_software_release"),
            ("Tell me the newest updates in Next.js this month.", "new_features_announcement"),
            ("What are the current rankings of top tech companies?", "recent_events_news"),
        ],
    )
    def test_temporal_and_current_questions_require_search(
        self, router: FreshnessRouter, question: str, expected_category: str
    ):
        """Questions asking for current, latest, or recent info must trigger a web search."""
        decision = router.route(question)
        assert decision.requires_search, (
            f"Current question failed to require search: '{question}', reason: {decision.reason}"
        )
        assert decision.search_query is not None
        assert len(decision.search_query) > 0
        assert decision.confidence >= 0.85

    def test_query_normalization(self, router: FreshnessRouter):
        """Conversational clutter should be stripped from search query."""
        raw = "Can you please tell me who is the current CEO of Microsoft?"
        cleaned = router.normalize_query(raw)
        assert not cleaned.lower().startswith("can you please tell me")
        assert "current ceo of microsoft" in cleaned.lower()

    def test_empty_and_whitespace_transcripts(self, router: FreshnessRouter):
        """Empty or blank transcripts should cleanly return no-search."""
        assert not router.route("").requires_search
        assert not router.route("   \n\t  ").requires_search

    def test_structured_decision_contract(self, router: FreshnessRouter):
        """Structured decision must include all required fields."""
        decision = router.route("What is the latest release of PyTorch?")
        assert hasattr(decision, "requires_search")
        assert hasattr(decision, "reason")
        assert hasattr(decision, "confidence")
        assert hasattr(decision, "search_query")
        assert hasattr(decision, "category")
        assert decision.requires_search is True
        assert decision.category == "latest_software_release"


# ---------------------------------------------------------------------------
# Exa Search Service Tests (Mocked)
# ---------------------------------------------------------------------------


class TestExaSearchService:
    """Test suite for ExaSearchService with mocked HTTP responses."""

    @pytest.mark.asyncio
    async def test_successful_response_normalization(self, monkeypatch: pytest.MonkeyPatch):
        """Exa search results should be normalized to internal SearchResult objects."""
        fake_api_response = {
            "results": [
                {
                    "id": "item_1",
                    "title": "Python 3.14 Release Notes",
                    "url": "https://docs.python.org/3.14/whatsnew/3.14.html",
                    "text": "Python 3.14 brings major speedups and GIL enhancements.",
                    "score": 0.96,
                    "publishedDate": "2026-03-15T00:00:00Z",
                    "author": "Python Core Team",
                },
                {
                    "id": "item_2",
                    "title": "Latest Python Version Overview",
                    "url": "https://example.com/python-news",
                    "text": "The latest release is 3.14.",
                    "score": 0.81,
                    "publishedDate": "2026-03-16T00:00:00Z",
                },
            ]
        }

        async def mock_post(*args, **kwargs):
            return httpx.Response(
                200,
                json=fake_api_response,
                request=httpx.Request("POST", "https://api.exa.ai/search"),
            )

        monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)

        service = ExaSearchService(config=SearchConfig(api_key="test-api-key"))
        response: SearchResponse = await service.search(
            query="latest python version", session_id="sess_1", question_id="q_1"
        )

        assert len(response.results) == 2
        assert response.total_results == 2
        assert not response.is_empty

        first = response.results[0]
        assert first.title == "Python 3.14 Release Notes"
        assert first.url == "https://docs.python.org/3.14/whatsnew/3.14.html"
        assert first.domain == "docs.python.org"
        assert first.is_authoritative is True
        assert first.published_date == "2026-03-15T00:00:00Z"
        assert first.relevance_score == 0.96
        assert "speedups" in first.snippet

        second = response.results[1]
        assert second.is_authoritative is False
        assert second.domain == "example.com"

    @pytest.mark.asyncio
    async def test_empty_results_handling(self, monkeypatch: pytest.MonkeyPatch):
        """Empty results list should return a clean empty SearchResponse."""

        async def mock_post(*args, **kwargs):
            return httpx.Response(
                200,
                json={"results": []},
                request=httpx.Request("POST", "https://api.exa.ai/search"),
            )

        monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)

        service = ExaSearchService(config=SearchConfig(api_key="test-api-key"))
        response = await service.search("nonexistent query 1234567")

        assert response.is_empty
        assert len(response.results) == 0

    @pytest.mark.asyncio
    async def test_authentication_error(self, monkeypatch: pytest.MonkeyPatch):
        """HTTP 401/403 should raise SearchAuthenticationError without secret leakage."""

        async def mock_post(*args, **kwargs):
            return httpx.Response(
                401,
                json={"error": "Unauthorized: Invalid API key"},
                request=httpx.Request("POST", "https://api.exa.ai/search"),
            )

        monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)

        service = ExaSearchService(config=SearchConfig(api_key="secret-key-12345"))
        with pytest.raises(SearchAuthenticationError) as exc_info:
            await service.search("current nvidia ceo")

        assert "secret-key-12345" not in str(exc_info.value)
        assert "authentication" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_rate_limit_error(self, monkeypatch: pytest.MonkeyPatch):
        """HTTP 429 should raise SearchRateLimitError."""

        async def mock_post(*args, **kwargs):
            return httpx.Response(
                429,
                json={"error": "Too Many Requests"},
                request=httpx.Request("POST", "https://api.exa.ai/search"),
            )

        monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)

        service = ExaSearchService(config=SearchConfig(api_key="test-api-key"))
        with pytest.raises(SearchRateLimitError):
            await service.search("latest news")

    @pytest.mark.asyncio
    async def test_timeout_error(self, monkeypatch: pytest.MonkeyPatch):
        """Timeout should raise SearchTimeoutError."""

        async def mock_post(*args, **kwargs):
            raise httpx.TimeoutException("Connection timed out")

        monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)

        service = ExaSearchService(config=SearchConfig(api_key="test-api-key"))
        with pytest.raises(SearchTimeoutError):
            await service.search("latest news")

    @pytest.mark.asyncio
    async def test_missing_api_key_raises_config_error(self):
        """Missing API key must raise SearchConfigurationError immediately."""
        service = ExaSearchService(config=SearchConfig(api_key=None))
        with pytest.raises(SearchConfigurationError):
            await service.search("latest news")

    @pytest.mark.asyncio
    async def test_cancellation_during_search(self):
        """Cancellation should cleanly raise SearchCancelledError."""
        simulated = SimulatedSearchService(delay_seconds=0.2)

        async def cancel_later():
            await asyncio.sleep(0.05)
            simulated.cancel_search(session_id="sess_1", question_id="q_1")

        asyncio.create_task(cancel_later())

        with pytest.raises(SearchCancelledError):
            await simulated.search("query", session_id="sess_1", question_id="q_1")

    def test_secret_masking_in_config_and_logs(self):
        """Secret API key must be masked in sanitized dictionaries."""
        config = SearchConfig(api_key="exa_secret_api_key_999")
        sanitized = config.sanitize_for_log()
        assert sanitized["api_key_configured"] is True
        assert "exa_secret_api_key_999" not in str(sanitized)
