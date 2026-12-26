"""CLI diagnostic tool to verify Freshness Router, Exa Search integration, and Search-Augmented Pipeline."""

import asyncio
import os
import sys

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from dotenv import load_dotenv

from src.app.config.settings import get_settings
from src.app.logging.logger import get_logger, setup_logging
from src.app.search.exa import ExaSearchService
from src.app.search.router import FreshnessRouter
from src.app.search.types import SearchConfig

load_dotenv()
setup_logging()
logger = get_logger("diagnostic.search")


async def run_diagnostics():
    print("=" * 70)
    print("STEP 8 DIAGNOSTIC: FRESHNESS ROUTER & EXA SEARCH")
    print("=" * 70)

    router = FreshnessRouter()

    test_questions = [
        # Static CS questions (Must NOT search)
        ("What is polymorphism in Java?", False),
        ("Explain DBMS normalization.", False),
        ("What is inheritance in OOP?", False),
        ("Explain TCP vs UDP.", False),
        ("What is a Python decorator?", False),
        ("Explain process vs thread.", False),
        # Current / Temporal questions (MUST search)
        ("Who is the current CEO of NVIDIA?", True),
        ("What is the latest Python version?", True),
        ("What are the latest React features?", True),
        ("What is NVIDIA's current stock price?", True),
        ("What are the latest NVIDIA earnings?", True),
        ("What happened recently in the AI industry?", True),
    ]

    print("\n--- 1. Testing Freshness Router Classifications ---")
    all_passed = True
    for q, expected in test_questions:
        decision = router.route(q)
        is_ok = decision.requires_search == expected
        status = "[PASS]" if is_ok else "[FAIL]"
        if not is_ok:
            all_passed = False
        print(
            f"{status} Question: '{q}'\n"
            f"       Requires Search: {decision.requires_search} (Expected: {expected}) | Reason: {decision.reason} | Query: {decision.search_query}"
        )

    if not all_passed:
        print("\n[FAIL] Freshness Router classification failed one or more tests.")
        sys.exit(1)
    else:
        print("\n[OK] All Freshness Router classifications passed!")

    print("\n--- 2. Checking Exa API Configuration ---")
    settings = get_settings()
    api_key = settings.exa_api_key or os.getenv("EXA_API_KEY")

    if not api_key:
        print("[WARN] EXA_API_KEY is not configured in .env. Skipping live search.")
        return

    print("[OK] EXA_API_KEY is detected (masked).")
    search_service = ExaSearchService(
        config=SearchConfig(
            api_key=api_key,
            max_results=settings.exa_max_results,
            timeout_seconds=settings.exa_timeout_seconds,
        )
    )

    print("\n--- 3. Testing Live Exa Search ---")
    test_query = "current CEO of NVIDIA"
    print(f"Executing search for: '{test_query}'...")
    try:
        response = await search_service.search(test_query)
        print(
            f"[OK] Search completed in {response.search_latency_ms:.1f}ms! Found {len(response.results)} results:"
        )
        for idx, res in enumerate(response.results, 1):
            auth_tag = " [AUTHORITATIVE]" if res.is_authoritative else ""
            print(f"  [{idx}] {res.title}{auth_tag}")
            print(f"      URL: {res.url}")
            snippet_preview = res.snippet[:120].encode("ascii", "replace").decode("ascii")
            print(f"      Snippet: {snippet_preview}...")
            if res.published_date:
                print(f"      Date: {res.published_date}")
    except Exception as e:
        print(f"[FAIL] Live search failed: {e}")
        sys.exit(1)

    print("\n" + "=" * 70)
    print("STEP 8 SEARCH DIAGNOSTIC COMPLETE: ALL CHECKS PASSED")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(run_diagnostics())
