"""Unit tests for NVIDIA End-of-Utterance (EOU) and Turn Detection."""

import time

import pytest

from src.app.asr.types import TranscriptEvent, TranscriptType
from src.app.eou.service import NvidiaTurnDetector
from src.app.eou.simulated import SimulatedTurnDetector
from src.app.eou.types import (
    EOUConfig,
    TurnDetectionStrategy,
    TurnDetectorConfig,
    TurnEvent,
    TurnLifecycleState,
)


def test_eou_config_defaults() -> None:
    """Test TurnDetectorConfig defaults."""
    config = TurnDetectorConfig()
    assert config.strategy == TurnDetectionStrategy.SPEECH_TIMEOUT
    assert config.user_speech_timeout == 0.6
    assert config.server == "grpc.nvcf.nvidia.com:443"
    assert config.min_words == 2
    assert config.min_char_length == 3


def test_turn_event_creation_and_latency() -> None:
    """Test TurnEvent properties and latency calculation."""
    t_start = time.perf_counter()
    t_eou = t_start + 0.150  # 150ms after start

    event = TurnEvent(
        transcript="What is concurrency?",
        session_id="session-1",
        stream_id="stream-1",
        utterance_id="utterance-1",
        start_timestamp=t_start,
        eou_timestamp=t_eou,
        duration=0.150,
        confidence=0.98,
        is_complete=True,
    )

    assert event.transcript == "What is concurrency?"
    assert event.is_complete is True
    assert event.confidence == 0.98
    assert 140.0 <= event.latency_to_eou_ms <= 160.0
    assert event.emission_latency_ms >= 0.0


@pytest.mark.asyncio
async def test_turn_detector_lifecycle() -> None:
    """Test NvidiaTurnDetector start, stop, and active state transitions."""
    detector = NvidiaTurnDetector()
    assert detector.state == TurnLifecycleState.IDLE
    assert detector.is_active is False

    await detector.start()
    assert detector.is_active is True
    assert detector.state == TurnLifecycleState.IDLE

    await detector.stop()
    assert detector.is_active is False
    assert detector.state == TurnLifecycleState.IDLE


@pytest.mark.asyncio
async def test_turn_detector_normal_flow() -> None:
    """Test progressive partial updates followed by final turn completion."""
    detector = NvidiaTurnDetector()
    await detector.start()

    t0 = time.perf_counter()

    # 1. First partial
    p1 = TranscriptEvent(
        text="What",
        type=TranscriptType.PARTIAL,
        is_final=False,
        session_id="s1",
        stream_id="str1",
        utterance_id="u1",
        timestamp=t0,
    )
    turn1 = await detector.process_transcript_event(p1)
    assert turn1 is None
    assert detector.state == TurnLifecycleState.TRANSCRIPT_UPDATING

    # 2. Second partial
    p2 = TranscriptEvent(
        text="What is polymorphism",
        type=TranscriptType.PARTIAL,
        is_final=False,
        session_id="s1",
        stream_id="str1",
        utterance_id="u1",
        timestamp=t0 + 0.05,
    )
    turn2 = await detector.process_transcript_event(p2)
    assert turn2 is None

    # 3. Final transcript
    f1 = TranscriptEvent(
        text="What is polymorphism in Python?",
        type=TranscriptType.FINAL,
        is_final=True,
        session_id="s1",
        stream_id="str1",
        utterance_id="u1",
        timestamp=t0 + 0.10,
    )
    turn3 = await detector.process_transcript_event(f1)

    assert turn3 is not None
    assert turn3.transcript == "What is polymorphism in Python?"
    assert turn3.utterance_id == "u1"
    assert turn3.is_complete is True
    assert turn3.session_id == "s1"
    assert turn3.stream_id == "str1"

    await detector.stop()


@pytest.mark.asyncio
async def test_turn_detector_duplicate_eou_protection() -> None:
    """Test that multiple EOU/final events for the same utterance emit exactly one TurnEvent."""
    detector = NvidiaTurnDetector()
    await detector.start()

    t0 = time.perf_counter()
    event = TranscriptEvent(
        text="Explain dependency injection in software engineering.",
        type=TranscriptType.FINAL,
        is_final=True,
        session_id="s1",
        stream_id="str1",
        utterance_id="u1",
        timestamp=t0,
    )

    turn1 = await detector.process_transcript_event(event)
    assert turn1 is not None

    # Second arrival of final/EOU event for the same utterance
    turn2 = await detector.process_transcript_event(event)
    assert turn2 is None

    # Third duplicate arrival
    turn3 = await detector.process_transcript_event(event)
    assert turn3 is None

    await detector.stop()


@pytest.mark.asyncio
async def test_turn_detector_stale_stream_protection() -> None:
    """Test that delayed events from superseded stream IDs are discarded."""
    detector = NvidiaTurnDetector()
    await detector.start()

    # Active stream initialized
    detector._current_stream_id = "stream-active"

    # Event from older stream arrives
    stale_event = TranscriptEvent(
        text="Old question from past connection.",
        type=TranscriptType.FINAL,
        is_final=True,
        session_id="s1",
        stream_id="stream-stale-old",
        utterance_id="u-old",
        timestamp=time.perf_counter(),
    )

    turn = await detector.process_transcript_event(stale_event)
    assert turn is None

    await detector.stop()


@pytest.mark.asyncio
async def test_turn_detector_interruption_barge_in() -> None:
    """Test that new speech with a new utterance ID cleanly interrupts uncommitted buffer."""
    detector = NvidiaTurnDetector()
    await detector.start()

    t0 = time.perf_counter()

    # Partial from first utterance
    p1 = TranscriptEvent(
        text="First question started",
        type=TranscriptType.PARTIAL,
        is_final=False,
        session_id="s1",
        stream_id="str1",
        utterance_id="u1",
        timestamp=t0,
    )
    await detector.process_transcript_event(p1)
    assert detector._current_transcript == "First question started"

    # New utterance arrives before u1 is committed (interruption/barge-in)
    p2 = TranscriptEvent(
        text="Actually wait what is Docker?",
        type=TranscriptType.FINAL,
        is_final=True,
        session_id="s1",
        stream_id="str1",
        utterance_id="u2",
        timestamp=t0 + 0.10,
    )
    turn = await detector.process_transcript_event(p2)

    assert turn is not None
    assert turn.utterance_id == "u2"
    assert turn.transcript == "Actually wait what is Docker?"

    await detector.stop()


@pytest.mark.asyncio
async def test_turn_detector_empty_noise_filtering() -> None:
    """Test that empty strings, pure whitespace, or single-word noise do not emit TurnEvents."""
    detector = NvidiaTurnDetector(config=EOUConfig(min_words=2))
    await detector.start()

    # 1. Pure whitespace
    e1 = TranscriptEvent(
        text="   ",
        type=TranscriptType.FINAL,
        is_final=True,
        session_id="s1",
        stream_id="str1",
        utterance_id="u1",
        timestamp=time.perf_counter(),
    )
    assert await detector.process_transcript_event(e1) is None

    # 2. Single token noise (e.g. "uh")
    e2 = TranscriptEvent(
        text="uh",
        type=TranscriptType.FINAL,
        is_final=True,
        session_id="s1",
        stream_id="str1",
        utterance_id="u2",
        timestamp=time.perf_counter(),
    )
    assert await detector.process_transcript_event(e2) is None

    await detector.stop()


@pytest.mark.asyncio
async def test_turn_detector_partial_buffering_until_final() -> None:
    """Test that partials update buffer without emitting until final endpoint arrival."""
    detector = NvidiaTurnDetector(
        config=TurnDetectorConfig(strategy=TurnDetectionStrategy.ASR_ENDPOINT)
    )
    await detector.start()

    # Incomplete partial
    e1 = TranscriptEvent(
        text="What is a thread and",
        type=TranscriptType.PARTIAL,
        is_final=False,
        session_id="s1",
        stream_id="str1",
        utterance_id="u1",
        timestamp=time.perf_counter(),
    )
    turn1 = await detector.process_transcript_event(e1)
    assert turn1 is None

    # Completed final sentence
    e2 = TranscriptEvent(
        text="What is a thread and what is a process?",
        type=TranscriptType.FINAL,
        is_final=True,
        session_id="s1",
        stream_id="str1",
        utterance_id="u1",
        timestamp=time.perf_counter(),
    )
    turn2 = await detector.process_transcript_event(e2)
    assert turn2 is not None
    assert turn2.transcript == "What is a thread and what is a process?"

    await detector.stop()


@pytest.mark.asyncio
async def test_simulated_turn_detector() -> None:
    """Test SimulatedTurnDetector streaming."""
    detector = SimulatedTurnDetector()
    await detector.start()

    event = TranscriptEvent(
        text="Tell me about yourself.",
        type=TranscriptType.FINAL,
        is_final=True,
        session_id="s1",
        stream_id="str1",
        utterance_id="u1",
        timestamp=time.perf_counter(),
    )

    turn = await detector.process_transcript_event(event)
    assert turn is not None
    assert turn.transcript == "Tell me about yourself."
    assert turn.source == "simulated_eou"

    await detector.stop()
