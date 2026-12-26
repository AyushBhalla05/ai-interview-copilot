"""WebSocket endpoint for real-time frontend interview streaming."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from src.app.config.settings import LOCAL_FRONTEND_ORIGINS, get_settings
from src.app.llm.service import NvidiaLLMService
from src.app.llm.simulated import SimulatedLLMService
from src.app.logging.logger import get_logger
from src.app.search.exa import ExaSearchService
from src.app.search.orchestrator import SearchAugmentedPipeline
from src.app.search.router import FreshnessRouter
from src.app.search.simulated import SimulatedSearchService
from src.app.session.service import QuestionSessionService
from src.app.streaming.adapter import RealtimePipelineAdapter
from src.app.streaming.manager import ConnectionManager

logger = get_logger("api.websocket")

ws_router = APIRouter(tags=["WebSocket Streaming"])

# Global singleton instances for runtime application lifecycle
_connection_manager = ConnectionManager()
_session_service = QuestionSessionService()


def get_default_pipeline() -> SearchAugmentedPipeline:
    """Create default search-augmented pipeline based on environment settings."""
    settings = get_settings()

    # Search provider
    if settings.exa_api_key:
        search_provider = ExaSearchService()
    else:
        search_provider = SimulatedSearchService()

    # LLM provider
    if settings.nvidia_api_key:
        llm_provider = NvidiaLLMService()
    else:
        llm_provider = SimulatedLLMService()

    router = FreshnessRouter()
    return SearchAugmentedPipeline(
        router=router,
        search_provider=search_provider,
        llm_provider=llm_provider,
    )


_adapter = RealtimePipelineAdapter(
    session_service=_session_service,
    pipeline=get_default_pipeline(),
    connection_manager=_connection_manager,
)


def get_adapter() -> RealtimePipelineAdapter:
    """Get the active RealtimePipelineAdapter."""
    return _adapter


def set_adapter(adapter: RealtimePipelineAdapter) -> None:
    """Override the active RealtimePipelineAdapter (e.g. for testing)."""
    global _adapter
    _adapter = adapter


def reset_adapter() -> None:
    """Reset to the default RealtimePipelineAdapter."""
    global _adapter
    _adapter = RealtimePipelineAdapter(
        session_service=QuestionSessionService(),
        pipeline=get_default_pipeline(),
        connection_manager=ConnectionManager(),
    )


@ws_router.websocket("/ws")
@ws_router.websocket("/ws/{session_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    session_id: str | None = None,
) -> None:
    """WebSocket streaming endpoint for frontend clients."""
    # Browsers do not enforce CORS for WebSockets. Reject untrusted origins.
    # Non-browser local clients may omit Origin.
    origin = websocket.headers.get("origin")
    if origin is not None and origin not in LOCAL_FRONTEND_ORIGINS:
        await websocket.close(code=1008)
        return
    client_id = f"client_{uuid.uuid4().hex[:8]}"
    adapter = get_adapter()

    await adapter.manager.connect(
        websocket=websocket,
        client_id=client_id,
        session_id=session_id,
    )
    try:
        await adapter.handle_connect(
            client_id=client_id,
            initial_session_id=session_id,
        )
        while True:
            message = await websocket.receive()
            msg_type = message.get("type")

            if msg_type == "websocket.disconnect":
                break

            if "bytes" in message and message["bytes"]:
                await adapter.handle_binary_audio(
                    client_id=client_id,
                    audio_bytes=message["bytes"],
                )
            elif "text" in message and message["text"]:
                try:
                    import json

                    data = json.loads(message["text"])
                    await adapter.handle_client_message(client_id=client_id, message=data)
                except Exception as json_err:
                    logger.warning("Invalid JSON message received from %s: %s", client_id, json_err)
    except WebSocketDisconnect:
        logger.info("Client %s disconnected from WebSocket", client_id)
    except Exception as e:
        logger.error("Error on WebSocket for client %s: %s", client_id, e)
    finally:
        await adapter.handle_disconnect(client_id=client_id, session_id=session_id)
        await adapter.manager.disconnect(client_id=client_id, session_id=session_id)
