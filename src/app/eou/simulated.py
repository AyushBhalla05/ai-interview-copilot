"""Deterministic simulated End-of-Utterance (EOU) test fixture."""

import time
from collections.abc import AsyncIterator

from src.app.asr.types import TranscriptEvent
from src.app.eou.base import TurnDetectorService
from src.app.eou.types import EOUConfig, TurnEvent, TurnLifecycleState
from src.app.logging.logger import get_logger

logger = get_logger("eou.simulated")


class SimulatedTurnDetector(TurnDetectorService):
    """Deterministic simulated turn detector fixture for offline testing."""

    def __init__(
        self,
        config: EOUConfig | None = None,
        force_eou_on_final: bool = True,
    ) -> None:
        super().__init__(config=config)
        self._force_eou_on_final = force_eou_on_final
        self._is_active = False

        self._current_session_id: str | None = None
        self._current_stream_id: str | None = None
        self._current_utterance_id: str | None = None
        self._current_transcript: str = ""
        self._turn_start_timestamp: float = 0.0
        self._turn_committed: bool = False
        self._final_received: bool = False
        self._final_timestamp: float | None = None

    @property
    def is_active(self) -> bool:
        """Return whether the simulated detector is active."""
        return self._is_active

    async def start(self) -> None:
        """Start the simulated turn detector."""
        self._is_active = True
        self._state = TurnLifecycleState.IDLE
        self._reset()

    async def stop(self) -> None:
        """Stop the simulated turn detector."""
        self._is_active = False
        self._state = TurnLifecycleState.IDLE
        self._reset()

    def _reset(self) -> None:
        """Reset internal turn buffers."""
        self._current_transcript = ""
        self._turn_start_timestamp = 0.0
        self._turn_committed = False
        self._final_received = False
        self._final_timestamp = None

    async def process_transcript_event(self, event: TranscriptEvent) -> TurnEvent | None:
        """Process a simulated TranscriptEvent and return TurnEvent if completed."""
        if not self._is_active:
            return None

        # 1. Stale stream discard
        if self._current_stream_id is not None and event.stream_id != self._current_stream_id:
            return None

        # 2. Interruption / Utterance shift
        if (
            self._current_utterance_id is not None
            and event.utterance_id != self._current_utterance_id
        ):
            self._reset()

        # 3. New utterance
        if self._current_utterance_id != event.utterance_id:
            self._current_utterance_id = event.utterance_id
            self._current_session_id = event.session_id
            self._current_stream_id = event.stream_id
            self._turn_start_timestamp = event.capture_timestamp or event.timestamp
            self._state = TurnLifecycleState.SPEAKING

        # 4. Transcript buffer
        text = event.text.strip()
        if text:
            self._current_transcript = text
            if not event.is_final:
                self._state = TurnLifecycleState.TRANSCRIPT_UPDATING

        # 5. Finality
        if event.is_final:
            self._final_received = True
            self._final_timestamp = event.timestamp

        # 6. Filter empty or noise turns (< min_words)
        tokens = self._current_transcript.split()
        if len(tokens) < self._config.min_words:
            if event.is_final:
                self._reset()
                self._state = TurnLifecycleState.IDLE
            return None

        # 7. Evaluate completion
        if self._final_received and not self._turn_committed:
            self._turn_committed = True
            self._state = TurnLifecycleState.TURN_COMPLETE
            eou_now = time.perf_counter()
            duration = max(0.0, eou_now - self._turn_start_timestamp)

            turn_event = TurnEvent(
                transcript=self._current_transcript,
                session_id=event.session_id,
                stream_id=event.stream_id,
                utterance_id=event.utterance_id,
                start_timestamp=self._turn_start_timestamp,
                eou_timestamp=eou_now,
                final_timestamp=self._final_timestamp,
                duration=duration,
                confidence=event.confidence,
                is_complete=True,
                source="simulated_eou",
                raw_metadata={
                    "simulated": True,
                    "strategy": self._config.strategy.value,
                },
            )
            self._state = TurnLifecycleState.IDLE
            return turn_event

        return None

    async def stream_turns(
        self,
        transcript_stream: AsyncIterator[TranscriptEvent],
    ) -> AsyncIterator[TurnEvent]:
        """Asynchronously stream TurnEvents from TranscriptEvents."""
        if not self._is_active:
            await self.start()

        async for event in transcript_stream:
            turn = await self.process_transcript_event(event)
            if turn is not None:
                yield turn
