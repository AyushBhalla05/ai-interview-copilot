"""Core types and data models for realtime audio input."""

import time
from dataclasses import dataclass
from enum import StrEnum


class AudioLifecycleState(StrEnum):
    """Explicit lifecycle states for audio sources."""

    STOPPED = "STOPPED"
    STARTING = "STARTING"
    RUNNING = "RUNNING"
    STOPPING = "STOPPING"
    ERROR = "ERROR"


@dataclass(frozen=True)
class AudioFormat:
    """Standardized audio format specification.

    Defaults to 16 kHz, 16-bit Mono PCM (NVIDIA Riva / Nemotron streaming ASR standard).
    """

    sample_rate: int = 16000
    channels: int = 1
    sample_width: int = 2  # 16-bit PCM = 2 bytes per sample
    chunk_duration_ms: int = 50
    encoding: str = "pcm_s16le"

    @property
    def samples_per_chunk(self) -> int:
        """Calculate the number of audio samples per chunk."""
        return (self.sample_rate * self.chunk_duration_ms) // 1000

    @property
    def bytes_per_chunk(self) -> int:
        """Calculate the exact byte size of a single audio chunk."""
        return self.samples_per_chunk * self.channels * self.sample_width


@dataclass(frozen=True)
class AudioFrame:
    """Individual audio frame/chunk produced by an audio capture source."""

    data: bytes
    sequence_number: int
    captured_at: float  # High-resolution monotonic timestamp via time.perf_counter()
    sample_rate: int = 16000
    channels: int = 1
    duration_ms: float = 50.0

    @property
    def byte_length(self) -> int:
        """Return the size of the raw PCM buffer in bytes."""
        return len(self.data)

    @classmethod
    def create_now(
        cls,
        data: bytes,
        sequence_number: int,
        sample_rate: int = 16000,
        channels: int = 1,
        duration_ms: float = 50.0,
    ) -> "AudioFrame":
        """Factory helper creating an AudioFrame with the current high-resolution timestamp."""
        return cls(
            data=data,
            sequence_number=sequence_number,
            captured_at=time.perf_counter(),
            sample_rate=sample_rate,
            channels=channels,
            duration_ms=duration_ms,
        )


@dataclass(frozen=True)
class AudioDeviceInfo:
    """Metadata describing an audio hardware device."""

    index: int
    name: str
    max_input_channels: int
    default_sample_rate: float
    is_default: bool = False
