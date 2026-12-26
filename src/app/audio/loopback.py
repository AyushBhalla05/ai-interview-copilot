"""Windows WASAPI System Audio Loopback capture using pyaudiowpatch (non-blocking callback + silence heartbeat).

Directly captures digital audio rendered to Windows default speakers/headphones,
isolating the remote interviewer's voice from local candidate microphone bleed.
Uses a non-blocking stream_callback plus a silence heartbeat so Turn/EOU 1.0s
pause detection always fires even when Windows pauses loopback packets on silence.
"""

import asyncio
import threading
import time
from collections.abc import Callable

import numpy as np

from src.app.audio.base import AudioSource
from src.app.audio.types import AudioFormat, AudioFrame, AudioLifecycleState
from src.app.logging.logger import get_logger

logger = get_logger("app.audio.loopback")


class WasapiLoopbackAudioSource(AudioSource):
    """Captures continuous realtime audio from Windows default playback device (loopback)."""

    def __init__(
        self,
        audio_format: AudioFormat | None = None,
        on_chunk_callback: Callable[[bytes], None] | None = None,
        queue_maxsize: int = 50,
    ) -> None:
        super().__init__(audio_format=audio_format)
        self.on_chunk_callback = on_chunk_callback
        self.queue_maxsize = queue_maxsize
        self._queue: asyncio.Queue[AudioFrame] = asyncio.Queue(maxsize=queue_maxsize)
        self._sequence_number = 0
        self._running = False
        self._thread: threading.Thread | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._last_packet_time = 0.0
        self._last_rms_log_time = 0.0

    def _emit_pcm_16k(self, pcm_16k_bytes: bytes, sample_count: int) -> None:
        """Dispatch 16kHz 16-bit mono PCM bytes to callback and internal queue."""
        if self.on_chunk_callback:
            try:
                self.on_chunk_callback(pcm_16k_bytes)
            except Exception as cb_err:
                logger.warning("Loopback chunk callback error: %s", cb_err)

        if self._loop and self._loop.is_running():
            frame = AudioFrame.create_now(
                data=pcm_16k_bytes,
                sequence_number=self._sequence_number,
                sample_rate=self.format.sample_rate,
                channels=1,
                duration_ms=float(sample_count / self.format.sample_rate * 1000.0),
            )
            self._sequence_number += 1
            self._loop.call_soon_threadsafe(self._put_frame_nowait, frame)

    def _worker(self) -> None:
        """Background thread managing non-blocking WASAPI loopback stream + silence heartbeat."""
        try:
            import pyaudiowpatch as pyaudio
        except ImportError:
            logger.error("pyaudiowpatch is not installed; loopback capture unavailable")
            self._state = AudioLifecycleState.ERROR
            return

        p = pyaudio.PyAudio()
        stream = None
        try:
            wasapi_info = p.get_host_api_info_by_type(pyaudio.paWASAPI)
            default_speakers = p.get_device_info_by_index(wasapi_info["defaultOutputDevice"])
            loopbacks = [
                d
                for d in p.get_loopback_device_info_generator()
                if default_speakers["name"] in d["name"]
            ]
            loopback_dev = (
                loopbacks[0]
                if loopbacks
                else next(p.get_loopback_device_info_generator(), None)
            )

            if not loopback_dev:
                logger.error("No WASAPI loopback audio device found on system")
                self._state = AudioLifecycleState.ERROR
                return

            device_channels = int(loopback_dev["maxInputChannels"])
            device_sample_rate = int(loopback_dev["defaultSampleRate"])
            chunk_size = int(device_sample_rate * 0.05)  # 50ms chunks
            target_rate = self.format.sample_rate
            silence_samples = int(target_rate * 0.05)
            silence_pcm = bytes(silence_samples * 2)

            logger.info(
                "Opening WASAPI Loopback (callback mode) on '%s' (channels=%d, rate=%d)",
                loopback_dev["name"],
                device_channels,
                device_sample_rate,
            )

            def _audio_callback(in_data, frame_count, time_info, status):
                if not self._running or not in_data:
                    return (None, pyaudio.paComplete if not self._running else pyaudio.paContinue)
                try:
                    samples = np.frombuffer(in_data, dtype=np.int16)
                    if device_channels > 1:
                        samples = samples.reshape(-1, device_channels).mean(axis=1).astype(np.int16)

                    if device_sample_rate != target_rate:
                        step = device_sample_rate / target_rate
                        indices = np.arange(0, len(samples), step).astype(int)
                        indices = indices[indices < len(samples)]
                        resampled = samples[indices]
                    else:
                        resampled = samples

                    now_m = time.monotonic()
                    self._last_packet_time = now_m

                    if now_m - self._last_rms_log_time >= 2.0 and len(resampled):
                        rms = float(np.sqrt(np.mean(resampled.astype(np.float64) ** 2)))
                        if rms > 20.0:
                            logger.info("Loopback hearing speaker audio (RMS=%.1f)", rms)
                            self._last_rms_log_time = now_m

                    self._emit_pcm_16k(resampled.tobytes(), len(resampled))
                except Exception as cb_exc:
                    logger.warning("Loopback callback processing error: %s", cb_exc)
                return (None, pyaudio.paContinue)

            stream = p.open(
                format=pyaudio.paInt16,
                channels=device_channels,
                rate=device_sample_rate,
                input=True,
                input_device_index=loopback_dev["index"],
                frames_per_buffer=chunk_size,
                stream_callback=_audio_callback,
            )

            self._last_packet_time = time.monotonic()
            self._state = AudioLifecycleState.RUNNING
            stream.start_stream()

            # Silence heartbeat loop: Windows stops firing WASAPI loopback callbacks
            # when speaker output goes silent. Feeding 50ms silence ticks keeps EOU
            # pause detection (1.0s) firing reliably right after interviewer stops.
            while self._running:
                time.sleep(0.05)
                if time.monotonic() - self._last_packet_time >= 0.12:
                    self._emit_pcm_16k(silence_pcm, silence_samples)

        except Exception as e:
            logger.error("WASAPI loopback error: %s", e)
            self._state = AudioLifecycleState.ERROR
        finally:
            if stream is not None:
                try:
                    stream.stop_stream()
                    stream.close()
                except Exception:
                    pass
            p.terminate()
            self._state = AudioLifecycleState.STOPPED
            logger.info("WASAPI Loopback capture worker terminated")

    def _put_frame_nowait(self, frame: AudioFrame) -> None:
        """Insert frame into queue, dropping oldest if full to avoid lag."""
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
        """Start loopback capture in background thread."""
        if self._running:
            return
        self._running = True
        self._state = AudioLifecycleState.STARTING
        self._loop = asyncio.get_running_loop()
        self._thread = threading.Thread(
            target=self._worker,
            daemon=True,
            name="wasapi-loopback-worker",
        )
        self._thread.start()
        await asyncio.sleep(0.05)

    async def stop(self) -> None:
        """Stop loopback capture thread and stream."""
        if not self._running:
            return
        self._running = False
        self._state = AudioLifecycleState.STOPPING
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.5)
        self._state = AudioLifecycleState.STOPPED

    async def read_frame(self, timeout: float | None = None) -> AudioFrame | None:
        """Read next frame from queue."""
        if not self.is_running and self._queue.empty():
            return None
        try:
            if timeout is not None:
                return await asyncio.wait_for(self._queue.get(), timeout=timeout)
            return await self._queue.get()
        except TimeoutError:
            return None
