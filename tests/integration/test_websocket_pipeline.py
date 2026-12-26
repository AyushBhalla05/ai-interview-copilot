"""Integration tests for WebSocket streaming pipeline and end-to-end question flow."""

import pytest
from starlette.testclient import TestClient

from src.app.api.websocket import reset_adapter, set_adapter
from src.app.llm.simulated import SimulatedLLMService
from src.app.main import create_app
from src.app.search.orchestrator import SearchAugmentedPipeline
from src.app.search.router import FreshnessRouter
from src.app.search.simulated import SimulatedSearchService
from src.app.session.service import QuestionSessionService
from src.app.streaming.adapter import RealtimePipelineAdapter
from src.app.streaming.manager import ConnectionManager
from src.app.streaming.types import EventType


@pytest.fixture(autouse=True)
def setup_test_adapter():
    """Configure deterministic simulated adapter for integration tests."""
    session_service = QuestionSessionService()
    search_service = SimulatedSearchService()
    llm_service = SimulatedLLMService(chunk_delay_ms=0.0)
    pipeline = SearchAugmentedPipeline(
        router=FreshnessRouter(),
        search_provider=search_service,
        llm_provider=llm_service,
    )
    test_adapter = RealtimePipelineAdapter(
        session_service=session_service,
        pipeline=pipeline,
        connection_manager=ConnectionManager(),
    )
    set_adapter(test_adapter)
    yield
    reset_adapter()


def test_full_websocket_e2e_streaming_static_question() -> None:
    """Test full WebSocket flow for a static CS question (no-search path)."""
    app = create_app()
    client = TestClient(app)

    with client.websocket_connect("/ws") as websocket:
        # 1. Connected handshake
        conn_msg = websocket.receive_json()
        assert conn_msg["type"] == EventType.SESSION_CONNECTED

        # 2. Start Session
        websocket.send_json(
            {
                "action": "START_SESSION",
                "job_role": "Backend Engineer",
            }
        )

        session_started = websocket.receive_json()
        assert session_started["type"] == EventType.SESSION_STARTED
        assert session_started["job_role"] == "Backend Engineer"
        session_id = session_started["session_id"]
        assert session_id is not None

        listening_started = websocket.receive_json()
        assert listening_started["type"] == EventType.LISTENING_STARTED

        # 3. Submit Static CS Question
        websocket.send_json(
            {
                "action": "SUBMIT_QUESTION",
                "session_id": session_id,
                "transcript": "What is polymorphism in Java?",
            }
        )

        # Expect QUESTION_FINAL
        q_final = websocket.receive_json()
        assert q_final["type"] == EventType.QUESTION_FINAL
        assert q_final["transcript"] == "What is polymorphism in Java?"
        question_id = q_final["question_id"]

        # Expect ANSWER_STARTED
        ans_started = websocket.receive_json()
        assert ans_started["type"] == EventType.ANSWER_STARTED
        assert ans_started["question_id"] == question_id

        # Expect streaming ANSWER_CHUNK messages
        chunks: list[str] = []
        is_completed = False

        while not is_completed:
            msg = websocket.receive_json()
            assert msg["type"] != EventType.ERROR, f"Received unexpected error: {msg}"
            if msg["type"] == EventType.ANSWER_CHUNK:
                chunks.append(msg["chunk"])
            elif msg["type"] == EventType.ANSWER_COMPLETED:
                assert msg["question_id"] == question_id
                assert len(msg["full_answer"]) > 0
                is_completed = True

        assert len(chunks) > 0
        full_text = "".join(chunks)
        assert len(full_text) > 0


def test_full_websocket_e2e_streaming_current_question_with_sources() -> None:
    """Test full WebSocket flow for a current question (search-augmented path)."""
    app = create_app()
    client = TestClient(app)

    with client.websocket_connect("/ws") as websocket:
        conn_msg = websocket.receive_json()
        assert conn_msg["type"] == EventType.SESSION_CONNECTED

        # Start session
        websocket.send_json(
            {
                "action": "START_SESSION",
                "job_role": "AI Systems Engineer",
            }
        )
        session_started = websocket.receive_json()
        session_id = session_started["session_id"]
        websocket.receive_json()  # LISTENING_STARTED

        # Submit current question requiring search
        websocket.send_json(
            {
                "action": "SUBMIT_QUESTION",
                "session_id": session_id,
                "transcript": "Who is the current CEO of NVIDIA?",
            }
        )

        q_final = websocket.receive_json()
        assert q_final["type"] == EventType.QUESTION_FINAL

        ans_started = websocket.receive_json()
        assert ans_started["type"] == EventType.ANSWER_STARTED

        saw_sources = False
        is_completed = False

        while not is_completed:
            msg = websocket.receive_json()
            if msg["type"] == EventType.ANSWER_CHUNK:
                if msg.get("source_metadata") and "search_results" in msg["source_metadata"]:
                    saw_sources = True
            elif msg["type"] == EventType.ANSWER_COMPLETED:
                if len(msg.get("sources", [])) > 0:
                    saw_sources = True
                is_completed = True

        assert is_completed is True
        assert saw_sources is True


def test_websocket_session_end() -> None:
    """Test session termination via WebSocket."""
    app = create_app()
    client = TestClient(app)

    with client.websocket_connect("/ws") as websocket:
        websocket.receive_json()  # SESSION_CONNECTED

        websocket.send_json(
            {
                "action": "START_SESSION",
                "job_role": "Frontend Developer",
            }
        )
        session_started = websocket.receive_json()
        session_id = session_started["session_id"]
        websocket.receive_json()  # LISTENING_STARTED

        # End session
        websocket.send_json(
            {
                "action": "END_SESSION",
                "session_id": session_id,
            }
        )

        ended_msg = websocket.receive_json()
        assert ended_msg["type"] == EventType.SESSION_ENDED
        assert ended_msg["session_id"] == session_id


def test_websocket_binary_audio_streaming_pipeline() -> None:
    """Test streaming raw binary PCM audio frames from browser over WebSocket."""
    from src.app.api.websocket import get_adapter

    app = create_app()
    client = TestClient(app)

    with client.websocket_connect("/ws") as websocket:
        websocket.receive_json()  # SESSION_CONNECTED

        # 1. Start Session
        websocket.send_json(
            {
                "action": "START_SESSION",
                "job_role": "Platform Engineer",
            }
        )
        session_started = websocket.receive_json()
        session_id = session_started["session_id"]
        websocket.receive_json()  # LISTENING_STARTED

        adapter = get_adapter()
        audio_source = adapter.get_or_create_audio_source(session_id)
        assert audio_source is not None

        # 2. Send 5 continuous 50ms binary PCM frames (1600 bytes each)
        pcm_frame_bytes = bytes([0x7F, 0x00] * 800)  # 1600 bytes of 16-bit linear PCM
        for _ in range(5):
            websocket.send_bytes(pcm_frame_bytes)

        # 3. Submit question and verify streaming answer
        websocket.send_json(
            {
                "action": "SUBMIT_QUESTION",
                "session_id": session_id,
                "transcript": "Explain concurrency vs parallelism in Go.",
            }
        )

        q_final = websocket.receive_json()
        assert q_final["type"] == EventType.QUESTION_FINAL
        assert "concurrency vs parallelism" in q_final["transcript"]

        ans_started = websocket.receive_json()
        assert ans_started["type"] == EventType.ANSWER_STARTED

        chunks = []
        is_completed = False
        while not is_completed:
            msg = websocket.receive_json()
            if msg["type"] == EventType.ANSWER_CHUNK:
                chunks.append(msg["chunk"])
            elif msg["type"] == EventType.ANSWER_COMPLETED:
                is_completed = True

        assert is_completed is True
        assert len(chunks) > 0
