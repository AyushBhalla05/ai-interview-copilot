"""Integration tests for audio ingestion into streaming ASR."""

import asyncio
import os

import pytest

from src.app.asr.service import NvidiaStreamingASR
from src.app.asr.simulated import SimulatedASRService
from src.app.asr.types import ASRConfig, TranscriptEvent, TranscriptType
from src.app.audio.simulated import SimulatedAudioSource
from src.app.audio.types import AudioFormat


@pytest.mark.asyncio
async def test_audio_source_to_simulated_asr_pipeline() -> None:
    """Verify seamless frame transport from Step 3 AudioSource into Step 4 ASR."""
    phrase = "What is the difference between SQL and NoSQL?"
    audio_format = AudioFormat(sample_rate=16000, chunk_duration_ms=50)
    audio_source = SimulatedAudioSource(audio_format=audio_format, generate_tone=True)

    asr_config = ASRConfig(sample_rate=16000, channels=1)
    asr_service = SimulatedASRService(config=asr_config, scripted_phrases=[phrase])

    await audio_source.start()
    await asr_service.start()

    received_partials: list[TranscriptEvent] = []
    received_finals: list[TranscriptEvent] = []

    async def ingest_frames() -> None:
        async for frame in audio_source:
            await asr_service.push_audio(frame)
            if len(received_finals) >= 1:
                break

    async def collect_transcripts() -> None:
        async for event in asr_service.stream_transcripts():
            if event.type == TranscriptType.PARTIAL:
                received_partials.append(event)
            elif event.type == TranscriptType.FINAL:
                received_finals.append(event)
                break

    consumer_task = asyncio.create_task(collect_transcripts())
    producer_task = asyncio.create_task(ingest_frames())

    try:
        await asyncio.wait_for(consumer_task, timeout=3.0)
    finally:
        await audio_source.stop()
        await asr_service.stop()
        producer_task.cancel()

    assert len(received_partials) >= 1
    assert len(received_finals) >= 1
    assert received_finals[0].text == phrase
    assert received_finals[0].is_final is True
    assert received_finals[0].latency_from_capture is not None


@pytest.mark.asyncio
async def test_live_nvidia_asr_if_configured() -> None:
    """Run live cloud ASR connection if NVIDIA_API_KEY is available in environment."""
    api_key = os.getenv("NVIDIA_API_KEY")
    if not api_key:
        pytest.skip("NVIDIA_API_KEY not set; skipping live cloud ASR integration test")

    service = NvidiaStreamingASR(config=ASRConfig(api_key=api_key))
    await service.start()
    assert service.is_running
    await service.stop()
    assert not service.is_running
