"""Abstract base class interface for streaming ASR services."""

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator

from src.app.asr.types import ASRConfig, ASRLifecycleState, TranscriptEvent
from src.app.audio.types import AudioFrame


class StreamingASRService(ABC):
    """Abstract interface defining the contract for realtime streaming ASR."""

    @abstractmethod
    async def start(self) -> None:
        """Start the streaming ASR service and establish connection."""
        pass

    @abstractmethod
    async def stop(self) -> None:
        """Gracefully terminate streaming session and release resources."""
        pass

    @abstractmethod
    async def push_audio(self, frame: AudioFrame) -> None:
        """Push an audio frame from Step 3 AudioSource into the ASR ingestion pipeline."""
        pass

    @abstractmethod
    def stream_transcripts(self) -> AsyncIterator[TranscriptEvent]:
        """Asynchronously stream interim partial and final committed transcript events."""
        pass

    @property
    @abstractmethod
    def state(self) -> ASRLifecycleState:
        """Current operational lifecycle state."""
        pass

    @property
    @abstractmethod
    def is_running(self) -> bool:
        """Whether the ASR service is currently active and streaming."""
        pass

    @property
    @abstractmethod
    def config(self) -> ASRConfig:
        """Active configuration for the ASR service."""
        pass
