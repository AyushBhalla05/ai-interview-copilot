"""Unit tests for logging and timing utilities."""

import logging
import time

from src.app.logging.logger import PipelineTimer, get_logger, setup_logging


def test_setup_logging() -> None:
    """Verify setup_logging configures root log level and handlers."""
    setup_logging(log_level="DEBUG")
    root = logging.getLogger()
    assert root.level == logging.DEBUG
    assert len(root.handlers) > 0

    # Changing log level should update existing handlers cleanly
    setup_logging(log_level="INFO")
    assert root.level == logging.INFO


def test_get_logger() -> None:
    """Verify get_logger returns a properly named logger instance."""
    logger = get_logger("test.module")
    assert logger.name == "test.module"
    assert isinstance(logger, logging.Logger)


def test_pipeline_timer_recording() -> None:
    """Verify PipelineTimer records real timestamps and calculates intervals."""
    timer = PipelineTimer(session_id="sess_123", question_id="q_456")

    t0 = timer.mark("interviewer_stop")
    time.sleep(0.01)  # small pause
    t1 = timer.mark("eou_detected")
    time.sleep(0.01)
    timer.mark("first_answer_token")

    assert t1 > t0
    duration = timer.get_duration_ms("interviewer_stop", "eou_detected")
    assert duration is not None
    assert duration >= 5.0  # at least ~5-10ms

    # Missing event returns None
    assert timer.get_duration_ms("interviewer_stop", "nonexistent_event") is None

    # Summary dictionary structure
    summary = timer.get_metrics_summary()
    assert summary["session_id"] == "sess_123"
    assert summary["question_id"] == "q_456"
    assert summary["events_count"] == 3
    assert "e2e_ttft_ms" in summary["intervals"]
    assert "eou_latency_ms" in summary["intervals"]
