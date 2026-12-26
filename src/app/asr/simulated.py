"""Deterministic synthetic ASR implementation for offline testing and test fixtures."""

import asyncio
import time
import uuid
from collections.abc import AsyncIterator

from src.app.asr.base import StreamingASRService
from src.app.asr.types import ASRConfig, ASRLifecycleState, TranscriptEvent, TranscriptType
from src.app.audio.types import AudioFrame
from src.app.logging.logger import get_logger

logger = get_logger("asr.simulated")


class SimulatedASRService(StreamingASRService):
    """Deterministic simulated ASR service that transcribes mock phrases for testing."""

    def __init__(
        self,
        config: ASRConfig | None = None,
        scripted_phrases: list[str] | None = None,
        words_per_partial: int = 2,
    ) -> None:
        self._config = config or ASRConfig()
        self._scripted_phrases = scripted_phrases or [
            "Tell me about yourself.",
            "What is polymorphism in Java?",
        ]
        self._words_per_partial = words_per_partial
        self._state = ASRLifecycleState.DISCONNECTED
        self._session_id = str(uuid.uuid4())
        self._stream_id = str(uuid.uuid4())
        self._phrase_index = 0
        self._frame_count = 0
        self._event_queue: asyncio.Queue[TranscriptEvent | None] = asyncio.Queue()
        self._lock = asyncio.Lock()

    @property
    def state(self) -> ASRLifecycleState:
        return self._state

    @property
    def is_running(self) -> bool:
        return self._state in (ASRLifecycleState.CONNECTED, ASRLifecycleState.STREAMING)

    @property
    def config(self) -> ASRConfig:
        return self._config

    @property
    def session_id(self) -> str:
        return self._session_id

    @property
    def stream_id(self) -> str:
        return self._stream_id

    async def start(self) -> None:
        async with self._lock:
            if self.is_running:
                logger.warning("Simulated ASR start called while already active")
                return
            self._state = ASRLifecycleState.CONNECTING
            self._session_id = str(uuid.uuid4())
            self._stream_id = str(uuid.uuid4())
            self._frame_count = 0
            self._state = ASRLifecycleState.CONNECTED
            logger.info("Simulated ASR connected", extra={"session_id": self._session_id})

    async def stop(self) -> None:
        async with self._lock:
            if self._state == ASRLifecycleState.STOPPED:
                return
            self._state = ASRLifecycleState.STOPPING
            # Signal end of stream to listeners
            await self._event_queue.put(None)
            self._state = ASRLifecycleState.STOPPED
            logger.info("Simulated ASR stopped", extra={"session_id": self._session_id})

    async def push_audio(self, frame: AudioFrame) -> None:
        """Process incoming audio frame and generate partial/final transcript events."""
        if not self.is_running:
            return

        self._state = ASRLifecycleState.STREAMING
        self._frame_count += 1

        # Emit simulated partial transcripts after every few frames
        target_phrase = self._scripted_phrases[self._phrase_index % len(self._scripted_phrases)]
        words = target_phrase.split()
        total_words = len(words)

        # Every 4 frames (~200ms of audio), progress the partial transcription
        current_word_count = min(total_words, (self._frame_count // 3) + 1)

        if current_word_count < total_words:
            partial_text = " ".join(words[:current_word_count])
            event = TranscriptEvent(
                text=partial_text,
                type=TranscriptType.PARTIAL,
                is_final=False,
                session_id=self._session_id,
                stream_id=self._stream_id,
                utterance_id=f"utt-{self._phrase_index}",
                timestamp=time.perf_counter(),
                capture_timestamp=frame.captured_at,
                confidence=0.92,
            )
            await self._event_queue.put(event)
        else:  # Emit final committed transcript once all words reached
            event = TranscriptEvent(
                text=target_phrase,
                type=TranscriptType.FINAL,
                is_final=True,
                session_id=self._session_id,
                stream_id=self._stream_id,
                utterance_id=f"utt-{self._phrase_index}",
                timestamp=time.perf_counter(),
                capture_timestamp=frame.captured_at,
                confidence=0.98,
            )
            await self._event_queue.put(event)
            self._phrase_index += 1
            self._frame_count = 0

    async def stream_transcripts(self) -> AsyncIterator[TranscriptEvent]:
        """Stream transcript events asynchronously."""
        while True:
            event = await self._event_queue.get()
            if event is None:
                break
            # Discard stale events from previous sessions/streams
            if event.stream_id != self._stream_id:
                continue
            yield event
