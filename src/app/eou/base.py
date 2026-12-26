"""Abstract base interface for End-of-Utterance / Turn Detection."""

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator

from src.app.asr.types import TranscriptEvent
from src.app.eou.types import EOUConfig, TurnEvent, TurnLifecycleState


class TurnDetectorService(ABC):
    """Abstract interface for consuming ASR transcripts and emitting TurnEvents."""

    def __init__(self, config: EOUConfig | None = None) -> None:
        self._config = config or EOUConfig()
        self._state: TurnLifecycleState = TurnLifecycleState.IDLE

    @property
    def config(self) -> EOUConfig:
        """Get the current detector configuration."""
        return self._config

    @property
    def state(self) -> TurnLifecycleState:
        """Get the current turn lifecycle state."""
        return self._state

    @property
    @abstractmethod
    def is_active(self) -> bool:
        """Return whether the turn detector is actively running."""
        ...

    @abstractmethod
    async def start(self) -> None:
        """Start the turn detector service."""
        ...

    @abstractmethod
    async def stop(self) -> None:
        """Stop the turn detector service and flush pending buffers."""
        ...

    @abstractmethod
    async def process_transcript_event(self, event: TranscriptEvent) -> TurnEvent | None:
        """Process a single TranscriptEvent from ASR and return a TurnEvent if complete."""
        ...

    @abstractmethod
    async def stream_turns(
        self,
        transcript_stream: AsyncIterator[TranscriptEvent],
    ) -> AsyncIterator[TurnEvent]:
        """Asynchronously consume a stream of TranscriptEvents and yield TurnEvents."""
        ...
