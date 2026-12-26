"""LLM domain types, streaming answer events, configuration, and domain exceptions."""

import time
from dataclasses import dataclass, field
from typing import Any


class LLMError(Exception):
    """Base exception for all LLM domain errors."""

    pass


class LLMConfigurationError(LLMError):
    """Raised when LLM configuration is invalid or missing required values."""

    pass


class LLMAuthenticationError(LLMError):
    """Raised when authentication with the NVIDIA API fails."""

    pass


class LLMProviderError(LLMError):
    """Raised when the NVIDIA upstream provider returns an error."""

    pass


class LLMTimeoutError(LLMError):
    """Raised when an LLM streaming request times out."""

    pass


class LLMCancelledError(LLMError):
    """Raised when an ongoing LLM generation task is cancelled."""

    pass


class LLMMalformedResponseError(LLMError):
    """Raised when the provider response format is unexpected or malformed."""

    pass


@dataclass
class LLMConfig:
    """Strongly typed configuration for the NVIDIA LLM integration."""

    model: str = "z-ai/glm-5.3-flash"
    base_url: str = "https://integrate.api.nvidia.com/v1"
    api_key: str | None = None
    temperature: float = 0.2
    max_tokens: int = 1024
    timeout_seconds: float = 30.0
    stream: bool = True
    enable_reasoning_filter: bool = True

    def sanitize_for_log(self) -> dict[str, Any]:
        """Return safe representation with masked credentials."""
        return {
            "model": self.model,
            "base_url": self.base_url,
            "api_key_configured": bool(self.api_key),
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "timeout_seconds": self.timeout_seconds,
            "stream": self.stream,
        }


@dataclass(frozen=True)
class AnswerChunkEvent:
    """Immutable event representing an incremental streaming answer chunk."""

    session_id: str
    question_id: str
    chunk_id: str
    sequence_number: int
    delta: str
    is_final: bool = False
    finish_reason: str | None = None
    timestamp: float = field(default_factory=time.time)
    time_to_first_token_ms: float | None = None
    total_generation_time_ms: float | None = None
    raw_metadata: dict[str, Any] = field(default_factory=dict)
