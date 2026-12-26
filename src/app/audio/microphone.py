"""Realtime microphone audio capture using sounddevice callback stream."""

import asyncio
from typing import Any

from src.app.audio.base import AudioSource
from src.app.audio.types import AudioFormat, AudioFrame, AudioLifecycleState
from src.app.logging.logger import get_logger

logger = get_logger("app.audio.microphone")


class MicrophoneAudioSource(AudioSource):
    """Captures continuous realtime audio from a physical input microphone.

    Streams raw 16-bit PCM chunks asynchronously with bounded buffering.
    """

    def __init__(
        self,
        audio_format: AudioFormat | None = None,
        device_index: int | None = None,
        queue_maxsize: int = 50,
    ) -> None:
        super().__init__(audio_format=audio_format)
        self.device_index = device_index
        self.queue_maxsize = queue_maxsize
        self._queue: asyncio.Queue[AudioFrame] = asyncio.Queue(maxsize=queue_maxsize)
        self._stream: Any = None
        self._sequence_number = 0
        self._loop: asyncio.AbstractEventLoop | None = None

    def _put_frame_nowait(self, frame: AudioFrame) -> None:
        """Insert frame into queue, dropping the oldest frame if full to prevent latency buildup."""
        if self._state != AudioLifecycleState.RUNNING:
            return

        if self._queue.full():
            try:
                self._queue.get_nowait()
                self._queue.task_done()
                logger.debug("Audio buffer full; dropped oldest frame for realtime freshness")
            except (asyncio.QueueEmpty, ValueError):
                pass

        try:
            self._queue.put_nowait(frame)
        except (asyncio.QueueFull, ValueError):
            pass

    def _audio_callback(
        self,
        indata: bytes | memoryview,
        frames: int,
        time_info: Any,
        status: Any,
    ) -> None:
        """Non-blocking PortAudio callback invoked on audio driver thread."""
        if status:
            logger.debug("Sounddevice input stream status: %s", status)

        if self._state != AudioLifecycleState.RUNNING or not self._loop:
            return

        raw_bytes = bytes(indata)
        frame = AudioFrame.create_now(
            data=raw_bytes,
            sequence_number=self._sequence_number,
            sample_rate=self.format.sample_rate,
            channels=self.format.channels,
            duration_ms=float(self.format.chunk_duration_ms),
        )
        self._sequence_number += 1

        if self._loop.is_running():
            self._loop.call_soon_threadsafe(self._put_frame_nowait, frame)

    async def start(self) -> None:
        """Initialize microphone stream and begin non-blocking capture."""
        if self._state == AudioLifecycleState.RUNNING:
            logger.warning("MicrophoneAudioSource is already running")
            return

        self._state = AudioLifecycleState.STARTING
        self._sequence_number = 0
        self._loop = asyncio.get_running_loop()

        # Clear existing queue
        while not self._queue.empty():
            try:
                self._queue.get_nowait()
                self._queue.task_done()
            except (asyncio.QueueEmpty, ValueError):
                break

        try:
            import sounddevice as sd

            self._stream = sd.RawInputStream(
                samplerate=self.format.sample_rate,
                blocksize=self.format.samples_per_chunk,
                device=self.device_index,
                channels=self.format.channels,
                dtype="int16",
                callback=self._audio_callback,
            )
            self._stream.start()
            self._state = AudioLifecycleState.RUNNING
            logger.info(
                "MicrophoneAudioSource started | device: %s | format: %s",
                self.device_index if self.device_index is not None else "default",
                self.format,
            )
        except Exception as exc:
            self._state = AudioLifecycleState.ERROR
            logger.error("Failed to start MicrophoneAudioSource: %s", exc)
            if self._stream:
                try:
                    self._stream.close()
                except Exception:
                    pass
                self._stream = None
            raise RuntimeError(f"Microphone capture failed to start: {exc}") from exc

    async def stop(self) -> None:
        """Gracefully stop and close the microphone input stream."""
        if self._state in (AudioLifecycleState.STOPPED, AudioLifecycleState.STOPPING):
            return

        self._state = AudioLifecycleState.STOPPING
        if self._stream:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception as exc:
                logger.warning("Error closing audio stream: %s", exc)
            finally:
                self._stream = None

        self._state = AudioLifecycleState.STOPPED
        logger.info("MicrophoneAudioSource stopped")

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
