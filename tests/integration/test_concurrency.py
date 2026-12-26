"""Integration tests verifying multi-session concurrency, event isolation, and non-interference."""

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
def setup_concurrent_adapter():
    """Configure shared deterministic adapter for concurrency tests."""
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


def test_concurrent_sessions_event_isolation():
    """Verify two simultaneous WebSocket clients maintain complete event isolation.

    Session A: 'What is polymorphism in Java?' (Static CS question)
    Session B: 'Who is the current CEO of NVIDIA?' (Current temporal question)
    """
    app = create_app()
    client = TestClient(app)

    with client.websocket_connect("/ws") as ws_a:
        msg_a1 = ws_a.receive_json()
        assert msg_a1["type"] == EventType.SESSION_CONNECTED

        # Start Session A
        ws_a.send_json({"action": "START_SESSION", "job_role": "Java Developer"})
        session_a_start = ws_a.receive_json()
        assert session_a_start["type"] == EventType.SESSION_STARTED
        session_a_id = session_a_start["session_id"]
        ws_a.receive_json()  # LISTENING_STARTED

        with client.websocket_connect("/ws") as ws_b:
            msg_b1 = ws_b.receive_json()
            assert msg_b1["type"] == EventType.SESSION_CONNECTED

            # Start Session B
            ws_b.send_json({"action": "START_SESSION", "job_role": "AI Engineer"})
            session_b_start = ws_b.receive_json()
            assert session_b_start["type"] == EventType.SESSION_STARTED
            session_b_id = session_b_start["session_id"]
            ws_b.receive_json()  # LISTENING_STARTED

            assert session_a_id != session_b_id

            # 4. Submit questions to Session A
            ws_a.send_json(
                {
                    "action": "SUBMIT_QUESTION",
                    "session_id": session_a_id,
                    "transcript": "What is polymorphism in Java?",
                }
            )

            q_final_a = ws_a.receive_json()
            assert q_final_a["type"] == EventType.QUESTION_FINAL
            assert q_final_a["session_id"] == session_a_id
            assert "polymorphism" in q_final_a["transcript"]
            q_a_id = q_final_a["question_id"]

            ans_start_a = ws_a.receive_json()
            assert ans_start_a["type"] == EventType.ANSWER_STARTED
            assert ans_start_a["question_id"] == q_a_id

            chunks_a = []
            completed_a = False
            while not completed_a:
                msg_a = ws_a.receive_json()
                if msg_a["type"] == EventType.ANSWER_CHUNK:
                    assert msg_a["question_id"] == q_a_id
                    chunks_a.append(msg_a["chunk"])
                elif msg_a["type"] == EventType.ANSWER_COMPLETED:
                    assert msg_a["question_id"] == q_a_id
                    completed_a = True

            assert len(chunks_a) > 0

            # 5. Submit question to Session B
            ws_b.send_json(
                {
                    "action": "SUBMIT_QUESTION",
                    "session_id": session_b_id,
                    "transcript": "Who is the current CEO of NVIDIA?",
                }
            )

            q_final_b = ws_b.receive_json()
            assert q_final_b["type"] == EventType.QUESTION_FINAL
            assert q_final_b["session_id"] == session_b_id
            assert "CEO of NVIDIA" in q_final_b["transcript"]
            q_b_id = q_final_b["question_id"]

            ans_start_b = ws_b.receive_json()
            assert ans_start_b["type"] == EventType.ANSWER_STARTED
            assert ans_start_b["question_id"] == q_b_id

            chunks_b = []
            completed_b = False
            while not completed_b:
                msg_b = ws_b.receive_json()
                if msg_b["type"] == EventType.ANSWER_CHUNK:
                    assert msg_b["question_id"] == q_b_id
                    chunks_b.append(msg_b["chunk"])
                elif msg_b["type"] == EventType.ANSWER_COMPLETED:
                    assert msg_b["question_id"] == q_b_id
                    completed_b = True

            assert len(chunks_b) > 0
            assert q_a_id != q_b_id

        # Invariant checks: No cross-contamination
        assert len(chunks_a) > 0
        assert len(chunks_b) > 0


def test_concurrent_session_cancellation_isolation():
    """Verify cancelling Session A does not cancel or corrupt Session B."""
    app = create_app()
    client = TestClient(app)

    with client.websocket_connect("/ws") as ws_a, client.websocket_connect("/ws") as ws_b:
        ws_a.receive_json()  # SESSION_CONNECTED
        ws_b.receive_json()  # SESSION_CONNECTED

        # Start A
        ws_a.send_json({"action": "START_SESSION", "job_role": "Role A"})
        s_a = ws_a.receive_json()["session_id"]
        ws_a.receive_json()  # LISTENING_STARTED

        # Start B
        ws_b.send_json({"action": "START_SESSION", "job_role": "Role B"})
        s_b = ws_b.receive_json()["session_id"]
        ws_b.receive_json()  # LISTENING_STARTED

        # Submit Question to A and B
        ws_a.send_json(
            {"action": "SUBMIT_QUESTION", "session_id": s_a, "transcript": "Question for Session A"}
        )
        ws_b.send_json(
            {"action": "SUBMIT_QUESTION", "session_id": s_b, "transcript": "Question for Session B"}
        )

        ws_a.receive_json()  # QUESTION_FINAL A
        ws_a.receive_json()  # ANSWER_STARTED A

        ws_b.receive_json()  # QUESTION_FINAL B
        ws_b.receive_json()  # ANSWER_STARTED B

        # End / Cancel Session A while B is streaming
        ws_a.send_json({"action": "END_SESSION", "session_id": s_a})
        received_ended = False
        while not received_ended:
            msg = ws_a.receive_json()
            if msg["type"] == EventType.SESSION_ENDED:
                received_ended = True
                assert msg["session_id"] == s_a

        # Session B must still complete normally without error
        completed_b = False
        chunks_b = []
        while not completed_b:
            msg_b = ws_b.receive_json()
            if msg_b["type"] == EventType.ANSWER_CHUNK:
                chunks_b.append(msg_b["chunk"])
            elif msg_b["type"] == EventType.ANSWER_COMPLETED:
                completed_b = True
            elif msg_b["type"] == EventType.ERROR:
                pytest.fail(
                    f"Session B received unexpected error after Session A cancellation: {msg_b}"
                )

        assert completed_b is True
        assert len(chunks_b) > 0
