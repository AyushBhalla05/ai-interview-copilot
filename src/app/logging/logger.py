"""Centralized logging configuration and latency measurement primitives."""

import logging
import sys
import time
from typing import Any


class Formatter(logging.Formatter):
    """Custom formatter with clear timestamp, level, and component formatting."""

    def __init__(self) -> None:
        super().__init__(
            fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )


def setup_logging(log_level: str = "INFO") -> None:
    """Initialize root and application loggers with structured formatting."""
    numeric_level = getattr(logging, log_level.upper(), logging.INFO)
    root_logger = logging.getLogger()
    root_logger.setLevel(numeric_level)

    # Avoid adding duplicate handlers if already initialized
    if not root_logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(Formatter())
        root_logger.addHandler(handler)
    else:
        for handler in root_logger.handlers:
            handler.setFormatter(Formatter())
            handler.setLevel(numeric_level)


def get_logger(name: str) -> logging.Logger:
    """Return a logger instance scoped to the given module/component name."""
    return logging.getLogger(name)


class PipelineTimer:
    """Latency-measurement foundation for tracking pipeline milestones (T0 through T6).

    Records real monotonic timestamps. Does not fabricate latency numbers.
    """

    def __init__(self, session_id: str | None = None, question_id: str | None = None) -> None:
        self.session_id = session_id
        self.question_id = question_id
        self._timestamps: dict[str, float] = {}

    def mark(self, event_name: str) -> float:
        """Record the high-resolution timestamp for an event and return it."""
        now = time.perf_counter()
        self._timestamps[event_name] = now
        return now

    def get_duration_ms(self, start_event: str, end_event: str) -> float | None:
        """Calculate elapsed milliseconds between two recorded events if both exist."""
        start = self._timestamps.get(start_event)
        end = self._timestamps.get(end_event)
        if start is None or end is None:
            return None
        return (end - start) * 1000.0

    def get_metrics_summary(self) -> dict[str, Any]:
        """Return a structured dictionary of recorded events and calculated intervals."""
        intervals: dict[str, float | None] = {}
        # Key milestone intervals defined in architecture
        if "interviewer_stop" in self._timestamps and "first_answer_token" in self._timestamps:
            intervals["e2e_ttft_ms"] = self.get_duration_ms(
                "interviewer_stop", "first_answer_token"
            )
        if "interviewer_stop" in self._timestamps and "eou_detected" in self._timestamps:
            intervals["eou_latency_ms"] = self.get_duration_ms("interviewer_stop", "eou_detected")
        if "llm_started" in self._timestamps and "first_answer_token" in self._timestamps:
            intervals["llm_ttft_ms"] = self.get_duration_ms("llm_started", "first_answer_token")

        return {
            "session_id": self.session_id,
            "question_id": self.question_id,
            "events_count": len(self._timestamps),
            "intervals": intervals,
        }
