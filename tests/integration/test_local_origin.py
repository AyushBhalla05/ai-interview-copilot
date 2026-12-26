"""Regression checks for the local browser boundary."""

import pytest
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from src.app.main import create_app


def test_untrusted_origin_cannot_open_websocket() -> None:
    with TestClient(create_app()) as client:
        with pytest.raises(WebSocketDisconnect) as exc:
            with client.websocket_connect("/ws", headers={"origin": "https://example.com"}):
                pass
        assert exc.value.code == 1008


def test_local_frontend_can_open_websocket() -> None:
    with TestClient(create_app()) as client:
        with client.websocket_connect("/ws", headers={"origin": "http://localhost:3000"}) as ws:
            assert ws.receive_json()["type"] == "SESSION_CONNECTED"


def test_cors_rejects_untrusted_origin() -> None:
    with TestClient(create_app()) as client:
        response = client.options(
            "/health",
            headers={
                "origin": "https://example.com",
                "access-control-request-method": "GET",
            },
        )
        assert "access-control-allow-origin" not in response.headers
