"""Integration tests for Step 3 (Audio) -> Step 4 (ASR) -> Step 5 (EOU) pipeline."""

import asyncio
import os

import pytest

from src.app.asr.simulated import SimulatedASRService
from src.app.audio.simulated import SimulatedAudioSource
from src.app.audio.types import AudioFormat
from src.app.config.settings import get_settings
from src.app.eou.service import NvidiaTurnDetector
from src.app.eou.types import (
    TurnDetectionStrategy,
    TurnDetectorConfig,
    TurnEvent,
)


@pytest.mark.asyncio
async def test_audio_to_asr_to_eou_full_pipeline() -> None:
    """Test full pipeline from simulated microphone audio to ASR to TurnEvent."""
    phrase = "Can you explain the difference between a process and a thread?"
    # 1. Step 3 Audio Source (16kHz Mono 16-bit PCM, 50ms chunks)
    audio_source = SimulatedAudioSource(
        audio_format=AudioFormat(
            sample_rate=16000,
            channels=1,
            chunk_duration_ms=50,
        ),
        generate_tone=True,
    )

    # 2. Step 4 Streaming ASR
    asr_service = SimulatedASRService(scripted_phrases=[phrase])

    # 3. Step 5 Turn Detector
    eou_detector = NvidiaTurnDetector(
        config=TurnDetectorConfig(
            strategy=TurnDetectionStrategy.ASR_ENDPOINT,
            min_words=2,
        )
    )

    await audio_source.start()
    await asr_service.start()
    await eou_detector.start()

    turns: list[TurnEvent] = []

    async def ingest_frames() -> None:
        async for frame in audio_source:
            await asr_service.push_audio(frame)
            if len(turns) >= 1:
                break

    async def collect_turns() -> None:
        async for transcript_event in asr_service.stream_transcripts():
            turn_event = await eou_detector.process_transcript_event(transcript_event)
            if turn_event is not None:
                turns.append(turn_event)
                break

    consumer_task = asyncio.create_task(collect_turns())
    producer_task = asyncio.create_task(ingest_frames())

    try:
        await asyncio.wait_for(consumer_task, timeout=4.0)
    finally:
        await audio_source.stop()
        await asr_service.stop()
        await eou_detector.stop()
        producer_task.cancel()

    assert len(turns) == 1
    turn = turns[0]
    assert turn.transcript == phrase
    assert turn.is_complete is True
    assert turn.duration > 0.0
    assert turn.latency_to_eou_ms >= 0.0


@pytest.mark.asyncio
async def test_live_nvidia_eou_if_configured() -> None:
    """Live integration test against NVIDIA Cloud APIs if NVIDIA_API_KEY is configured."""
    settings = get_settings()
    api_key = os.getenv("NVIDIA_API_KEY") or settings.nvidia_api_key

    if not api_key:
        pytest.skip("NVIDIA_API_KEY not configured; skipping live cloud EOU test")

    detector = NvidiaTurnDetector(
        config=TurnDetectorConfig(
            strategy=TurnDetectionStrategy(settings.turn_detection_strategy),
        ),
        settings=settings,
    )
    await detector.start()
    assert detector.is_active is True
    await detector.stop()
