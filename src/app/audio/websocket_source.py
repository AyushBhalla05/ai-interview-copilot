"""Realtime audio source capturing PCM audio frames streamed over WebSocket from browser clients."""

from __future__ import annotations

import asyncio

from src.app.audio.base import AudioSource
from src.app.audio.types import AudioFormat, AudioFrame, AudioLifecycleState
from src.app.logging.logger import get_logger

logger = get_logger("app.audio.websocket")


class WebSocketAudioSource(AudioSource):
    """AudioSource implementation fed by binary PCM chunks received from a client WebSocket connection."""

    def __init__(
        self,
        audio_format: AudioFormat | None = None,
        queue_maxsize: int = 50,
    ) -> None:
        super().__init__(audio_format=audio_format)
        self.queue_maxsize = queue_maxsize
        self._queue: asyncio.Queue[AudioFrame] = asyncio.Queue(maxsize=queue_maxsize)
        self._sequence_number = 0

    def push_raw_bytes(self, raw_bytes: bytes) -> None:
        """Push raw binary PCM frame (16kHz 16-bit Mono PCM) received from WebSocket into queue."""
        if self._state != AudioLifecycleState.RUNNING:
            return

        frame = AudioFrame.create_now(
            data=raw_bytes,
            sequence_number=self._sequence_number,
            sample_rate=self.format.sample_rate,
            channels=self.format.channels,
            duration_ms=float(self.format.chunk_duration_ms),
        )
        self._sequence_number += 1

        if self._queue.full():
            try:
                self._queue.get_nowait()
                self._queue.task_done()
            except (asyncio.QueueEmpty, ValueError):
                pass

        try:
            self._queue.put_nowait(frame)
        except (asyncio.QueueFull, ValueError):
            pass

    async def start(self) -> None:
        """Mark audio source as running."""
        self._state = AudioLifecycleState.RUNNING
        self._sequence_number = 0
        logger.info("WebSocketAudioSource started | format: %s", self.format)

    async def stop(self) -> None:
        """Mark audio source as stopped."""
        self._state = AudioLifecycleState.STOPPED
        logger.info("WebSocketAudioSource stopped")

    async def read_frame(self, timeout: float | None = None) -> AudioFrame | None:
        """Read the next captured frame from the buffer."""
        if self._state != AudioLifecycleState.RUNNING and self._queue.empty():
            return None

        try:
            if timeout is not None:
                return await asyncio.wait_for(self._queue.get(), timeout=timeout)
            return await self._queue.get()
        except TimeoutError:
            return None
