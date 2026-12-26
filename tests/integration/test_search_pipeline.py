"""Integration tests for Search-Augmented LLM Pipeline."""

import asyncio
import os
import time

import pytest

from src.app.llm.prompt import PromptBuilder
from src.app.llm.simulated import SimulatedLLMService
from src.app.question.types import QuestionEvent
from src.app.search.exa import ExaSearchService
from src.app.search.orchestrator import SearchAugmentedPipeline
from src.app.search.router import FreshnessRouter
from src.app.search.simulated import SimulatedSearchService
from src.app.search.types import SearchConfig, SearchResult


def make_question_event(
    transcript: str, qid: str = "q_test_1", sid: str = "sess_test_1"
) -> QuestionEvent:
    return QuestionEvent(
        session_id=sid,
        question_id=qid,
        utterance_id=f"utt_{qid}",
        stream_id=f"stream_{qid}",
        transcript=transcript,
        timestamp=time.time(),
        sequence_number=1,
        duration=2.0,
        confidence=0.95,
    )


class TestSearchAugmentedPipeline:
    """End-to-end integration tests for the search-augmented LLM pipeline."""

    @pytest.mark.asyncio
    async def test_no_search_path_for_static_question(self):
        """Static technical questions should bypass search entirely and stream from LLM."""
        llm_provider = SimulatedLLMService()
        search_provider = SimulatedSearchService()
        pipeline = SearchAugmentedPipeline(
            llm_provider=llm_provider,
            search_provider=search_provider,
            router=FreshnessRouter(),
        )

        question = make_question_event("What is polymorphism in Java?")
        chunks = []
        async for chunk in pipeline.execute_stream(question):
            chunks.append(chunk)

        assert len(chunks) > 0
        final_chunk = chunks[-1]
        assert final_chunk.is_final is True
        # Search provider should NOT have recorded any search
        assert len(search_provider.search_history) == 0

    @pytest.mark.asyncio
    async def test_search_path_for_current_question(self):
        """Temporal/current questions should invoke Exa search and provide grounded context to LLM."""
        custom_results = [
            SearchResult(
                title="NVIDIA Leadership - Jensen Huang",
                url="https://nvidianews.nvidia.com/bios/jensen-huang",
                snippet="Jensen Huang is the founder, president, and CEO of NVIDIA.",
                domain="nvidianews.nvidia.com",
                is_authoritative=True,
                published_date="2026-01-10",
                relevance_score=0.98,
            )
        ]
        search_provider = SimulatedSearchService(custom_results=custom_results)
        llm_provider = SimulatedLLMService()
        pipeline = SearchAugmentedPipeline(
            llm_provider=llm_provider,
            search_provider=search_provider,
            router=FreshnessRouter(),
        )

        question = make_question_event("Who is the current CEO of NVIDIA?")
        chunks = []
        async for chunk in pipeline.execute_stream(question):
            chunks.append(chunk)

        assert len(chunks) > 0
        # Search was performed
        assert len(search_provider.search_history) == 1
        assert "current ceo of nvidia" in search_provider.search_history[0]["query"].lower()

        # Metadata survived into chunk events
        assert "search_results" in chunks[0].raw_metadata
        sr_meta = chunks[0].raw_metadata["search_results"]
        assert len(sr_meta) == 1
        assert sr_meta[0]["title"] == "NVIDIA Leadership - Jensen Huang"
        assert sr_meta[0]["is_authoritative"] is True

    @pytest.mark.asyncio
    async def test_search_failure_grounding_safety(self):
        """When search fails on a current question, prompt instructions must prevent hallucination."""
        search_provider = SimulatedSearchService(simulate_error="provider")
        llm_provider = SimulatedLLMService()
        pipeline = SearchAugmentedPipeline(
            llm_provider=llm_provider,
            search_provider=search_provider,
        )

        question = make_question_event("What are the latest NVIDIA quarterly earnings numbers?")

        chunks = []
        async for chunk in pipeline.execute_stream(question):
            chunks.append(chunk)

        assert len(chunks) > 0
        prompt_builder = PromptBuilder()
        messages = prompt_builder.build_messages(
            question_event=question,
            search_results=[],
            search_error="Web search provider error: Service Unavailable",
        )

        all_system_content = " ".join(m["content"] for m in messages if m["role"] == "system")
        assert (
            "Do NOT fabricate" in all_system_content
            or "could not be verified" in all_system_content
        )

    @pytest.mark.asyncio
    async def test_stale_search_cancellation_protection(self):
        """If a new question arrives while a previous search is pending, stale results must not be delivered."""
        search_provider = SimulatedSearchService(delay_seconds=0.15)
        llm_provider = SimulatedLLMService(chunk_delay_ms=5)
        pipeline = SearchAugmentedPipeline(
            llm_provider=llm_provider,
            search_provider=search_provider,
        )

        q1 = make_question_event("What is the latest Python version?", qid="q_1", sid="sess_1")
        q2 = make_question_event("Explain TCP vs UDP", qid="q_2", sid="sess_1")

        # Start q1 in background
        q1_chunks = []

        async def run_q1():
            async for chunk in pipeline.execute_stream(q1):
                q1_chunks.append(chunk)

        task1 = asyncio.create_task(run_q1())

        # Give small delay to allow search to start, then supersede with q2
        await asyncio.sleep(0.02)
        q2_chunks = []
        async for chunk in pipeline.execute_stream(q2):
            q2_chunks.append(chunk)

        await task1

        # q1 should have received 0 chunks (or aborted early due to stale session check)
        assert len(q1_chunks) == 0 or q1_chunks[-1].finish_reason == "cancelled"
        # q2 should have completed
        assert len(q2_chunks) > 0
        assert q2_chunks[-1].is_final is True

    @pytest.mark.asyncio
    async def test_source_metadata_survives_pipeline(self):
        """All search source metadata (url, domain, authoritative flag) must survive into AnswerChunkEvents."""
        custom_results = [
            SearchResult(
                title="React 19 Official Documentation",
                url="https://react.dev/blog/2024/12/05/react-19",
                snippet="React 19 is now available on npm!",
                domain="react.dev",
                is_authoritative=True,
                published_date="2024-12-05",
                relevance_score=0.99,
            )
        ]
        search_provider = SimulatedSearchService(custom_results=custom_results)
        llm_provider = SimulatedLLMService()
        pipeline = SearchAugmentedPipeline(
            llm_provider=llm_provider,
            search_provider=search_provider,
        )

        question = make_question_event("What are the latest React features?")
        chunks = []
        async for chunk in pipeline.execute_stream(question):
            chunks.append(chunk)

        assert len(chunks) > 0
        meta = chunks[-1].raw_metadata.get("search_results", [])
        assert len(meta) == 1
        assert meta[0]["domain"] == "react.dev"
        assert meta[0]["url"] == "https://react.dev/blog/2024/12/05/react-19"
        assert meta[0]["is_authoritative"] is True


# ---------------------------------------------------------------------------
# Optional Live Exa Smoke Test
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_live_exa_search_if_configured():
    """Optional smoke test hitting real Exa API when EXA_API_KEY is configured in environment."""
    api_key = os.getenv("EXA_API_KEY")
    if not api_key or api_key.startswith("your_") or api_key == "test-api-key":
        pytest.skip("EXA_API_KEY not configured or is a placeholder; skipping live Exa test.")

    service = ExaSearchService(
        config=SearchConfig(api_key=api_key, max_results=3, timeout_seconds=10.0)
    )
    response = await service.search("current CEO of NVIDIA")

    assert response.total_results > 0
    assert not response.is_empty
    first_result = response.results[0]
    assert len(first_result.title) > 0
    assert len(first_result.url) > 0
    assert (
        "nvidia" in first_result.url.lower()
        or "jensen" in first_result.snippet.lower()
        or "huang" in first_result.snippet.lower()
    )
