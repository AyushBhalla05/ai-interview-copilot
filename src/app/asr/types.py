"""Type definitions and event models for NVIDIA Streaming ASR."""

import time
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class TranscriptType(StrEnum):
    """Classification of an ASR transcription event."""

    PARTIAL = "PARTIAL"
    FINAL = "FINAL"


class ASRLifecycleState(StrEnum):
    """Lifecycle states of the streaming ASR service."""

    DISCONNECTED = "DISCONNECTED"
    CONNECTING = "CONNECTING"
    CONNECTED = "CONNECTED"
    STREAMING = "STREAMING"
    STOPPING = "STOPPING"
    STOPPED = "STOPPED"
    ERROR = "ERROR"


@dataclass(frozen=True)
class TranscriptEvent:
    """Immutable event emitted during streaming speech recognition."""

    text: str
    type: TranscriptType
    is_final: bool
    session_id: str
    stream_id: str
    utterance_id: str
    timestamp: float = field(default_factory=time.perf_counter)
    confidence: float | None = None
    first_frame_timestamp: float | None = None
    capture_timestamp: float | None = None
    raw_metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def latency_from_capture(self) -> float | None:
        """High-resolution latency from audio capture to transcript emission in ms."""
        if self.capture_timestamp is not None:
            return (self.timestamp - self.capture_timestamp) * 1000.0
        return None


@dataclass
class ASRConfig:
    """Configuration settings for NVIDIA streaming ASR service."""

    api_key: str | None = None
    server: str = "grpc.nvcf.nvidia.com:443"
    model: str = "nemotron-asr-streaming"
    function_id: str = "bb0837de-8c7b-481f-9ec8-ef5663e9c1fa"
    language_code: str = "en-US"
    sample_rate: int = 16000
    channels: int = 1
    interim_results: bool = True
    use_ssl: bool = True
    max_reconnect_attempts: int = 3
    reconnect_delay_seconds: float = 1.0
