"""Simulated audio source fixture for deterministic testing and headless environments."""

import asyncio
import math
import struct
from typing import Any

from src.app.audio.base import AudioSource
from src.app.audio.types import AudioFormat, AudioFrame, AudioLifecycleState
from src.app.logging.logger import get_logger

logger = get_logger("app.audio.simulated")


class SimulatedAudioSource(AudioSource):
    """Generates synthetic PCM audio frames for deterministic testing without physical hardware."""

    def __init__(
        self,
        audio_format: AudioFormat | None = None,
        frequency_hz: float = 440.0,
        generate_tone: bool = False,
        queue_maxsize: int = 50,
    ) -> None:
        super().__init__(audio_format=audio_format)
        self.frequency_hz = frequency_hz
        self.generate_tone = generate_tone
        self.queue_maxsize = queue_maxsize
        self._queue: asyncio.Queue[AudioFrame] = asyncio.Queue(maxsize=queue_maxsize)
        self._task: asyncio.Task[Any] | None = None
        self._sequence_number = 0

    def _generate_chunk_bytes(self) -> bytes:
        """Generate raw 16-bit PCM bytes for a single frame."""
        samples_count = self.format.samples_per_chunk
        if not self.generate_tone:
            # 16-bit PCM silence (zeros)
            return b"\x00" * self.format.bytes_per_chunk

        # Generate a standard 440 Hz test tone
        values = []
        for i in range(samples_count):
            t = (self._sequence_number * samples_count + i) / self.format.sample_rate
            sample_val = int(32767.0 * 0.5 * math.sin(2.0 * math.pi * self.frequency_hz * t))
            sample_val = max(-32768, min(32767, sample_val))
            values.append(sample_val)

        return struct.pack(f"<{len(values)}h", *values)

    async def _generator_loop(self) -> None:
        """Background coroutine producing frames at the configured chunk duration interval."""
        interval = self.format.chunk_duration_ms / 1000.0
        try:
            while self._state == AudioLifecycleState.RUNNING:
                raw_data = self._generate_chunk_bytes()
                frame = AudioFrame.create_now(
                    data=raw_data,
                    sequence_number=self._sequence_number,
                    sample_rate=self.format.sample_rate,
                    channels=self.format.channels,
                    duration_ms=float(self.format.chunk_duration_ms),
                )
                self._sequence_number += 1

                # Bounded queue overflow handling (drop oldest for real-time freshness)
                if self._queue.full():
                    try:
                        self._queue.get_nowait()
                        self._queue.task_done()
                    except asyncio.QueueEmpty:
                        pass

                await self._queue.put(frame)
                await asyncio.sleep(interval)
        except asyncio.CancelledError:
            logger.debug("Simulated audio generator cancelled")

    async def start(self) -> None:
        """Transition to RUNNING state and start generating frames."""
        if self._state == AudioLifecycleState.RUNNING:
            logger.warning("SimulatedAudioSource is already running")
            return

        self._state = AudioLifecycleState.STARTING
        self._sequence_number = 0
        # Clear any stale frames
        while not self._queue.empty():
            try:
                self._queue.get_nowait()
                self._queue.task_done()
            except asyncio.QueueEmpty:
                break

        self._state = AudioLifecycleState.RUNNING
        self._task = asyncio.create_task(self._generator_loop())
        logger.info("SimulatedAudioSource started | format: %s", self.format)

    async def stop(self) -> None:
        """Gracefully transition to STOPPED state and cancel background task."""
        if self._state in (AudioLifecycleState.STOPPED, AudioLifecycleState.STOPPING):
            return

        self._state = AudioLifecycleState.STOPPING
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

        self._state = AudioLifecycleState.STOPPED
        logger.info("SimulatedAudioSource stopped")

    async def read_frame(self, timeout: float | None = None) -> AudioFrame | None:
        """Fetch the next frame from the buffer queue."""
        if self._state != AudioLifecycleState.RUNNING and self._queue.empty():
            return None

        try:
            if timeout is not None:
                return await asyncio.wait_for(self._queue.get(), timeout=timeout)
            return await self._queue.get()
        except TimeoutError:
            return None
