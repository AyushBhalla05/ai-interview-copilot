"""Connection registry and shared-session cleanup regressions."""

from unittest.mock import AsyncMock

from src.app.streaming.manager import ConnectionManager


async def test_rebinding_removes_previous_membership() -> None:
    manager = ConnectionManager()
    await manager.bind_session("client-a", "old")
    await manager.bind_session("client-a", "new")
    assert not manager.has_other_session_clients("old", "client-b")
    assert manager.has_other_session_clients("new", "client-b")
    await manager.disconnect("client-a", "old")
    assert manager.get_client_session("client-a") is None
    assert not manager.has_other_session_clients("new", "client-b")


async def test_disconnect_preserves_shared_loopback() -> None:
    from src.app.streaming.adapter import RealtimePipelineAdapter

    manager = ConnectionManager()
    await manager.bind_session("client-a", "session")
    await manager.bind_session("client-b", "session")
    adapter = object.__new__(RealtimePipelineAdapter)
    adapter.manager = manager
    adapter.stop_loopback_for_session = AsyncMock()
    await adapter.handle_disconnect("client-a")
    adapter.stop_loopback_for_session.assert_not_awaited()
    await manager.disconnect("client-a")
    await adapter.handle_disconnect("client-b")
    adapter.stop_loopback_for_session.assert_awaited_once_with("session")
