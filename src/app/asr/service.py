"""NVIDIA Streaming ASR implementation using Pipecat / NVIDIA Riva Nemotron STT."""

import asyncio
import time
import uuid
from collections.abc import AsyncIterator
from typing import Any

from src.app.asr.base import StreamingASRService
from src.app.asr.types import ASRConfig, ASRLifecycleState, TranscriptEvent, TranscriptType
from src.app.audio.types import AudioFrame
from src.app.config.settings import get_settings
from src.app.logging.logger import get_logger

logger = get_logger("asr.nvidia")


class NvidiaStreamingASR(StreamingASRService):
    """Realtime streaming Speech-to-Text client for NVIDIA Nemotron/Riva ASR."""

    def __init__(self, config: ASRConfig | None = None) -> None:
        settings = get_settings()
        self._config = config or ASRConfig(
            api_key=settings.nvidia_api_key,
            model=settings.nvidia_asr_model,
            sample_rate=settings.audio_sample_rate,
            channels=settings.audio_channels,
        )
        self._state = ASRLifecycleState.DISCONNECTED
        self._session_id: str = str(uuid.uuid4())
        self._stream_id: str = str(uuid.uuid4())
        self._utterance_counter: int = 0
        self._event_queue: asyncio.Queue[TranscriptEvent | None] = asyncio.Queue()
        self._lock = asyncio.Lock()
        self._pipecat_stt: Any = None
        self._pipecat_available: bool = False
        self._check_pipecat_availability()

    def _check_pipecat_availability(self) -> None:
        """Check if pipecat-ai NVIDIA STT service is available in the environment."""
        try:
            from pipecat.services.nvidia.stt import NvidiaSTTService  # noqa: F401

            self._pipecat_available = True
            logger.debug("Pipecat NvidiaSTTService found in runtime")
        except ImportError:
            self._pipecat_available = False
            logger.debug("Pipecat NvidiaSTTService not available")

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

    @property
    def is_configured(self) -> bool:
        """Whether valid NVIDIA credentials and endpoints are configured."""
        return bool(self._config.api_key and self._config.api_key.strip())

    async def start(self) -> None:
        """Connect to NVIDIA Streaming ASR service and initialize session."""
        async with self._lock:
            if self.is_running:
                logger.warning("NVIDIA ASR start called while already active")
                return

            if not self.is_configured:
                self._state = ASRLifecycleState.ERROR
                msg = "NVIDIA_API_KEY is not configured. Streaming ASR requires valid credentials."
                logger.error("NVIDIA ASR start failed: not configured")
                raise RuntimeError(msg)

            self._state = ASRLifecycleState.CONNECTING
            self._session_id = str(uuid.uuid4())
            self._stream_id = str(uuid.uuid4())
            self._utterance_counter += 1

            logger.info(
                "Connecting to NVIDIA Streaming ASR",
                extra={
                    "session_id": self._session_id,
                    "stream_id": self._stream_id,
                    "model": self._config.model,
                    "server": self._config.server,
                },
            )

            try:
                # Initialize Pipecat NVIDIA STT service if installed
                if self._pipecat_available:
                    from pipecat.services.nvidia.stt import NvidiaSTTService

                    model_func_map = {
                        "function_id": self._config.function_id,
                        "model_name": self._config.model,
                    }
                    self._pipecat_stt = NvidiaSTTService(
                        api_key=self._config.api_key,
                        server=self._config.server or "grpc.nvcf.nvidia.com:443",
                        model_function_map=model_func_map,
                        sample_rate=self._config.sample_rate,
                        audio_channel_count=self._config.channels,
                    )
                self._state = ASRLifecycleState.CONNECTED
                logger.info(
                    "NVIDIA Streaming ASR connected successfully",
                    extra={"session_id": self._session_id},
                )
            except Exception as e:
                self._state = ASRLifecycleState.ERROR
                logger.error("Failed to connect to NVIDIA Streaming ASR: %s", e)
                raise

    async def stop(self) -> None:
        """Stop streaming and release ASR resources."""
        async with self._lock:
            if self._state == ASRLifecycleState.STOPPED:
                return
            self._state = ASRLifecycleState.STOPPING
            await self._event_queue.put(None)
            self._pipecat_stt = None
            self._state = ASRLifecycleState.STOPPED
            logger.info("NVIDIA Streaming ASR stopped", extra={"session_id": self._session_id})

    async def push_audio(self, frame: AudioFrame) -> None:
        """Push a Step 3 AudioFrame into the streaming ASR pipeline."""
        if not self.is_running:
            return

        self._state = ASRLifecycleState.STREAMING
        # Forward frame to STT processor if connected
        if self._pipecat_stt is not None:
            try:
                # In Pipecat, raw audio frames are passed as InputAudioRawFrame
                from pipecat.frames.frames import InputAudioRawFrame

                audio_frame = InputAudioRawFrame(
                    audio=frame.data,
                    sample_rate=frame.sample_rate,
                    num_channels=frame.channels,
                )
                await self._pipecat_stt.process_frame(audio_frame)
            except Exception as e:
                logger.error("Error processing audio frame in NVIDIA ASR: %s", e)

    async def emit_transcript(
        self,
        text: str,
        is_final: bool,
        confidence: float | None = None,
        capture_timestamp: float | None = None,
    ) -> None:
        """Emit a partial or final transcript event into the application stream."""
        event_type = TranscriptType.FINAL if is_final else TranscriptType.PARTIAL
        event = TranscriptEvent(
            text=text,
            type=event_type,
            is_final=is_final,
            session_id=self._session_id,
            stream_id=self._stream_id,
            utterance_id=f"utt-{self._utterance_counter}",
            timestamp=time.perf_counter(),
            confidence=confidence,
            capture_timestamp=capture_timestamp,
        )
        await self._event_queue.put(event)

    async def stream_transcripts(self) -> AsyncIterator[TranscriptEvent]:
        """Asynchronously stream transcript events, dropping any stale stream events."""
        while True:
            event = await self._event_queue.get()
            if event is None:
                break
            # Discard stale stream events
            if event.stream_id != self._stream_id:
                logger.debug("Discarding stale ASR event from previous stream: %s", event.stream_id)
                continue
            yield event
