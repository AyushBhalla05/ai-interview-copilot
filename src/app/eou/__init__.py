"""NVIDIA Streaming ASR Turn Detection layer."""

from src.app.eou.base import TurnDetectorService
from typing import TYPE_CHECKING
from src.app.eou.simulated import SimulatedTurnDetector
from src.app.eou.types import (
    EOUConfig,
    EOUMode,
    TurnDetectionStrategy,
    TurnDetectorConfig,
    TurnEvent,
    TurnLifecycleState,
)

if TYPE_CHECKING:
    from src.app.eou.service import NvidiaTurnDetector


def __getattr__(name: str):
    """Load the optional Pipecat integration only when requested."""
    if name == "NvidiaTurnDetector":
        from src.app.eou.service import NvidiaTurnDetector

        return NvidiaTurnDetector
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

__all__ = [
    "EOUConfig",
    "EOUMode",
    "NvidiaTurnDetector",
    "SimulatedTurnDetector",
    "TurnDetectionStrategy",
    "TurnDetectorConfig",
    "TurnDetectorService",
    "TurnEvent",
    "TurnLifecycleState",
]
