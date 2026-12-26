"""API root router aggregating domain endpoints."""

from fastapi import APIRouter

from src.app.api.health import router as health_router
from src.app.api.stealth import router as stealth_router
from src.app.api.websocket import ws_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(stealth_router)
api_router.include_router(ws_router)
