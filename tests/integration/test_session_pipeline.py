"""Integration tests for Step 3 (Audio) -> Step 4 (ASR) -> Step 5 (EOU) -> Step 6 (Session) pipeline."""

import asyncio

import pytest

from src.app.asr.simulated import SimulatedASRService
from src.app.audio.simulated import SimulatedAudioSource
from src.app.audio.types import AudioFormat
from src.app.eou.service import NvidiaTurnDetector
from src.app.eou.types import TurnDetectionStrategy, TurnDetectorConfig
from src.app.question.types import QuestionEvent
from src.app.session.service import QuestionSessionService


@pytest.mark.asyncio
async def test_full_audio_to_question_session_pipeline() -> None:
    """Test complete pipeline from audio frames to committed QuestionEvent in active session."""
    phrase = "How does virtual memory work in modern operating systems?"
    session_id = "session-integ-1"

    # 1. Step 6 Session Service
    session_service = QuestionSessionService()
    session = session_service.create_session(
        session_id=session_id, job_role="Systems Software Engineer"
    )

    # 2. Step 3 Audio Source
    audio_source = SimulatedAudioSource(
        audio_format=AudioFormat(
            sample_rate=16000,
            channels=1,
            chunk_duration_ms=50,
        ),
        generate_tone=True,
    )

    # 3. Step 4 Streaming ASR (passing session_id context)
    asr_service = SimulatedASRService(scripted_phrases=[phrase])
    asr_service._session_id = session_id  # Align simulated session ID

    # 4. Step 5 Turn Detector
    turn_detector = NvidiaTurnDetector(
        config=TurnDetectorConfig(strategy=TurnDetectionStrategy.ASR_ENDPOINT, min_words=2)
    )

    await audio_source.start()
    await asr_service.start()
    await turn_detector.start()

    questions: list[QuestionEvent] = []

    async def ingest_frames() -> None:
        async for frame in audio_source:
            await asr_service.push_audio(frame)
            if len(questions) >= 1:
                break

    async def collect_questions() -> None:
        async for transcript_event in asr_service.stream_transcripts():
            # Align session_id on simulated events to active session
            transcript_event_aligned = type(transcript_event)(
                text=transcript_event.text,
                type=transcript_event.type,
                is_final=transcript_event.is_final,
                session_id=session_id,
                stream_id=transcript_event.stream_id,
                utterance_id=transcript_event.utterance_id,
                timestamp=transcript_event.timestamp,
                confidence=transcript_event.confidence,
            )
            turn_event = await turn_detector.process_transcript_event(transcript_event_aligned)
            if turn_event is not None:
                question_event = session_service.process_turn_event(turn_event)
                if question_event is not None:
                    questions.append(question_event)
                    break

    consumer_task = asyncio.create_task(collect_questions())
    producer_task = asyncio.create_task(ingest_frames())

    try:
        await asyncio.wait_for(consumer_task, timeout=4.0)
    finally:
        await audio_source.stop()
        await asr_service.stop()
        await turn_detector.stop()
        producer_task.cancel()

    assert len(questions) == 1
    q = questions[0]
    assert q.session_id == session_id
    assert q.transcript == phrase
    assert q.sequence_number == 1
    assert q.job_role == "Systems Software Engineer"
    assert session.question_count == 1
    assert session.current_question_id == q.question_id
