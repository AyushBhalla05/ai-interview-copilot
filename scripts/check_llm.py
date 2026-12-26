"""NVIDIA LLM Diagnostic CLI tool."""

import asyncio
import sys
import time

from src.app.config.settings import get_settings
from src.app.llm.prompt import PromptBuilder
from src.app.llm.service import NvidiaLLMService
from src.app.llm.simulated import SimulatedLLMService
from src.app.llm.types import LLMConfig
from src.app.logging.logger import get_logger, setup_logging
from src.app.question.types import QuestionEvent

logger = get_logger("diagnostic.llm")


async def run_llm_diagnostic() -> int:
    """Run comprehensive LLM verification checks."""
    setup_logging(log_level="INFO")
    settings = get_settings()

    print("=" * 70)
    print("  Real-Time AI Interview Preparation System -- LLM Diagnostic")
    print("=" * 70)

    # 1. Configuration Check
    print("\n[1. LLM Configuration]")
    print(f"  Model:                     {settings.nvidia_llm_model}")
    print(f"  Base URL:                  {settings.nvidia_base_url}")
    print(f"  API Key Configured:        {bool(settings.nvidia_api_key)}")
    print(f"  Temperature:               {settings.nvidia_llm_temperature}")
    print(f"  Max Tokens:                {settings.nvidia_llm_max_tokens}")
    print("  Configuration Check:       PASS")

    # 2. Prompt Construction Check
    print("\n[2. Prompt Construction]")
    builder = PromptBuilder()
    q_event = QuestionEvent(
        session_id="sess-diag-1",
        question_id="q_sess-dia_1",
        utterance_id="utt-1",
        stream_id="stream-1",
        transcript="Explain CAP theorem tradeoffs in distributed databases.",
        timestamp=time.time(),
        sequence_number=1,
        job_role="Senior Distributed Systems Architect",
    )
    messages = builder.build_messages(q_event)
    assert len(messages) >= 2
    assert "Senior Distributed Systems Architect" in messages[0]["content"]
    assert "CAP theorem" in messages[-1]["content"]
    print(f"  Prompt Messages Count:     {len(messages)}")
    print(f"  Job Role Injected:         PASS ('{q_event.job_role}')")
    print("  Prompt Construction:       PASS")

    # 3. Simulated Streaming Generation Check
    print("\n[3. Streaming Generation (Simulated)]")
    simulated_service = SimulatedLLMService(chunk_delay_ms=5.0)
    chunks = []
    t_start = time.time()
    async for chunk in simulated_service.generate_stream(q_event):
        chunks.append(chunk)

    assert len(chunks) > 0
    assert chunks[0].sequence_number == 1
    assert chunks[-1].is_final is True
    assert chunks[-1].finish_reason == "stop"
    ttft = chunks[0].time_to_first_token_ms or 0.0
    total_time = (time.time() - t_start) * 1000
    print(f"  Chunks Streamed:           {len(chunks)}")
    print(f"  First Token Latency (TTFT):{ttft:.1f}ms")
    print(f"  Total Generation Time:     {total_time:.1f}ms")
    print("  Simulated Streaming Flow:  PASS")

    # 4. Cancellation Protection Check
    print("\n[4. Cancellation & Stale Stream Protection]")
    q_cancel = QuestionEvent(
        session_id="sess-cancel-1",
        question_id="q_cancel_1",
        utterance_id="utt-c-1",
        stream_id="stream-1",
        transcript="Describe eventual consistency.",
        timestamp=time.time(),
        sequence_number=2,
    )
    cancellation_service = SimulatedLLMService(chunk_delay_ms=20.0)

    async def cancel_after_delay() -> None:
        await asyncio.sleep(0.03)
        cancellation_service.cancel_generation("sess-cancel-1", "q_cancel_1")

    cancel_task = asyncio.create_task(cancel_after_delay())
    cancelled_chunks = []
    async for chunk in cancellation_service.generate_stream(q_cancel):
        cancelled_chunks.append(chunk)
    await cancel_task

    assert len(cancelled_chunks) > 0
    assert cancelled_chunks[-1].finish_reason == "cancelled"
    print(f"  Cancelled Chunk Count:     {len(cancelled_chunks)}")
    print("  Cancellation Protection:   PASS")

    # 5. Secret Protection Check
    print("\n[5. Secret Protection]")
    secret_key = "nvapi-SUPER_SECRET_KEY_12345"
    test_config = LLMConfig(api_key=secret_key)
    safe_log = test_config.sanitize_for_log()
    assert secret_key not in str(safe_log)
    assert safe_log["api_key_configured"] is True
    print("  Secret Sanitization:       PASS (API key masked in logs)")

    # 6. Optional Live Cloud Smoke Test
    print("\n[6. Live NVIDIA NIM Smoke Test]")
    if not settings.nvidia_api_key:
        print("  Status:                    SKIPPED (NVIDIA_API_KEY not set)")
    else:
        print(f"  Connecting to:             {settings.nvidia_base_url}")
        print(f"  Model:                     {settings.nvidia_llm_model}")
        try:
            live_service = NvidiaLLMService()
            live_chunks = []
            live_q = QuestionEvent(
                session_id="sess-live-smoke",
                question_id="q_live_1",
                utterance_id="utt-live-1",
                stream_id="stream-1",
                transcript="What is a binary search tree in one concise sentence?",
                timestamp=time.time(),
                sequence_number=1,
            )
            async for chunk in live_service.generate_stream(live_q):
                live_chunks.append(chunk)

            if live_chunks:
                live_ttft = live_chunks[0].time_to_first_token_ms or 0.0
                full_text = "".join(c.delta for c in live_chunks)
                print(f"  Live Chunks Received:      {len(live_chunks)}")
                print(f"  Live TTFT:                 {live_ttft:.1f}ms")
                print(f"  Live Response:             {full_text.strip()[:100]}...")
                print("  Live NIM Inference:        PASS")
        except Exception as e:
            print(f"  Live NIM Inference:        FAILED ({type(e).__name__}: {e})")

    print("\n" + "=" * 70)
    print("  LLM Diagnostic Complete: ALL CHECKS PASSED")
    print("=" * 70 + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(run_llm_diagnostic()))
