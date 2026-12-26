"""Unit tests for Step 7 NVIDIA LLM Integration."""

import asyncio
import time
from unittest.mock import AsyncMock, MagicMock

import pytest
from openai import (
    APITimeoutError,
    AuthenticationError,
    InternalServerError,
)

from src.app.llm.prompt import PromptBuilder
from src.app.llm.service import NvidiaLLMService
from src.app.llm.simulated import SimulatedLLMService
from src.app.llm.types import (
    LLMAuthenticationError,
    LLMConfig,
    LLMConfigurationError,
    LLMError,
    LLMProviderError,
    LLMTimeoutError,
)
from src.app.question.types import QuestionEvent


def test_llm_config_defaults_and_sanitization() -> None:
    """Test LLMConfig default values and secret masking in log outputs."""
    config = LLMConfig(
        model="z-ai/glm-5.3-flash",
        api_key="nvapi-super-secret-key-12345",
    )
    assert config.model == "z-ai/glm-5.3-flash"
    assert config.base_url == "https://integrate.api.nvidia.com/v1"
    assert config.temperature == 0.2
    assert config.stream is True

    safe_log = config.sanitize_for_log()
    assert "nvapi-super-secret-key-12345" not in str(safe_log)
    assert safe_log["api_key_configured"] is True


def test_prompt_builder_basic() -> None:
    """Test standard prompt construction with user question."""
    builder = PromptBuilder()
    q = QuestionEvent(
        session_id="s1",
        question_id="q1",
        utterance_id="u1",
        stream_id="st1",
        transcript="Explain polymorphism in object-oriented programming.",
        timestamp=time.time(),
        sequence_number=1,
    )
    messages = builder.build_messages(q)
    assert len(messages) == 2
    assert messages[0]["role"] == "system"
    assert "expert AI technical interview coach" in messages[0]["content"]
    assert messages[1]["role"] == "user"
    assert messages[1]["content"] == "Explain polymorphism in object-oriented programming."


def test_prompt_builder_with_job_role() -> None:
    """Test prompt construction with injected target job role."""
    builder = PromptBuilder()
    q = QuestionEvent(
        session_id="s1",
        question_id="q1",
        utterance_id="u1",
        stream_id="st1",
        transcript="How do you handle distributed transactions?",
        timestamp=time.time(),
        sequence_number=1,
        job_role="Principal Distributed Systems Engineer",
    )
    messages = builder.build_messages(q)
    assert "Principal Distributed Systems Engineer" in messages[0]["content"]


def test_prompt_builder_with_history() -> None:
    """Test prompt construction incorporating prior question history."""
    builder = PromptBuilder()
    prior_q1 = QuestionEvent(
        session_id="s1",
        question_id="q1",
        utterance_id="u1",
        stream_id="st1",
        transcript="What is two-phase commit?",
        timestamp=time.time() - 30,
        sequence_number=1,
    )
    current_q = QuestionEvent(
        session_id="s1",
        question_id="q2",
        utterance_id="u2",
        stream_id="st1",
        transcript="What are the main drawbacks of 2PC?",
        timestamp=time.time(),
        sequence_number=2,
    )
    messages = builder.build_messages(current_q, question_history=[prior_q1, current_q])
    assert len(messages) == 3
    assert "Recent Interview Context" in messages[1]["content"]
    assert "two-phase commit" in messages[1]["content"]
    assert messages[2]["content"] == "What are the main drawbacks of 2PC?"


def test_prompt_builder_with_conversation_history() -> None:
    """Test that PromptBuilder correctly structures alternating user and assistant turns."""
    builder = PromptBuilder()
    current_q = QuestionEvent(
        session_id="s1",
        question_id="q2",
        utterance_id="u2",
        stream_id="st1",
        transcript="What are its main features?",
        timestamp=time.time(),
        sequence_number=2,
        job_role="Senior Backend Engineer",
    )
    conversation_history = [
        {"role": "user", "content": "What is Java?"},
        {
            "role": "assistant",
            "content": "Java is a class-based, object-oriented programming language designed for portability.",
        },
    ]
    messages = builder.build_messages(current_q, conversation_history=conversation_history)
    # Expected: 1 system, 2 historical turns (user, assistant), 1 current user turn = 4 messages
    assert len(messages) == 4
    assert messages[0]["role"] == "system"
    assert "Conversational Continuity & Coreference" in messages[0]["content"]
    assert "Senior Backend Engineer" in messages[0]["content"]
    assert messages[1] == {"role": "user", "content": "What is Java?"}
    assert messages[2]["role"] == "assistant"
    assert "object-oriented" in messages[2]["content"]
    assert messages[3] == {"role": "user", "content": "What are its main features?"}



def test_prompt_builder_empty_transcript_rejection() -> None:
    """Test that empty or whitespace transcripts are rejected by the prompt builder."""
    builder = PromptBuilder()
    q = QuestionEvent(
        session_id="s1",
        question_id="q1",
        utterance_id="u1",
        stream_id="st1",
        transcript="   ",
        timestamp=time.time(),
        sequence_number=1,
    )
    with pytest.raises(LLMError):
        builder.build_messages(q)


@pytest.mark.asyncio
async def test_simulated_llm_streaming() -> None:
    """Test simulated streaming generation, TTFT measurement, and monotonic chunk sequencing."""
    service = SimulatedLLMService(chunk_delay_ms=2.0)
    q = QuestionEvent(
        session_id="sess-sim-1",
        question_id="q_sim_1",
        utterance_id="utt-sim-1",
        stream_id="stream-1",
        transcript="Explain ACID properties.",
        timestamp=time.time(),
        sequence_number=1,
    )

    chunks = []
    async for chunk in service.generate_stream(q):
        chunks.append(chunk)

    assert len(chunks) > 0
    assert chunks[0].sequence_number == 1
    assert chunks[0].time_to_first_token_ms is not None
    assert chunks[-1].is_final is True
    assert chunks[-1].finish_reason == "stop"
    assert chunks[-1].total_generation_time_ms is not None

    # Verify strictly monotonic ordering of chunks
    for i in range(len(chunks)):
        assert chunks[i].sequence_number == i + 1
        assert chunks[i].question_id == "q_sim_1"
        assert chunks[i].session_id == "sess-sim-1"


@pytest.mark.asyncio
async def test_simulated_llm_cancellation() -> None:
    """Test cancelling an in-flight LLM stream."""
    service = SimulatedLLMService(chunk_delay_ms=15.0)
    q = QuestionEvent(
        session_id="sess-cancel-1",
        question_id="q_cancel_1",
        utterance_id="utt-c-1",
        stream_id="stream-1",
        transcript="Explain Raft consensus in detail.",
        timestamp=time.time(),
        sequence_number=1,
    )

    async def trigger_cancel() -> None:
        await asyncio.sleep(0.02)
        service.cancel_generation("sess-cancel-1", "q_cancel_1")

    cancel_task = asyncio.create_task(trigger_cancel())
    chunks = []
    async for chunk in service.generate_stream(q):
        chunks.append(chunk)
    await cancel_task

    assert len(chunks) > 0
    assert chunks[-1].finish_reason == "cancelled"
    assert chunks[-1].is_final is True


@pytest.mark.asyncio
async def test_simulated_llm_error_injection() -> None:
    """Test simulated error propagation for auth, timeout, and provider failure."""
    q = QuestionEvent(
        session_id="sess-err-1",
        question_id="q_err_1",
        utterance_id="utt-err-1",
        stream_id="stream-1",
        transcript="Test question",
        timestamp=time.time(),
        sequence_number=1,
    )

    auth_service = SimulatedLLMService(simulate_error="auth")
    with pytest.raises(LLMAuthenticationError):
        async for _ in auth_service.generate_stream(q):
            pass

    timeout_service = SimulatedLLMService(simulate_error="timeout")
    with pytest.raises(LLMTimeoutError):
        async for _ in timeout_service.generate_stream(q):
            pass

    provider_service = SimulatedLLMService(simulate_error="provider")
    with pytest.raises(LLMProviderError):
        async for _ in provider_service.generate_stream(q):
            pass


@pytest.mark.asyncio
async def test_nvidia_llm_unconfigured_error() -> None:
    """Test that NvidiaLLMService raises LLMConfigurationError when no API key is provided."""
    service = NvidiaLLMService(config=LLMConfig(api_key=None))
    q = QuestionEvent(
        session_id="s1",
        question_id="q1",
        utterance_id="u1",
        stream_id="st1",
        transcript="Test",
        timestamp=time.time(),
        sequence_number=1,
    )
    with pytest.raises(LLMConfigurationError):
        async for _ in service.generate_stream(q):
            pass


@pytest.mark.asyncio
async def test_nvidia_llm_mocked_streaming_and_reasoning_filter() -> None:
    """Test NvidiaLLMService with mocked AsyncOpenAI streaming response and think tag filtering."""
    service = NvidiaLLMService(
        config=LLMConfig(api_key="mock-key-nvapi-12345", model="z-ai/glm-5.3-flash")
    )

    # Mock chunk objects
    chunk1 = MagicMock()
    chunk1.choices = [
        MagicMock(
            delta=MagicMock(content="<think>internal reasoning</think>Polymorphism allows "),
            finish_reason=None,
        )
    ]

    chunk2 = MagicMock()
    chunk2.choices = [
        MagicMock(
            delta=MagicMock(content="objects to be treated as instances of their parent class."),
            finish_reason="stop",
        )
    ]

    async def mock_chunk_generator():
        yield chunk1
        yield chunk2

    mock_client = MagicMock()
    mock_client.chat.completions.create = AsyncMock(return_value=mock_chunk_generator())
    service._client = mock_client

    q = QuestionEvent(
        session_id="sess-mock-1",
        question_id="q_mock_1",
        utterance_id="utt-m-1",
        stream_id="stream-1",
        transcript="Explain polymorphism.",
        timestamp=time.time(),
        sequence_number=1,
    )

    chunks = []
    async for chunk in service.generate_stream(q):
        chunks.append(chunk)

    assert len(chunks) == 2
    # Ensure <think> tags were filtered from content
    assert "<think>" not in chunks[0].delta
    assert "Polymorphism allows " in chunks[0].delta
    assert chunks[1].is_final is True
    assert chunks[1].finish_reason == "stop"


@pytest.mark.asyncio
async def test_nvidia_llm_mocked_error_handling() -> None:
    """Test that upstream OpenAI exceptions are mapped to domain LLM exceptions."""
    service = NvidiaLLMService(config=LLMConfig(api_key="mock-key"))

    q = QuestionEvent(
        session_id="s1",
        question_id="q1",
        utterance_id="u1",
        stream_id="st1",
        transcript="Test error mapping",
        timestamp=time.time(),
        sequence_number=1,
    )

    # Test Authentication Error
    mock_auth_client = MagicMock()
    mock_auth_client.chat.completions.create = AsyncMock(
        side_effect=AuthenticationError(
            message="Invalid API Key", response=MagicMock(status_code=401), body=None
        )
    )
    service._client = mock_auth_client
    with pytest.raises(LLMAuthenticationError):
        async for _ in service.generate_stream(q):
            pass

    # Test Timeout Error
    mock_timeout_client = MagicMock()
    mock_timeout_client.chat.completions.create = AsyncMock(
        side_effect=APITimeoutError(request=MagicMock())
    )
    service._client = mock_timeout_client
    with pytest.raises(LLMTimeoutError):
        async for _ in service.generate_stream(q):
            pass

    # Test Provider Error
    mock_provider_client = MagicMock()
    mock_provider_client.chat.completions.create = AsyncMock(
        side_effect=InternalServerError(
            message="NVIDIA NIM Unavailable", response=MagicMock(status_code=500), body=None
        )
    )
    service._client = mock_provider_client
    with pytest.raises(LLMProviderError):
        async for _ in service.generate_stream(q):
            pass
