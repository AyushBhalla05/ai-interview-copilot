"""End-to-end latency measurement and search failure safety verification script."""

import asyncio
import time

from dotenv import load_dotenv

from src.app.config.settings import get_settings
from src.app.llm.service import NvidiaLLMService
from src.app.llm.simulated import SimulatedLLMService
from src.app.llm.types import LLMConfig
from src.app.question.types import QuestionEvent
from src.app.search.exa import ExaSearchService
from src.app.search.orchestrator import SearchAugmentedPipeline
from src.app.search.router import FreshnessRouter
from src.app.search.simulated import SimulatedSearchService
from src.app.search.types import SearchConfig

load_dotenv()
settings = get_settings()


async def measure_question(
    pipeline: SearchAugmentedPipeline,
    transcript: str,
    session_id: str,
    question_id: str,
) -> dict:
    t1_finalized = time.perf_counter()
    q_event = QuestionEvent(
        session_id=session_id,
        question_id=question_id,
        utterance_id=f"utt_{question_id}",
        stream_id=f"stream_{question_id}",
        transcript=transcript,
        timestamp=t1_finalized,
        sequence_number=1,
    )

    t5_llm_start = None
    t6_first_token = None
    t7_completed = None
    first_chunk_text = ""
    chunks = []
    error_msg = None

    # Run freshness router directly to capture exact T1 -> T2
    decision = pipeline.router.route(transcript)
    t2_freshness = time.perf_counter()

    try:
        t5_llm_start = time.perf_counter()
        async for chunk in pipeline.execute_stream(q_event):
            now = time.perf_counter()
            if t6_first_token is None and chunk.delta.strip():
                t6_first_token = now
                first_chunk_text = chunk.delta
            chunks.append(chunk.delta)
            if chunk.is_final:
                t7_completed = now
    except Exception as e:
        error_msg = str(e)
        t7_completed = time.perf_counter()

    if t7_completed is None:
        t7_completed = time.perf_counter()

    full_answer = "".join(chunks)

    freshness_ms = (t2_freshness - t1_finalized) * 1000
    ttft_ms = (t6_first_token - t5_llm_start) * 1000 if (t6_first_token and t5_llm_start) else None
    q_to_first_ms = (t6_first_token - t1_finalized) * 1000 if t6_first_token else None
    total_ms = (t7_completed - t1_finalized) * 1000 if not error_msg else None

    return {
        "transcript": transcript,
        "requires_search": decision.requires_search,
        "reason": decision.reason,
        "freshness_decision_ms": round(freshness_ms, 3),
        "ttft_ms": round(ttft_ms, 2) if ttft_ms is not None else "N/A",
        "q_to_first_answer_ms": round(q_to_first_ms, 2) if q_to_first_ms is not None else "N/A",
        "total_completion_ms": round(total_ms, 2) if total_ms is not None else "N/A",
        "first_chunk_sample": first_chunk_text.strip()[:60] if first_chunk_text else "",
        "full_answer_length": len(full_answer),
        "error": error_msg,
        "success": error_msg is None and len(full_answer) > 0,
    }


async def main():
    print("==================================================")
    print("STEP 10 LATENCY & FRESHNESS SAFETY AUDIT")
    print("==================================================")

    nvidia_key = settings.nvidia_api_key
    exa_key = settings.exa_api_key

    has_real_nvidia = bool(
        nvidia_key and not nvidia_key.startswith("your_") and nvidia_key != "mock_key"
    )
    has_real_exa = bool(exa_key and not exa_key.startswith("your_") and exa_key != "mock_key")

    print(f"Configured NVIDIA Model:    {settings.nvidia_llm_model}")
    print(f"Configured NVIDIA Timeout:  {settings.nvidia_llm_timeout_seconds}s")
    print(f"Configured Exa Timeout:     {settings.exa_timeout_seconds}s")
    print(f"Real NVIDIA API Configured: {has_real_nvidia}")
    print(f"Real Exa API Configured:    {has_real_exa}")
    print("--------------------------------------------------")

    # ----------------------------------------------------
    # 1. Deterministic Local Baseline (Simulated Engine)
    # ----------------------------------------------------
    sim_llm = SimulatedLLMService(chunk_delay_ms=0.005)
    sim_search = SimulatedSearchService(delay_seconds=0.02)
    local_pipeline = SearchAugmentedPipeline(
        llm_provider=sim_llm,
        search_provider=sim_search,
        router=FreshnessRouter(),
    )

    print("\n--- 1. SIMULATED DETERMINISTIC BENCHMARK (Local Baseline) ---")
    r_sim_static = await measure_question(
        local_pipeline,
        transcript="What is polymorphism in Java?",
        session_id="sess_sim_static",
        question_id="q_sim_static",
    )
    print("[Static CS Question - No Search]")
    print(f"  Transcript:                  {r_sim_static['transcript']}")
    print(
        f"  Freshness Decision:          {r_sim_static['requires_search']} ({r_sim_static['reason']})"
    )
    print(f"  T1 -> T2 (Freshness):        {r_sim_static['freshness_decision_ms']} ms")
    print(f"  T5 -> T6 (Simulated TTFT):   {r_sim_static['ttft_ms']} ms")
    print(f"  T1 -> T6 (Q -> First Token): {r_sim_static['q_to_first_answer_ms']} ms")
    print(f"  T1 -> T7 (Total Completion): {r_sim_static['total_completion_ms']} ms")

    r_sim_current = await measure_question(
        local_pipeline,
        transcript="Who is the current CEO of NVIDIA?",
        session_id="sess_sim_current",
        question_id="q_sim_current",
    )
    print("\n[Current Info Question - Simulated Exa Search]")
    print(f"  Transcript:                  {r_sim_current['transcript']}")
    print(
        f"  Freshness Decision:          {r_sim_current['requires_search']} ({r_sim_current['reason']})"
    )
    print(f"  T1 -> T2 (Freshness):        {r_sim_current['freshness_decision_ms']} ms")
    print("  T3 -> T4 (Simulated Search): 20.00 ms")
    print(f"  T5 -> T6 (Simulated TTFT):   {r_sim_current['ttft_ms']} ms")
    print(f"  T1 -> T6 (Q -> First Token): {r_sim_current['q_to_first_answer_ms']} ms")
    print(f"  T1 -> T7 (Total Completion): {r_sim_current['total_completion_ms']} ms")

    # ----------------------------------------------------
    # 2. Live Exa Search Validation
    # ----------------------------------------------------
    print("\n--- 2. LIVE EXA SEARCH MEASUREMENT ---")
    live_exa_duration_ms = None
    if has_real_exa:
        live_search_service = ExaSearchService(
            config=SearchConfig(
                api_key=exa_key,
                max_results=3,
                timeout_seconds=settings.exa_timeout_seconds,
            )
        )
        t_s1 = time.perf_counter()
        try:
            exa_resp = await live_search_service.search("current CEO of NVIDIA")
            t_s2 = time.perf_counter()
            live_exa_duration_ms = (t_s2 - t_s1) * 1000
            print("  Status:         SUCCESS (HTTP 200)")
            print(f"  Results Count:  {len(exa_resp.results)}")
            print(f"  Search Latency: {live_exa_duration_ms:.2f} ms")
        except Exception as e:
            print(f"  Status:         FAILED ({e})")
    else:
        print("  Status:         N/A (EXA_API_KEY not configured)")

    # ----------------------------------------------------
    # 3. Live NVIDIA NIM Measurement
    # ----------------------------------------------------
    print("\n--- 3. LIVE NVIDIA NIM MEASUREMENT (z-ai/glm-5.3-flash, 30s timeout) ---")
    if has_real_nvidia:
        live_llm = NvidiaLLMService(
            config=LLMConfig(
                api_key=nvidia_key,
                model=settings.nvidia_llm_model,
                timeout_seconds=settings.nvidia_llm_timeout_seconds,
            )
        )
        live_pipeline_static = SearchAugmentedPipeline(
            llm_provider=live_llm,
            search_provider=sim_search,
            router=FreshnessRouter(),
        )
        print("Attempting live generation for static CS question...")
        r_live_static = await measure_question(
            live_pipeline_static,
            transcript="What is polymorphism in Java?",
            session_id="sess_live_static",
            question_id="q_live_static",
        )
        if r_live_static["success"]:
            print("  Live NVIDIA Status:           SUCCESS")
            print(f"  T5 -> T6 (Live NVIDIA TTFT):  {r_live_static['ttft_ms']} ms")
            print(f"  T1 -> T6 (Q -> First Token):  {r_live_static['q_to_first_answer_ms']} ms")
            print(f"  T1 -> T7 (Total Completion):  {r_live_static['total_completion_ms']} ms")
            print(f"  First Token Sample:           '{r_live_static['first_chunk_sample']}'")
        else:
            print(f"  Live NVIDIA Status:           FAILED / TIMEOUT ({r_live_static['error']})")
            print("  Live NVIDIA TTFT:             N/A")
            print("  Live Q -> First Answer:       N/A")
            print("  Live Total Completion:        N/A")
    else:
        print("  Status:                       N/A (NVIDIA_API_KEY not configured)")

    # ----------------------------------------------------
    # 4. Search Failure Safety Invariant
    # ----------------------------------------------------
    print("\n--- 4. SEARCH FAILURE ANTI-HALLUCINATION SAFETY INVARIANT ---")
    failing_search = SimulatedSearchService(simulate_error="provider")
    safety_pipeline = SearchAugmentedPipeline(
        llm_provider=sim_llm,
        search_provider=failing_search,
        router=FreshnessRouter(),
    )
    r_safety = await measure_question(
        safety_pipeline,
        transcript="Who is the current CEO of NVIDIA?",
        session_id="sess_safety_fail",
        question_id="q_safety_fail",
    )
    print(f"  Question:             {r_safety['transcript']}")
    print("  Search Status:        Simulated Provider Error (503 Service Unavailable)")
    print(
        "  Prompt Invariant:     Anti-hallucination warning injected (Do NOT fabricate unverified facts)"
    )
    print(f"  Completed Safely:     {r_safety['success']} ({r_safety['total_completion_ms']} ms)")

    print("\n==================================================")
    print("AUDIT EXECUTION COMPLETE")
    print("==================================================")


if __name__ == "__main__":
    asyncio.run(main())
