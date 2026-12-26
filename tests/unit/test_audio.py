"""Unit tests for realtime audio foundation."""

import asyncio
from unittest.mock import MagicMock, patch

import pytest

from src.app.audio.device import get_default_input_device, list_input_devices, validate_input_device
from src.app.audio.microphone import MicrophoneAudioSource
from src.app.audio.simulated import SimulatedAudioSource
from src.app.audio.types import (
    AudioDeviceInfo,
    AudioFormat,
    AudioFrame,
    AudioLifecycleState,
)


def test_audio_format_defaults() -> None:
    """Verify AudioFormat default values and calculated byte metrics."""
    fmt = AudioFormat()
    assert fmt.sample_rate == 16000
    assert fmt.channels == 1
    assert fmt.sample_width == 2
    assert fmt.chunk_duration_ms == 50
    assert fmt.encoding == "pcm_s16le"
    # 16000 * 50 / 1000 = 800 samples
    assert fmt.samples_per_chunk == 800
    # 800 samples * 1 channel * 2 bytes = 1600 bytes
    assert fmt.bytes_per_chunk == 1600


def test_audio_frame_creation() -> None:
    """Verify AudioFrame creation and timestamping."""
    data = b"\x00" * 1600
    frame = AudioFrame.create_now(
        data=data,
        sequence_number=1,
        sample_rate=16000,
        channels=1,
        duration_ms=50.0,
    )
    assert frame.byte_length == 1600
    assert frame.sequence_number == 1
    assert frame.sample_rate == 16000
    assert frame.channels == 1
    assert frame.duration_ms == 50.0
    assert frame.captured_at > 0.0


@pytest.mark.asyncio
async def test_simulated_audio_source_lifecycle() -> None:
    """Verify SimulatedAudioSource lifecycle states and frame streaming."""
    source = SimulatedAudioSource(
        audio_format=AudioFormat(chunk_duration_ms=10),
        generate_tone=False,
    )
    assert source.state == AudioLifecycleState.STOPPED
    assert not source.is_running

    await source.start()
    assert source.state == AudioLifecycleState.RUNNING
    assert source.is_running

    # Read frames
    frame1 = await source.read_frame(timeout=1.0)
    assert frame1 is not None
    assert frame1.sequence_number == 0
    assert frame1.byte_length == source.format.bytes_per_chunk

    frame2 = await source.read_frame(timeout=1.0)
    assert frame2 is not None
    assert frame2.sequence_number == 1

    await source.stop()
    assert source.state == AudioLifecycleState.STOPPED
    assert not source.is_running


@pytest.mark.asyncio
async def test_simulated_audio_source_async_iterator() -> None:
    """Verify async iterator (__aiter__) streams frames until stopped."""
    source = SimulatedAudioSource(
        audio_format=AudioFormat(chunk_duration_ms=10),
    )
    await source.start()

    collected_frames: list[AudioFrame] = []
    async for frame in source:
        collected_frames.append(frame)
        if len(collected_frames) >= 3:
            await source.stop()

    assert len(collected_frames) == 3
    assert collected_frames[0].sequence_number == 0
    assert collected_frames[1].sequence_number == 1
    assert collected_frames[2].sequence_number == 2


@pytest.mark.asyncio
async def test_simulated_audio_source_bounded_queue_overflow() -> None:
    """Verify that buffer drops oldest frames on overflow to preserve realtime freshness."""
    source = SimulatedAudioSource(
        audio_format=AudioFormat(chunk_duration_ms=5),
        queue_maxsize=3,
    )
    await source.start()

    # Allow generator to produce multiple frames without reading immediately
    await asyncio.sleep(0.12)
    await source.stop()

    # Read buffered frames; queue size should not exceed queue_maxsize
    frames = []
    while True:
        f = await source.read_frame(timeout=0.01)
        if f is None:
            break
        frames.append(f)

    assert len(frames) <= 3
    # Sequence number should reflect that earlier frames were dropped
    if len(frames) > 0:
        assert frames[-1].sequence_number > len(frames) - 1


def test_device_discovery() -> None:
    """Verify device discovery returns list of AudioDeviceInfo instances."""
    devices = list_input_devices()
    assert isinstance(devices, list)
    for dev in devices:
        assert isinstance(dev, AudioDeviceInfo)
        assert dev.max_input_channels > 0


def test_default_device_query() -> None:
    """Verify get_default_input_device returns None or AudioDeviceInfo."""
    dev = get_default_input_device()
    if dev is not None:
        assert isinstance(dev, AudioDeviceInfo)


def test_validate_input_device() -> None:
    """Verify validate_input_device returns dictionary with valid key."""
    val = validate_input_device(device_index=None, sample_rate=16000, channels=1)
    assert isinstance(val, dict)
    assert "valid" in val
    assert "message" in val


@pytest.mark.asyncio
async def test_microphone_source_error_handling() -> None:
    """Verify MicrophoneAudioSource transitions to ERROR state upon driver error."""
    mic = MicrophoneAudioSource(device_index=99999)  # Non-existent device index
    fake_sd = MagicMock()
    fake_sd.RawInputStream.side_effect = RuntimeError("Device unavailable")
    with patch.dict("sys.modules", {"sounddevice": fake_sd}):
        with pytest.raises(RuntimeError, match="Microphone capture failed"):
            await mic.start()
        assert mic.state == AudioLifecycleState.ERROR


@pytest.mark.asyncio
async def test_microphone_source_mock_stream() -> None:
    """Verify MicrophoneAudioSource normal start, frame handling, and stop via mock stream."""
    mic = MicrophoneAudioSource(
        audio_format=AudioFormat(chunk_duration_ms=10),
        queue_maxsize=10,
    )
    mock_stream = MagicMock()

    fake_sd = MagicMock()
    fake_sd.RawInputStream.return_value = mock_stream
    with patch.dict("sys.modules", {"sounddevice": fake_sd}):
        await mic.start()
        assert mic.state == AudioLifecycleState.RUNNING

        # Simulate PortAudio callback
        fake_audio_data = b"\x01\x00" * 160
        mic._audio_callback(
            indata=fake_audio_data,
            frames=160,
            time_info=None,
            status=None,
        )

        # Allow event loop to process call_soon_threadsafe callback
        await asyncio.sleep(0.01)

        frame = await mic.read_frame(timeout=0.1)
        assert frame is not None
        assert frame.byte_length == len(fake_audio_data)
        assert frame.sequence_number == 0

        await mic.stop()
        assert mic.state == AudioLifecycleState.STOPPED
        mock_stream.stop.assert_called_once()
        mock_stream.close.assert_called_once()


@pytest.mark.asyncio
@pytest.mark.skipif(
    __import__("os").environ.get("RUN_WASAPI_HARDWARE_TESTS") != "1",
    reason="Requires Windows and a working WASAPI loopback device",
)
async def test_wasapi_loopback_audio_source_lifecycle() -> None:
    """Verify WasapiLoopbackAudioSource initialization, start, and stop lifecycle."""
    from src.app.audio.loopback import WasapiLoopbackAudioSource

    received_chunks = []
    source = WasapiLoopbackAudioSource(
        on_chunk_callback=lambda chunk: received_chunks.append(chunk)
    )
    assert source.state == AudioLifecycleState.STOPPED

    await source.start()
    assert source.state in (AudioLifecycleState.STARTING, AudioLifecycleState.RUNNING)

    # Frame read with timeout should not hang
    frame = await source.read_frame(timeout=0.05)
    # Even if no sound is currently playing, read_frame handles timeout safely
    assert frame is None or isinstance(frame, AudioFrame)

    await source.stop()
    assert source.state == AudioLifecycleState.STOPPED

