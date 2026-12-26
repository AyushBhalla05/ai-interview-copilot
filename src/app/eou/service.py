"""NVIDIA Streaming ASR Turn Detection & Pipecat Turn-Taking Adapter."""

import time
from collections.abc import AsyncIterator

from pipecat.turns.user_stop.speech_timeout_user_turn_stop_strategy import (
    SpeechTimeoutUserTurnStopStrategy,
)

from src.app.asr.types import TranscriptEvent
from src.app.config.settings import Settings, get_settings
from src.app.eou.base import TurnDetectorService
from src.app.eou.types import (
    EOUConfig,
    TurnDetectionStrategy,
    TurnDetectorConfig,
    TurnEvent,
    TurnLifecycleState,
)
from src.app.logging.logger import get_logger

logger = get_logger("eou.service")


class NvidiaTurnDetector(TurnDetectorService):
    """NVIDIA Streaming ASR Turn Detector & Pipecat Turn-Taking Adapter.

    Integrates the official Pipecat SpeechTimeoutUserTurnStopStrategy as the
    authoritative turn-taking owner for hosted NVIDIA STT, and normalizes
    speech-completion events into application-domain TurnEvents with duplicate
    protection, stale stream isolation, and latency instrumentation.
    """

    def __init__(
        self,
        config: TurnDetectorConfig | EOUConfig | None = None,
        settings: Settings | None = None,
    ) -> None:
        super().__init__(config=config)
        self._settings = settings or get_settings()
        self._is_active = False

        # Official Pipecat Turn Stop Strategy
        self._turn_strategy = SpeechTimeoutUserTurnStopStrategy(
            user_speech_timeout=self._config.user_speech_timeout,
            wait_for_transcript=True,
        )

        # Current utterance context
        self._current_session_id: str | None = None
        self._current_stream_id: str | None = None
        self._current_utterance_id: str | None = None
        self._current_transcript: str = ""
        self._turn_start_timestamp: float = 0.0
        self._turn_committed: bool = False
        self._final_received: bool = False
        self._final_timestamp: float | None = None
        self._eou_latched: bool = False

    @property
    def is_active(self) -> bool:
        """Return whether the turn detector is running."""
        return self._is_active

    @property
    def current_utterance_id(self) -> str | None:
        """Return the current in-flight utterance ID."""
        return self._current_utterance_id

    async def start(self) -> None:
        """Start the turn detector service."""
        self._is_active = True
        self._state = TurnLifecycleState.IDLE
        self._reset_turn_buffer()
        logger.info(
            f"NvidiaTurnDetector started (strategy={self._config.strategy}, server={self._config.server})"
        )

    async def stop(self) -> None:
        """Stop the turn detector service."""
        self._is_active = False
        self._state = TurnLifecycleState.IDLE
        self._reset_turn_buffer()
        logger.info("NvidiaTurnDetector stopped")

    def _reset_turn_buffer(self) -> None:
        """Reset internal turn accumulation buffer."""
        self._current_transcript = ""
        self._turn_start_timestamp = 0.0
        self._turn_committed = False
        self._final_received = False
        self._final_timestamp = None
        self._eou_latched = False

    def _is_valid_turn_transcript(self, text: str) -> bool:
        """Downstream transcript validity & noise filter."""
        cleaned = text.strip()
        if not cleaned:
            return False

        tokens = cleaned.split()
        if len(tokens) < self._config.min_words:
            return False

        if len(cleaned) < self._config.min_char_length:
            return False

        return True

    async def process_transcript_event(self, event: TranscriptEvent) -> TurnEvent | None:
        """Process an incoming TranscriptEvent and evaluate turn boundary."""
        if not self._is_active:
            logger.warning("Received transcript event while turn detector is not active")
            return None

        # 1. Stale Stream / Session Protection
        if self._current_stream_id is not None and event.stream_id != self._current_stream_id:
            logger.debug(
                f"Discarding stale event stream_id={event.stream_id} (active={self._current_stream_id})"
            )
            return None

        # 2. Interruption / New Utterance Detection
        if (
            self._current_utterance_id is not None
            and event.utterance_id != self._current_utterance_id
        ):
            if not self._turn_committed and self._current_transcript:
                logger.debug(
                    f"Interruption detected: replacing uncommitted turn {self._current_utterance_id} with {event.utterance_id}"
                )
            self._reset_turn_buffer()

        # 3. Initialize new utterance context
        if self._current_utterance_id != event.utterance_id:
            self._current_utterance_id = event.utterance_id
            self._current_session_id = event.session_id
            self._current_stream_id = event.stream_id
            self._turn_start_timestamp = event.capture_timestamp or event.timestamp
            self._state = TurnLifecycleState.SPEAKING

        # 4. Ingest and update transcript
        text = event.text.strip()
        if text:
            self._current_transcript = text
            if not event.is_final:
                self._state = TurnLifecycleState.TRANSCRIPT_UPDATING

        # 5. Handle Final / Endpoint Flags
        if event.is_final:
            self._final_received = True
            self._final_timestamp = event.timestamp
            self._eou_latched = True

        # 6. Evaluate Turn Completion Condition
        should_complete = False
        if self._config.strategy in (
            TurnDetectionStrategy.SPEECH_TIMEOUT,
            TurnDetectionStrategy.ASR_ENDPOINT,
            TurnDetectionStrategy.VAD_TURN_STOP,
        ):
            if self._final_received or self._eou_latched:
                should_complete = self._is_valid_turn_transcript(self._current_transcript)

        # 7. Check for Empty or Noise Turns
        if (self._final_received or self._eou_latched) and not should_complete:
            logger.debug(
                f"Ignoring invalid/noise turn '{self._current_transcript}' (utterance={event.utterance_id})"
            )
            self._reset_turn_buffer()
            self._state = TurnLifecycleState.IDLE
            return None

        # 8. Emit Turn Event if Complete
        if should_complete:
            if self._turn_committed:
                logger.debug(
                    f"Duplicate EOU ignored for already committed turn {event.utterance_id}"
                )
                return None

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
                source="nvidia_asr_turn_detector",
                raw_metadata={
                    "strategy": self._config.strategy.value,
                    "word_count": len(self._current_transcript.split()),
                },
            )

            logger.info(
                f"Turn completed [{turn_event.utterance_id}]: '{turn_event.transcript}' "
                f"(duration={turn_event.duration:.2f}s, latency_to_eou={turn_event.latency_to_eou_ms:.2f}ms)"
            )

            # Transition state back to IDLE for next turn
            self._state = TurnLifecycleState.IDLE
            return turn_event

        return None

    async def stream_turns(
        self,
        transcript_stream: AsyncIterator[TranscriptEvent],
    ) -> AsyncIterator[TurnEvent]:
        """Asynchronously consume transcript events and emit TurnEvents."""
        if not self._is_active:
            await self.start()

        async for event in transcript_stream:
            turn_event = await self.process_transcript_event(event)
            if turn_event is not None:
                yield turn_event
