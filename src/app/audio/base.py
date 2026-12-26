"""Abstract base classes and contracts for audio sources."""

from abc import ABC, abstractmethod
from collections.abc import AsyncGenerator

from src.app.audio.types import AudioFormat, AudioFrame, AudioLifecycleState


class AudioSource(ABC):
    """Abstract base class defining the contract for realtime audio capture sources."""

    def __init__(self, audio_format: AudioFormat | None = None) -> None:
        self._format = audio_format or AudioFormat()
        self._state = AudioLifecycleState.STOPPED

    @property
    def format(self) -> AudioFormat:
        """Return the audio format configuration for this source."""
        return self._format

    @property
    def state(self) -> AudioLifecycleState:
        """Return the current lifecycle state."""
        return self._state

    @property
    def is_running(self) -> bool:
        """Check whether the audio source is actively capturing frames."""
        return self._state == AudioLifecycleState.RUNNING

    @abstractmethod
    async def start(self) -> None:
        """Start audio capture."""

    @abstractmethod
    async def stop(self) -> None:
        """Stop audio capture and release resources gracefully."""

    @abstractmethod
    async def read_frame(self, timeout: float | None = None) -> AudioFrame | None:
        """Read the next audio frame from the stream with an optional timeout."""

    async def __aiter__(self) -> AsyncGenerator[AudioFrame, None]:
        """Asynchronous iterator streaming audio frames until stopped."""
        while self.is_running:
            frame = await self.read_frame(timeout=0.2)
            if frame is not None:
                yield frame
