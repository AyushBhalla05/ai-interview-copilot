"""Integration tests for Step 3 (Audio) -> Step 4 (ASR) -> Step 5 (EOU) -> Step 6 (Session) -> Step 7 (LLM) pipeline."""

import asyncio

import pytest

from src.app.asr.simulated import SimulatedASRService
from src.app.audio.simulated import SimulatedAudioSource
from src.app.audio.types import AudioFormat
from src.app.config.settings import get_settings
from src.app.eou.service import NvidiaTurnDetector
from src.app.eou.types import TurnDetectionStrategy, TurnDetectorConfig
from src.app.llm.service import NvidiaLLMService
from src.app.llm.simulated import SimulatedLLMService
from src.app.llm.types import AnswerChunkEvent, LLMProviderError, LLMTimeoutError
from src.app.question.types import QuestionEvent
from src.app.session.service import QuestionSessionService


@pytest.mark.asyncio
async def test_full_audio_to_llm_streaming_pipeline() -> None:
    """Validate full end-to-end pipeline from audio frames to streaming LLM answer chunks."""
    session_id = "test-pipe-sess-7"

    # 1. Step 3 Audio Source
    audio_source = SimulatedAudioSource(
        audio_format=AudioFormat(
            sample_rate=16000,
            channels=1,
            chunk_duration_ms=50,
        ),
        generate_tone=True,
    )

    # 2. Step 4 Simulated ASR Service
    asr_service = SimulatedASRService(
        scripted_phrases=["What is the difference between TCP and UDP?"]
    )
    asr_service._session_id = session_id

    # 3. Step 5 Turn Detector
    turn_config = TurnDetectorConfig(
        strategy=TurnDetectionStrategy.ASR_ENDPOINT,
        min_words=2,
    )
    turn_detector = NvidiaTurnDetector(config=turn_config)

    # 4. Step 6 Session & Question Service
    session_service = QuestionSessionService()
    session_service.create_session(
        session_id=session_id,
        job_role="Senior Network Systems Engineer",
        auto_start=True,
    )

    # 5. Step 7 Simulated LLM Service
    llm_service = SimulatedLLMService(chunk_delay_ms=2.0)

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
            aligned_event = type(transcript_event)(
                text=transcript_event.text,
                type=transcript_event.type,
                is_final=transcript_event.is_final,
                session_id=session_id,
                stream_id=transcript_event.stream_id,
                utterance_id=transcript_event.utterance_id,
                timestamp=transcript_event.timestamp,
                confidence=transcript_event.confidence,
            )
            turn_event = await turn_detector.process_transcript_event(aligned_event)
            if turn_event is not None:
                q_event = session_service.process_turn_event(turn_event)
                if q_event is not None:
                    questions.append(q_event)
                    break

    consumer_task = asyncio.create_task(collect_questions())
    producer_task = asyncio.create_task(ingest_frames())

    await asyncio.wait_for(consumer_task, timeout=5.0)
    producer_task.cancel()
    await audio_source.stop()
    await asr_service.stop()
    await turn_detector.stop()

    assert len(questions) == 1
    question_event = questions[0]
    assert question_event is not None
    assert question_event.session_id == session_id
    assert question_event.question_id == "q_test-pip_1"
    assert "TCP and UDP" in question_event.transcript
    assert question_event.job_role == "Senior Network Systems Engineer"

    # Execute QuestionEvent -> LLM Stream -> AnswerChunkEvents
    answer_chunks: list[AnswerChunkEvent] = []
    async for chunk in llm_service.generate_stream(question_event):
        answer_chunks.append(chunk)

    assert len(answer_chunks) > 0
    assert answer_chunks[0].sequence_number == 1
    assert answer_chunks[0].time_to_first_token_ms is not None
    assert answer_chunks[-1].is_final is True
    assert answer_chunks[-1].finish_reason == "stop"
    assert answer_chunks[-1].total_generation_time_ms is not None

    full_response_text = "".join(c.delta for c in answer_chunks)
    assert "TCP" in full_response_text or "interview" in full_response_text


@pytest.mark.asyncio
async def test_live_nvidia_llm_if_configured() -> None:
    """Optional live smoke test running against NVIDIA NIM if NVIDIA_API_KEY is present."""
    settings = get_settings()
    if not settings.nvidia_api_key:
        pytest.skip("NVIDIA_API_KEY not configured. Skipping live NIM LLM smoke test.")

    service = NvidiaLLMService()
    q = QuestionEvent(
        session_id="test-live-sess",
        question_id="q_live_smoke",
        utterance_id="utt-smoke-1",
        stream_id="stream-smoke",
        transcript="Explain hash tables in one concise sentence.",
        timestamp=0.0,
        sequence_number=1,
    )

    chunks = []
    try:
        async for chunk in service.generate_stream(q):
            chunks.append(chunk)
    except (LLMTimeoutError, LLMProviderError) as e:
        pytest.skip(f"Live NVIDIA LLM temporarily timed out / unavailable: {e}")
    except Exception as e:
        pytest.fail(f"Live NVIDIA LLM inference failed: {e}")

    assert len(chunks) > 0
    assert chunks[0].time_to_first_token_ms is not None
    assert chunks[-1].is_final is True
