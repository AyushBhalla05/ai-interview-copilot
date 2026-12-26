"""Search and LLM pipeline orchestrator coordinating Freshness Router, Exa Search, and NVIDIA LLM."""

import time
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any

from src.app.llm.base import LLMProvider
from src.app.llm.types import AnswerChunkEvent
from src.app.logging.logger import get_logger
from src.app.question.types import QuestionEvent
from src.app.search.base import SearchProvider
from src.app.search.router import FreshnessRouter
from src.app.search.types import (
    FreshnessDecision,
    SearchCancelledError,
    SearchError,
    SearchResult,
)

logger = get_logger("search.orchestrator")


@dataclass
class PipelineLatencyMetrics:
    """Detailed timing metrics for the search-augmented LLM pipeline."""

    t0_question_received: float = 0.0
    t1_freshness_decided: float = 0.0
    t2_search_started: float | None = None
    t3_first_result_received: float | None = None
    t4_search_completed: float | None = None
    t5_llm_started: float = 0.0

    @property
    def freshness_routing_duration_ms(self) -> float:
        """Time taken to decide freshness."""
        return max(0.0, (self.t1_freshness_decided - self.t0_question_received) * 1000)

    @property
    def search_duration_ms(self) -> float | None:
        """Time taken for web search if executed."""
        if self.t2_search_started and self.t4_search_completed:
            return max(0.0, (self.t4_search_completed - self.t2_search_started) * 1000)
        return None

    @property
    def total_pre_llm_latency_ms(self) -> float:
        """Total time from question received to LLM request started."""
        return max(0.0, (self.t5_llm_started - self.t0_question_received) * 1000)

    def to_dict(self) -> dict[str, Any]:
        """Convert metrics to dictionary."""
        return {
            "t0_question_received": self.t0_question_received,
            "t1_freshness_decided": self.t1_freshness_decided,
            "t2_search_started": self.t2_search_started,
            "t3_first_result_received": self.t3_first_result_received,
            "t4_search_completed": self.t4_search_completed,
            "t5_llm_started": self.t5_llm_started,
            "freshness_routing_ms": round(self.freshness_routing_duration_ms, 2),
            "search_duration_ms": (
                round(self.search_duration_ms, 2) if self.search_duration_ms is not None else None
            ),
            "pre_llm_latency_ms": round(self.total_pre_llm_latency_ms, 2),
        }


@dataclass
class PipelineResult:
    """Summary result of a pipeline execution."""

    question_id: str
    session_id: str
    decision: FreshnessDecision
    search_results: list[SearchResult] = field(default_factory=list)
    search_error: str | None = None
    latency_metrics: PipelineLatencyMetrics = field(default_factory=PipelineLatencyMetrics)


class SearchAugmentedPipeline:
    """Orchestrator for routing, searching, and generating answers for interview questions."""

    def __init__(
        self,
        llm_provider: LLMProvider,
        search_provider: SearchProvider | None = None,
        router: FreshnessRouter | None = None,
    ) -> None:
        self.llm_provider = llm_provider
        self.search_provider = search_provider
        self.router = router or FreshnessRouter()
        self._active_sessions: dict[str, str] = {}
        self._cancellations: dict[str, bool] = {}

    def cancel(self, session_id: str, question_id: str | None = None) -> None:
        """Cancel ongoing search and LLM generation for a session/question."""
        if question_id:
            self._cancellations[question_id] = True
        elif session_id in self._active_sessions:
            active_qid = self._active_sessions[session_id]
            self._cancellations[active_qid] = True

        if self.search_provider:
            self.search_provider.cancel_search(session_id, question_id)
        self.llm_provider.cancel_generation(session_id, question_id)

    def is_cancelled(self, session_id: str, question_id: str) -> bool:
        """Check if pipeline operation is cancelled or stale."""
        if self._cancellations.get(question_id, False):
            return True
        active_qid = self._active_sessions.get(session_id)
        if active_qid and active_qid != question_id:
            return True
        return False

    async def execute_stream(
        self,
        question_event: QuestionEvent,
        question_history: list[QuestionEvent] | None = None,
        conversation_history: list[dict[str, str]] | None = None,
    ) -> AsyncIterator[AnswerChunkEvent]:
        """Execute full freshness routing, search (if needed), and stream answer chunks."""
        session_id = question_event.session_id
        question_id = question_event.question_id
        self._active_sessions[session_id] = question_id
        self._cancellations[question_id] = False

        # T0: Question received
        t0 = time.time()
        metrics = PipelineLatencyMetrics(t0_question_received=t0)

        # Extract prior topic for pronoun resolution if available
        prior_topic: str | None = None
        if question_history:
            prior_questions = [
                q for q in question_history if q.question_id != question_id
            ]
            if prior_questions:
                prior_topic = prior_questions[-1].transcript

        # T1: Freshness decision with prior context resolution
        decision = self.router.route(question_event.transcript, prior_context=prior_topic)
        metrics.t1_freshness_decided = time.time()

        search_results: list[SearchResult] = []
        search_error: str | None = None

        if decision.requires_search:
            # Check cancellation before starting search
            if self.is_cancelled(session_id, question_id):
                logger.info(f"Pipeline cancelled before search for question {question_id}")
                return

            if self.search_provider:
                metrics.t2_search_started = time.time()
                query_to_search = decision.search_query or question_event.transcript
                logger.info(
                    f"Initiating search for question {question_id}: '{query_to_search}' (reason={decision.reason})"
                )

                try:
                    response = await self.search_provider.search(
                        query=query_to_search,
                        session_id=session_id,
                        question_id=question_id,
                    )
                    metrics.t4_search_completed = time.time()
                    metrics.t3_first_result_received = response.first_result_time

                    # Check cancellation after search completes (stale search check)
                    if self.is_cancelled(session_id, question_id):
                        logger.info(
                            f"Stale search results discarded for cancelled question {question_id}"
                        )
                        return

                    search_results = response.results
                    if response.is_empty:
                        search_error = "Web search returned 0 relevant results."
                        logger.warning(f"Search returned 0 results for question {question_id}")

                except SearchCancelledError:
                    logger.info(f"Search cancelled for question {question_id}")
                    return
                except SearchError as e:
                    metrics.t4_search_completed = time.time()
                    search_error = f"Web search failed: {e.message}"
                    logger.warning(
                        f"Search error for question {question_id}: {e.message} (safe fallback applied)"
                    )
                except Exception as e:
                    metrics.t4_search_completed = time.time()
                    search_error = f"Web search encountered an unexpected failure: {e}"
                    logger.error(f"Unexpected search error for question {question_id}: {e}")
            else:
                search_error = "Web search provider not configured."
                logger.warning(
                    f"Search required for {question_id} but no search provider configured"
                )

        # T5: LLM request started
        metrics.t5_llm_started = time.time()
        logger.info(
            f"Pre-LLM latency for question {question_id}: {metrics.total_pre_llm_latency_ms:.1f}ms "
            f"(routing={metrics.freshness_routing_duration_ms:.1f}ms, search={metrics.search_duration_ms}ms)"
        )

        # Check cancellation before LLM generation
        if self.is_cancelled(session_id, question_id):
            logger.info(f"Pipeline cancelled before LLM for question {question_id}")
            return

        # Stream from LLM provider
        async for chunk in self.llm_provider.generate_stream(
            question_event=question_event,
            question_history=question_history,
            search_results=search_results,
            search_error=search_error,
            conversation_history=conversation_history,
        ):
            yield chunk
