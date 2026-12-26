"""Unit tests for WebSocket event protocol, ConnectionManager, and RealtimePipelineAdapter."""

import time

import pytest
from starlette.websockets import WebSocketState

from src.app.llm.simulated import SimulatedLLMService
from src.app.search.orchestrator import SearchAugmentedPipeline
from src.app.search.router import FreshnessRouter
from src.app.search.simulated import SimulatedSearchService
from src.app.session.service import QuestionSessionService
from src.app.streaming.adapter import RealtimePipelineAdapter
from src.app.streaming.manager import ConnectionManager
from src.app.streaming.types import (
    ClientAction,
    EventType,
    create_answer_chunk_event,
    create_answer_completed_event,
    create_answer_started_event,
    create_error_event,
    create_listening_started_event,
    create_listening_stopped_event,
    create_question_final_event,
    create_question_partial_event,
    create_search_completed_event,
    create_search_started_event,
    create_session_connected_event,
    create_session_ended_event,
    create_session_started_event,
)


class MockWebSocket:
    """Mock WebSocket for unit testing ConnectionManager."""

    def __init__(self) -> None:
        self.accepted = False
        self.closed = False
        self.sent_messages: list[dict] = []
        self.client_state = WebSocketState.CONNECTED

    async def accept(self) -> None:
        self.accepted = True

    async def send_json(self, data: dict) -> None:
        if self.closed:
            raise RuntimeError("WebSocket is closed")
        self.sent_messages.append(data)

    async def close(self) -> None:
        self.closed = True
        self.client_state = WebSocketState.DISCONNECTED


@pytest.mark.asyncio
async def test_event_protocol_serialization() -> None:
    """Verify all event factory functions produce compliant dictionaries."""
    now = time.time()

    e1 = create_session_connected_event("sess_1", now, "client_a")
    d1 = e1.to_dict()
    assert d1["type"] == EventType.SESSION_CONNECTED
    assert d1["session_id"] == "sess_1"
    assert d1["client_id"] == "client_a"

    e2 = create_session_started_event("sess_1", "Backend Engineer", now)
    d2 = e2.to_dict()
    assert d2["type"] == EventType.SESSION_STARTED
    assert d2["job_role"] == "Backend Engineer"

    e3 = create_session_ended_event("sess_1", now)
    assert e3.to_dict()["type"] == EventType.SESSION_ENDED

    e4 = create_listening_started_event("sess_1", now)
    assert e4.to_dict()["is_listening"] is True

    e5 = create_listening_stopped_event("sess_1", now)
    assert e5.to_dict()["is_listening"] is False

    e6 = create_question_partial_event("sess_1", "What is", now)
    assert e6.to_dict()["transcript"] == "What is"
    assert e6.to_dict()["is_final"] is False

    e7 = create_question_final_event("sess_1", "q_1", "What is polymorphism?", 1, now, 0.99)
    d7 = e7.to_dict()
    assert d7["type"] == EventType.QUESTION_FINAL
    assert d7["question_id"] == "q_1"
    assert d7["sequence_number"] == 1
    assert d7["is_final"] is True

    e8 = create_search_started_event("sess_1", "q_1", "NVIDIA CEO", now)
    assert e8.to_dict()["type"] == EventType.SEARCH_STARTED
    assert e8.to_dict()["query"] == "NVIDIA CEO"

    e9 = create_search_completed_event(
        "sess_1", "q_1", "NVIDIA CEO", [{"title": "Jensen Huang"}], 15.2, now
    )
    d9 = e9.to_dict()
    assert d9["type"] == EventType.SEARCH_COMPLETED
    assert d9["results_count"] == 1
    assert d9["search_latency_ms"] == 15.2

    e10 = create_answer_started_event("sess_1", "q_1", now)
    assert e10.to_dict()["type"] == EventType.ANSWER_STARTED

    e11 = create_answer_chunk_event("sess_1", "q_1", "Delta", 0, False, now)
    assert e11.to_dict()["chunk"] == "Delta"
    assert e11.to_dict()["is_final"] is False

    e12 = create_answer_completed_event("sess_1", "q_1", "Full text", "stop", 50.0, 150.0, now)
    d12 = e12.to_dict()
    assert d12["type"] == EventType.ANSWER_COMPLETED
    assert d12["full_answer"] == "Full text"
    assert d12["ttft_ms"] == 50.0

    e13 = create_error_event("SESSION_ERROR", "Session expired", now, "sess_1")
    d13 = e13.to_dict()
    assert d13["type"] == EventType.ERROR
    assert d13["error_code"] == "SESSION_ERROR"


@pytest.mark.asyncio
async def test_connection_manager_lifecycle() -> None:
    """Verify ConnectionManager handles connect, bind, broadcast, and disconnect."""
    manager = ConnectionManager()
    ws1 = MockWebSocket()
    ws2 = MockWebSocket()

    await manager.connect(ws1, client_id="c1", session_id="s1")
    await manager.connect(ws2, client_id="c2", session_id="s1")

    assert manager.is_connected("c1")
    assert manager.is_connected("c2")
    assert manager.total_active == 2

    # Send direct event
    event = create_session_connected_event("s1", time.time())
    sent = await manager.send_event("c1", event)
    assert sent is True
    assert len(ws1.sent_messages) == 1
    assert len(ws2.sent_messages) == 0

    # Broadcast to session
    b_event = create_listening_started_event("s1", time.time())
    count = await manager.broadcast_to_session("s1", b_event)
    assert count == 2
    assert len(ws1.sent_messages) == 2
    assert len(ws2.sent_messages) == 1

    # Disconnect
    await manager.disconnect("c1", session_id="s1")
    assert not manager.is_connected("c1")
    assert manager.total_active == 1


@pytest.mark.asyncio
async def test_realtime_pipeline_adapter_client_actions() -> None:
    """Verify adapter handles START_SESSION, PING, and END_SESSION actions."""
    session_service = QuestionSessionService()
    search_service = SimulatedSearchService()
    llm_service = SimulatedLLMService(chunk_delay_ms=0.0)
    pipeline = SearchAugmentedPipeline(
        router=FreshnessRouter(),
        search_provider=search_service,
        llm_provider=llm_service,
    )
    manager = ConnectionManager()
    adapter = RealtimePipelineAdapter(
        session_service=session_service,
        pipeline=pipeline,
        connection_manager=manager,
    )

    ws = MockWebSocket()
    client_id = "client_test"
    await manager.connect(ws, client_id=client_id)

    # 1. PING action
    await adapter.handle_client_message(client_id, {"action": ClientAction.PING})
    assert any(m.get("message") == "pong" for m in ws.sent_messages)

    # 2. START_SESSION action
    await adapter.handle_client_message(
        client_id,
        {
            "action": ClientAction.START_SESSION,
            "job_role": "Distributed Systems Engineer",
        },
    )

    start_event = next(m for m in ws.sent_messages if m["type"] == EventType.SESSION_STARTED)
    assert start_event["job_role"] == "Distributed Systems Engineer"
    active_session_id = start_event["session_id"]
    assert active_session_id is not None

    # 3. END_SESSION action
    await adapter.handle_client_message(
        client_id,
        {
            "action": ClientAction.END_SESSION,
            "session_id": active_session_id,
        },
    )

    end_event = next(m for m in ws.sent_messages if m["type"] == EventType.SESSION_ENDED)
    assert end_event["session_id"] == active_session_id


@pytest.mark.asyncio
async def test_error_sanitization_zero_leakage() -> None:
    """Verify error events never contain sensitive secrets or internal tracebacks."""
    session_service = QuestionSessionService()
    pipeline = SearchAugmentedPipeline(
        router=FreshnessRouter(),
        search_provider=SimulatedSearchService(),
        llm_provider=SimulatedLLMService(),
    )
    manager = ConnectionManager()
    adapter = RealtimePipelineAdapter(
        session_service=session_service,
        pipeline=pipeline,
        connection_manager=manager,
    )

    ws = MockWebSocket()
    await manager.connect(ws, client_id="c_err")

    # Trigger unknown action error
    await adapter.handle_client_message(
        "c_err",
        {"action": "INVALID_ACTION_NAME", "session_id": "sess_x"},
    )

    err_event = ws.sent_messages[-1]
    assert err_event["type"] == EventType.ERROR
    assert "nvapi-" not in str(err_event)
    assert "sk-" not in str(err_event)
    assert "Authorization" not in str(err_event)
