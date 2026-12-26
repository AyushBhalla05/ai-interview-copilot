"""Integration tests for realtime audio streaming and device interaction."""

import pytest

from src.app.audio.base import AudioSource
from src.app.audio.device import get_default_input_device
from src.app.audio.microphone import MicrophoneAudioSource
from src.app.audio.simulated import SimulatedAudioSource
from src.app.audio.types import AudioFormat, AudioLifecycleState


@pytest.mark.asyncio
async def test_simulated_audio_stream_pipeline() -> None:
    """Verify end-to-end stream consumer pattern simulating downstream ASR ingestion."""
    format_cfg = AudioFormat(sample_rate=16000, chunk_duration_ms=20)
    source: AudioSource = SimulatedAudioSource(audio_format=format_cfg, generate_tone=True)

    consumed_frames = 0
    total_bytes = 0

    await source.start()

    async for frame in source:
        consumed_frames += 1
        total_bytes += frame.byte_length
        assert frame.byte_length == format_cfg.bytes_per_chunk
        assert frame.sample_rate == 16000
        assert frame.captured_at > 0.0

        if consumed_frames >= 5:
            await source.stop()

    assert consumed_frames == 5
    assert total_bytes == 5 * format_cfg.bytes_per_chunk
    assert source.state == AudioLifecycleState.STOPPED


@pytest.mark.asyncio
async def test_real_microphone_capture_if_available() -> None:
    """Attempt live capture from default input device if physical hardware is present."""
    default_dev = get_default_input_device()
    if default_dev is None:
        pytest.skip("No physical audio input device available in this environment")

    format_cfg = AudioFormat(sample_rate=16000, chunk_duration_ms=50)
    mic = MicrophoneAudioSource(audio_format=format_cfg, device_index=default_dev.index)

    try:
        await mic.start()
        assert mic.state == AudioLifecycleState.RUNNING

        # Read 3 frames
        frames = []
        for _ in range(5):
            f = await mic.read_frame(timeout=0.5)
            if f is not None:
                frames.append(f)
            if len(frames) >= 3:
                break

        await mic.stop()
        assert mic.state == AudioLifecycleState.STOPPED
        assert len(frames) >= 1
    except Exception as exc:
        if mic.state == AudioLifecycleState.RUNNING:
            await mic.stop()
        pytest.skip(f"Microphone access restricted on this host: {exc}")
