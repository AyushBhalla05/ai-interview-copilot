"""NVIDIA LLM Service implementing real-time streaming answer generation."""

import asyncio
import re
import time
from collections.abc import AsyncIterator

from openai import (
    APIConnectionError,
    APIError,
    APITimeoutError,
    AsyncOpenAI,
    AuthenticationError,
    InternalServerError,
)

from src.app.config.settings import get_settings
from src.app.llm.base import LLMProvider
from src.app.llm.prompt import PromptBuilder
from src.app.llm.types import (
    AnswerChunkEvent,
    LLMAuthenticationError,
    LLMCancelledError,
    LLMConfig,
    LLMConfigurationError,
    LLMProviderError,
    LLMTimeoutError,
)
from src.app.logging.logger import get_logger
from src.app.question.types import QuestionEvent
from src.app.search.types import SearchResult

logger = get_logger("llm.service")


class NvidiaLLMService(LLMProvider):
    """NVIDIA-hosted LLM streaming service via OpenAI-compatible NIM endpoint."""

    def __init__(
        self,
        config: LLMConfig | None = None,
        prompt_builder: PromptBuilder | None = None,
    ) -> None:
        settings = get_settings()
        self.config = config or LLMConfig(
            model=settings.nvidia_llm_model,
            base_url=settings.nvidia_base_url,
            api_key=settings.nvidia_api_key,
            temperature=settings.nvidia_llm_temperature,
            max_tokens=settings.nvidia_llm_max_tokens,
            timeout_seconds=settings.nvidia_llm_timeout_seconds,
        )
        self.prompt_builder = prompt_builder or PromptBuilder()
        self._active_generations: dict[str, str] = {}  # session_id -> active question_id
        self._cancellation_flags: dict[str, bool] = {}  # question_id -> is_cancelled

        self._client: AsyncOpenAI | None = None
        if self.config.api_key:
            self._client = AsyncOpenAI(
                api_key=self.config.api_key,
                base_url=self.config.base_url,
                timeout=self.config.timeout_seconds,
            )

    def _ensure_client(self) -> AsyncOpenAI:
        """Validate configuration and return configured AsyncOpenAI client."""
        if not self.config.api_key:
            raise LLMConfigurationError(
                "NVIDIA_API_KEY is not configured. Realtime LLM inference requires a valid API key."
            )
        if self._client is None:
            self._client = AsyncOpenAI(
                api_key=self.config.api_key,
                base_url=self.config.base_url,
                timeout=self.config.timeout_seconds,
                max_retries=0,
            )
        return self._client

    def cancel_generation(self, session_id: str, question_id: str | None = None) -> None:
        """Cancel ongoing generation for a session or specific question."""
        if question_id:
            self._cancellation_flags[question_id] = True
            logger.info(f"Cancellation requested for question {question_id} (session {session_id})")
        elif session_id in self._active_generations:
            active_qid = self._active_generations[session_id]
            self._cancellation_flags[active_qid] = True
            logger.info(
                f"Cancellation requested for active question {active_qid} in session {session_id}"
            )

    def is_cancelled(self, session_id: str, question_id: str) -> bool:
        """Check if generation for the question has been cancelled."""
        if self._cancellation_flags.get(question_id, False):
            return True
        active_qid = self._active_generations.get(session_id)
        if active_qid and active_qid != question_id:
            # Another question has taken over the session
            return True
        return False

    async def generate_stream(
        self,
        question_event: QuestionEvent,
        question_history: list[QuestionEvent] | None = None,
        search_results: list[SearchResult] | None = None,
        search_error: str | None = None,
        conversation_history: list[dict[str, str]] | None = None,
    ) -> AsyncIterator[AnswerChunkEvent]:
        """Stream answer chunks from NVIDIA LLM for a given QuestionEvent."""
        client = self._ensure_client()
        session_id = question_event.session_id
        question_id = question_event.question_id
        source_metadata = {
            "search_results": [
                {
                    "title": r.title,
                    "url": r.url,
                    "domain": r.domain,
                    "published_date": r.published_date,
                    "is_authoritative": r.is_authoritative,
                }
                for r in (search_results or [])
            ]
        }

        # Register this question as the active generation for the session
        self._active_generations[session_id] = question_id
        self._cancellation_flags[question_id] = False

        # Build interview prompt messages with search and conversation context
        messages = self.prompt_builder.build_messages(
            question_event,
            question_history,
            search_results=search_results,
            search_error=search_error,
            conversation_history=conversation_history,
        )

        t0 = question_event.timestamp
        t1 = time.time()
        first_token_received = False
        time_to_first_token_ms: float | None = None
        seq = 0
        in_think_tag = False
        is_final = False

        logger.info(
            f"Starting LLM generation for question {question_id} (session={session_id}, model={self.config.model})"
        )

        try:
            response_stream = await client.chat.completions.create(
                model=self.config.model,
                messages=messages,  # type: ignore[arg-type]
                temperature=self.config.temperature,
                max_tokens=self.config.max_tokens,
                stream=True,
                extra_body={"chat_template_kwargs": {"enable_thinking": False}},
            )

            async for chunk in response_stream:
                if self.is_cancelled(session_id, question_id):
                    logger.info(f"LLM generation cancelled for question {question_id}")
                    seq += 1
                    t_now = time.time()
                    event = AnswerChunkEvent(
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
                    yield event
                    return

                if not chunk.choices:
                    continue

                choice = chunk.choices[0]
                delta_obj = choice.delta
                finish_reason = choice.finish_reason

                # Extract content delta (filter out reasoning_content if emitted by model)
                content = getattr(delta_obj, "content", None) or ""

                # Handle <think> tags if model emits them directly in content
                if in_think_tag:
                    if "</think>" in content:
                        in_think_tag = False
                        content = re.sub(r"^.*?</think>", "", content, flags=re.DOTALL)
                    else:
                        content = ""
                else:
                    if "<think>" in content:
                        if "</think>" in content:
                            content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL)
                        else:
                            in_think_tag = True
                            content = re.sub(r"<think>.*$", "", content, flags=re.DOTALL)

                if not content and not finish_reason:
                    continue

                now = time.time()
                if not first_token_received and content:
                    first_token_received = True
                    time_to_first_token_ms = (now - t1) * 1000
                    e2e_first_token_ms = (now - t0) * 1000 if t0 else None
                    logger.info(
                        f"First token received for question {question_id} (TTFT: {time_to_first_token_ms:.1f}ms, E2E: {e2e_first_token_ms}ms)"
                    )

                seq += 1
                is_final = bool(finish_reason)
                total_time_ms = (now - t1) * 1000 if is_final else None

                event = AnswerChunkEvent(
                    session_id=session_id,
                    question_id=question_id,
                    chunk_id=f"chunk_{question_id}_{seq}",
                    sequence_number=seq,
                    delta=content,
                    is_final=is_final,
                    finish_reason=finish_reason,
                    timestamp=now,
                    time_to_first_token_ms=time_to_first_token_ms,
                    total_generation_time_ms=total_time_ms,
                    raw_metadata=source_metadata,
                )
                yield event

                if is_final:
                    logger.info(
                        f"Finished LLM generation for question {question_id} (chunks={seq}, duration={total_time_ms:.1f}ms)"
                    )
                    return

            # If stream finished without explicit finish_reason
            if not is_final:
                seq += 1
                now = time.time()
                yield AnswerChunkEvent(
                    session_id=session_id,
                    question_id=question_id,
                    chunk_id=f"chunk_{question_id}_{seq}",
                    sequence_number=seq,
                    delta="",
                    is_final=True,
                    finish_reason="stop",
                    timestamp=now,
                    time_to_first_token_ms=time_to_first_token_ms,
                    total_generation_time_ms=(now - t1) * 1000,
                    raw_metadata=source_metadata,
                )

        except AuthenticationError as e:
            logger.error(f"NVIDIA API authentication error: {e.message}")
            raise LLMAuthenticationError(
                "NVIDIA API authentication failed: Check NVIDIA_API_KEY"
            ) from None
        except APITimeoutError as e:
            logger.error(f"NVIDIA API request timeout: {e.message}")
            raise LLMTimeoutError("NVIDIA API request timed out") from None
        except (APIConnectionError, InternalServerError, APIError) as e:
            logger.error(f"NVIDIA API upstream error: {getattr(e, 'message', str(e))}")
            raise LLMProviderError(
                f"NVIDIA LLM provider error: {getattr(e, 'message', 'Upstream error')}"
            ) from None
        except asyncio.CancelledError:
            logger.info(f"Task cancelled during LLM generation for question {question_id}")
            raise LLMCancelledError(
                f"LLM generation cancelled for question {question_id}"
            ) from None
        finally:
            if self._active_generations.get(session_id) == question_id:
                self._active_generations.pop(session_id, None)
            self._cancellation_flags.pop(question_id, None)
