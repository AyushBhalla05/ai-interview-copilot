"""Deterministic, rule-based FreshnessRouter identifying queries that require real-time web search."""

import re
import time

from src.app.logging.logger import get_logger
from src.app.question.types import QuestionEvent
from src.app.search.types import FreshnessDecision

logger = get_logger("search.router")

# Core static computer science and software engineering concepts
# Queries focused on defining/explaining these concepts never require web search unless asking about a new version/recent change.
STATIC_CS_PATTERNS = [
    r"\b(polymorphism|inheritance|encapsulation|abstraction)\b",
    r"\b(normalization|normal forms?|denormalization)\b",
    r"\b(acid properties|cap theorem|pacelc theorem)\b",
    r"\b(tcp vs udp|tcp and udp|udp vs tcp|osi model|tcp\/ip)\b",
    r"\b(python decorator|python decorators|generator|iterator)\b",
    r"\b(garbage collection|v8 garbage collection|mark and sweep)\b",
    r"\b(process vs thread|process and thread|thread vs process)\b",
    r"\b(quicksort|mergesort|heapsort|binary search|dijkstra|time complexity of)\b",
    r"\b(tls handshake|https handshake|ssl handshake)\b",
    r"\b(deadlock|coffman conditions|race condition|mutex|semaphore)\b",
    r"\b(dynamic programming vs greedy|dynamic programming|memoization)\b",
    r"\b(solid principles|design patterns|singleton|factory pattern)\b",
    r"\b(hash tables?|binary trees?|red black trees?|b\+? trees?)\b",
]

# Explicit patterns requiring real-time external search
TEMPORAL_PATTERNS: list[tuple[str, str, float]] = [
    (
        r"\b(who is the (current |present )?(ceo|cto|cfo|president|head|founder|leader|director) of)\b|"
        r"\b(current ceo|present ceo|who leads|current president of)\b",
        "current_office_holder",
        0.98,
    ),
    (
        r"\b(latest (python|react|node|rust|go|java|kubernetes|next\.?js|angular|vue|django|fastapi|pytorch|tensorflow|openai|anthropic|linux) (version|release|features?|updates?))\b|"
        r"\b(latest|current) (version|release) of\b|"
        r"\b(what is the (latest|newest|current) version)\b",
        "latest_software_release",
        0.95,
    ),
    (
        r"\b(latest|newest|new) (react|next\.?js|python|java|vue|angular|tailwind) features\b|"
        r"\b(new features (in|of)|newest updates in|what's new in|what changed in)\b",
        "new_features_announcement",
        0.92,
    ),
    (
        r"\b(stock price|market cap|share price|current valuation|stock ticker)\b|"
        r"\b(nvidia('s)? current stock price|current price of)\b",
        "current_market_price",
        0.99,
    ),
    (
        r"\b(earnings|quarterly results|q[1-4] earnings|quarterly report|financial results)\b|"
        r"\b(latest .* earnings)\b",
        "recent_company_news",
        0.96,
    ),
    (
        r"\b(what happened (recently|lately|today|this week|this month)|recent events in|breaking news in|recent news)\b|"
        r"\b(recently in the (ai|tech|crypto|software) industry)\b|"
        r"\b(current rankings of|top tech companies (now|today|in 202[5-6]))\b",
        "recent_events_news",
        0.95,
    ),
    (
        r"\b(today|right now|currently|this week|this month|in 2026|in 2025)\b",
        "temporal_intent",
        0.88,
    ),
]

CONVERSATIONAL_PREFIXES = [
    r"^(can you |could you |please |kindly )?(tell me |explain |describe |let me know )",
    r"^(what is |what are |who is |who are |how does |how do )",
    r"^(i want to know |do you know )",
]


class FreshnessRouter:
    """Evaluates questions and determines whether live external search is required."""

    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled

    def normalize_query(self, text: str, prior_context: str | None = None) -> str:
        """Strip conversational filler and format a clean search query.
        
        If prior_context is provided and the query contains pronouns (e.g. 'it', 'its', 'this'),
        resolves the pronoun to the prior topic to avoid ambiguous search queries.
        """
        clean = text.strip()
        # Remove trailing question mark and punctuation
        clean = re.sub(r"[?!.,]+$", "", clean).strip()
        # Iteratively strip conversational lead-ins
        changed = True
        while changed:
            changed = False
            for pattern in [
                r"^(can you |could you |please |kindly )+",
                r"^(tell me |explain |describe |let me know |give me )+",
                r"^(i want to know |do you know )+",
            ]:
                new_clean = re.sub(pattern, "", clean, flags=re.IGNORECASE).strip()
                if new_clean != clean and len(new_clean) >= 4:
                    clean = new_clean
                    changed = True

        # Coreference resolution for pronouns in search query
        if prior_context and re.search(r"\b(it|its|it's|this|that|these)\b", clean, flags=re.IGNORECASE):
            prior_clean = self.normalize_query(prior_context)
            if prior_clean:
                clean = re.sub(r"\b(its|it's)\b", f"{prior_clean}'s", clean, flags=re.IGNORECASE)
                clean = re.sub(r"\b(it|this|that)\b", prior_clean, flags=re.IGNORECASE)

        return clean.strip() or text.strip()

    def route(
        self,
        question: QuestionEvent | str,
        prior_context: str | None = None,
    ) -> FreshnessDecision:
        """Analyze a question transcript and produce a structured FreshnessDecision."""
        t_start = time.time()
        raw_text = question.transcript if isinstance(question, QuestionEvent) else question
        transcript = raw_text.strip()

        if not transcript:
            return FreshnessDecision(
                requires_search=False,
                reason="empty_question",
                confidence=1.0,
                query="",
                category="static_technical",
                decision_latency_ms=(time.time() - t_start) * 1000,
            )

        if not self.enabled:
            return FreshnessDecision(
                requires_search=False,
                reason="router_disabled",
                confidence=1.0,
                query=raw_text,
                category="static_technical",
                decision_latency_ms=(time.time() - t_start) * 1000,
            )

        lower_t = transcript.lower()

        # 1. Check for temporal / fresh patterns first if there's explicit temporal keyword
        has_temporal_keyword = bool(
            re.search(
                r"\b(current|currently|latest|newest|recent|recently|today|now|right now|this week|this month|in 2026|in 2025|earnings|stock price)\b",
                lower_t,
            )
        )

        # 2. Check for static CS concepts
        for pattern in STATIC_CS_PATTERNS:
            if re.search(pattern, lower_t):
                # If question explicitly has strong temporal markers like "in 2026" or "latest version of python"
                if not has_temporal_keyword:
                    latency = (time.time() - t_start) * 1000
                    logger.debug(
                        f"Router classified as static CS concept: '{transcript}' (requires_search=False)"
                    )
                    return FreshnessDecision(
                        requires_search=False,
                        reason="static_cs_concept",
                        confidence=0.99,
                        query=raw_text,
                        category="static_technical",
                        decision_latency_ms=latency,
                    )

        # 3. Evaluate against specific temporal patterns
        for pattern, category, confidence in TEMPORAL_PATTERNS:
            if re.search(pattern, lower_t):
                normalized_q = self.normalize_query(raw_text, prior_context=prior_context)
                latency = (time.time() - t_start) * 1000
                logger.info(
                    f"Router identified freshness need: category='{category}', query='{normalized_q}'"
                )
                return FreshnessDecision(
                    requires_search=True,
                    reason=f"temporal_intent_{category}",
                    confidence=confidence,
                    query=normalized_q,
                    category=category,
                    decision_latency_ms=latency,
                )

        # 4. Default fallback: No search needed for general technical interview concepts
        latency = (time.time() - t_start) * 1000
        return FreshnessDecision(
            requires_search=False,
            reason="no_temporal_intent",
            confidence=0.92,
            query=raw_text,
            category="static_technical",
            decision_latency_ms=latency,
        )
