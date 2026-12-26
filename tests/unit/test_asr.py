"""Unit tests for streaming ASR data models, lifecycle, and services."""

import asyncio
import time

import pytest

from src.app.asr.service import NvidiaStreamingASR
from src.app.asr.simulated import SimulatedASRService
from src.app.asr.types import (
    ASRConfig,
    ASRLifecycleState,
    TranscriptEvent,
    TranscriptType,
)
from src.app.audio.types import AudioFormat, AudioFrame


def test_asr_config_defaults() -> None:
    """Verify default ASR configuration values."""
    config = ASRConfig()
    assert config.sample_rate == 16000
    assert config.channels == 1
    assert config.interim_results is True
    assert config.language_code == "en-US"
    assert config.server == "grpc.nvcf.nvidia.com:443"


def test_transcript_event_creation_and_latency() -> None:
    """Verify TranscriptEvent properties and latency calculation."""
    t0 = time.perf_counter()
    time.sleep(0.005)
    event = TranscriptEvent(
        text="What is polymorphism?",
        type=TranscriptType.PARTIAL,
        is_final=False,
        session_id="sess-123",
        stream_id="stream-456",
        utterance_id="utt-1",
        capture_timestamp=t0,
    )
    assert event.text == "What is polymorphism?"
    assert event.type == TranscriptType.PARTIAL
    assert event.is_final is False
    assert event.latency_from_capture is not None
    assert event.latency_from_capture > 0.0


@pytest.mark.asyncio
async def test_simulated_asr_lifecycle() -> None:
    """Verify simulated ASR lifecycle states."""
    service = SimulatedASRService()
    assert service.state == ASRLifecycleState.DISCONNECTED
    assert not service.is_running

    await service.start()
    assert service.state == ASRLifecycleState.CONNECTED
    assert service.is_running

    await service.stop()
    assert service.state == ASRLifecycleState.STOPPED
    assert not service.is_running


@pytest.mark.asyncio
async def test_simulated_asr_partial_and_final_emission() -> None:
    """Verify partial and final transcript event generation."""
    phrase = "Explain machine learning concepts."
    service = SimulatedASRService(scripted_phrases=[phrase])
    await service.start()

    fmt = AudioFormat(sample_rate=16000, chunk_duration_ms=50)

    # Push frames to trigger partials and finals
    events_received: list[TranscriptEvent] = []

    async def collect() -> None:
        async for event in service.stream_transcripts():
            events_received.append(event)
            if event.is_final:
                break

    task = asyncio.create_task(collect())

    # Feed frames
    for i in range(15):
        frame = AudioFrame.create_now(
            data=b"\x00" * 1600,
            sequence_number=i,
            sample_rate=fmt.sample_rate,
            channels=fmt.channels,
            duration_ms=fmt.chunk_duration_ms,
        )
        await service.push_audio(frame)
        await asyncio.sleep(0.01)

    await asyncio.wait_for(task, timeout=2.0)
    await service.stop()

    assert len(events_received) >= 2
    partials = [e for e in events_received if e.type == TranscriptType.PARTIAL]
    finals = [e for e in events_received if e.type == TranscriptType.FINAL]

    assert len(partials) >= 1
    assert len(finals) >= 1
    assert finals[0].text == phrase
    assert finals[0].is_final is True


@pytest.mark.asyncio
async def test_nvidia_asr_unconfigured_start_error() -> None:
    """Verify NvidiaStreamingASR safely fails start when unconfigured."""
    config = ASRConfig(api_key="")
    service = NvidiaStreamingASR(config=config)
    assert not service.is_configured

    with pytest.raises(RuntimeError, match="NVIDIA_API_KEY is not configured"):
        await service.start()

    assert service.state == ASRLifecycleState.ERROR


@pytest.mark.asyncio
async def test_nvidia_asr_stale_event_discarding() -> None:
    """Verify that events with mismatched stream_ids are dropped."""
    config = ASRConfig(api_key="mock-api-key")
    service = NvidiaStreamingASR(config=config)

    # Mock starting state
    service._state = ASRLifecycleState.CONNECTED

    # Emit an event with current stream_id
    await service.emit_transcript(text="Valid current event", is_final=False)

    # Inject a stale event with an old stream_id directly into the queue
    stale_event = TranscriptEvent(
        text="Stale old event",
        type=TranscriptType.PARTIAL,
        is_final=False,
        session_id=service.session_id,
        stream_id="stale-old-stream-id",
        utterance_id="utt-0",
    )
    await service._event_queue.put(stale_event)

    # Stop signaling None
    await service._event_queue.put(None)

    collected: list[TranscriptEvent] = []
    async for event in service.stream_transcripts():
        collected.append(event)

    assert len(collected) == 1
    assert collected[0].text == "Valid current event"
