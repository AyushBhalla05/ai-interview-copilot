"""End-of-Utterance (EOU) and Turn Detection domain types."""

import time
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class TurnLifecycleState(StrEnum):
    """Lifecycle state machine for interviewer turn detection."""

    IDLE = "IDLE"
    SPEAKING = "SPEAKING"
    TRANSCRIPT_UPDATING = "TRANSCRIPT_UPDATING"
    EOU_DETECTED = "EOU_DETECTED"
    TURN_COMPLETE = "TURN_COMPLETE"
    ERROR = "ERROR"


class TurnDetectionStrategy(StrEnum):
    """Turn detection strategy for the speech pipeline."""

    SPEECH_TIMEOUT = "speech_timeout"
    ASR_ENDPOINT = "asr_endpoint"
    VAD_TURN_STOP = "vad_turn_stop"


# Backward compatibility alias
EOUMode = TurnDetectionStrategy


@dataclass(frozen=True)
class TurnEvent:
    """Immutable event representing a completed speaker turn / question."""

    transcript: str
    session_id: str
    stream_id: str
    utterance_id: str
    start_timestamp: float
    eou_timestamp: float
    final_timestamp: float | None = None
    duration: float = 0.0
    confidence: float | None = None
    is_complete: bool = True
    source: str = "nvidia_asr_turn_detector"
    raw_metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def latency_to_eou_ms(self) -> float:
        """Calculate elapsed time from turn start proxy to EOU detection."""
        return max(0.0, (self.eou_timestamp - self.start_timestamp) * 1000.0)

    @property
    def emission_latency_ms(self) -> float:
        """Calculate latency from EOU detection to turn event emission."""
        now = time.perf_counter()
        return max(0.0, (now - self.eou_timestamp) * 1000.0)


@dataclass(frozen=True)
class TurnDetectorConfig:
    """Configuration for NVIDIA ASR End-of-Utterance / Turn Detection."""

    strategy: TurnDetectionStrategy = TurnDetectionStrategy.SPEECH_TIMEOUT
    user_speech_timeout: float = 0.6
    min_words: int = 2
    min_char_length: int = 3
    server: str = "grpc.nvcf.nvidia.com:443"


# Backward compatibility alias
EOUConfig = TurnDetectorConfig
