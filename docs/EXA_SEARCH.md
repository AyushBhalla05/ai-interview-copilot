# STEP 8 — FRESHNESS ROUTER & EXA WEB SEARCH

## Overview

The Freshness Router & Exa Web Search subsystem enables the real-time interview preparation pipeline to dynamically determine whether an incoming candidate/interviewer question requires fresh, real-time external information or whether it should be served directly by the foundational NVIDIA LLM (`z-ai/glm-5.3-flash`).

```
                    QuestionEvent (T0)
                           │
                    Freshness Router (T1)
                           │
            ┌──────────────┴──────────────┐
            ▼                             ▼
       [NO SEARCH]                   [YES SEARCH]
            │                             │
            │                      Exa Search (T2)
            │                             │
            │                     Results Normalized (T3, T4)
            │                             │
            └──────────────┬──────────────┘
                           ▼
                 NVIDIA LLM (T5)
                           │
                 Streaming Answer (T6)
```

---

## 1. Freshness Router

### Design Principles
- **Deterministic & Zero Extra LLM Calls:** Avoids latency penalties by executing deterministic lexical, syntactic, and structural classification instead of spawning an LLM classifier.
- **Static CS Concept Guard:** Questions asking for foundational computer science, software engineering, databases, networking, or algorithms concepts are guaranteed not to search (e.g. polymorphism, normalization, inheritance, TCP vs UDP, garbage collection).
- **Temporal & Current Signal Detection:** Accurately detects explicit temporal markers (`current`, `latest`, `recent`, `today`, `now`, `this week/month/year`, `stock price`, `earnings`, `rankings`, `office holder`, `released`).
- **Conversational Filler Normalization:** Cleans leading conversational filler words (`"can you tell me"`, `"what is"`, `"please explain"`) to build an optimized search query.

### Decision Contract (`FreshnessDecision`)
```python
@dataclass(frozen=True)
class FreshnessDecision:
    requires_search: bool
    reason: str
    confidence: float
    normalized_query: str
    decision_latency_ms: float = 0.0
```

---

## 2. Exa Search Integration

### API Specification
- **Provider:** Exa (`https://api.exa.ai/search`)
- **Transport:** HTTP REST POST via `httpx.AsyncClient`
- **Authentication:** `x-api-key` header sourced securely from `EXA_API_KEY` (never logged, never exposed in exceptions or payloads).
- **Limits:** Max 10 results by default (configured via `EXA_MAX_RESULTS`).
- **Authoritative Source Preferencing:** Domains such as `.gov`, `.edu`, `docs.*`, and official vendor portals (`nvidia.com`, `python.org`, `github.com`, etc.) are tagged `is_authoritative = True`.

### Internal Normalized Model (`SearchResult`)
```python
@dataclass(frozen=True)
class SearchResult:
    title: str
    url: str
    snippet: str
    domain: str
    published_date: str | None = None
    relevance_score: float | None = None
    is_authoritative: bool = False
```

---

## 3. Grounded Context & Anti-Hallucination Safety

When `requires_search=True`:
1. Search results are injected as structured context into the system prompt.
2. The LLM is strictly instructed to ground facts in the verified search snippets.
3. If search fails (timeout, network error, authentication failure, or empty results), the system injects an explicit safety directive:
   > *"Web search for current information was attempted but failed/returned no results. Do NOT fabricate or guess current facts. Clearly inform the candidate that real-time information could not be verified."*

---

## 4. Cancellation & Stale-Search Protection

- If a new question arrives or a session ends while Exa search is in-flight, `cancel_search(session_id, question_id)` marks the active query as cancelled.
- If cancelled, search results are discarded immediately and are never forwarded to the LLM or subsequent questions.

---

## 5. Latency Instrumentation

The pipeline captures microsecond-accurate monotonic timestamps:
- **T0:** `QuestionEvent` received
- **T1:** Freshness routing completed (`decision_latency_ms`)
- **T2:** Search request dispatched to Exa
- **T3 / T4:** Search response received and normalized (`search_latency_ms`)
- **T5:** LLM generation started with search-augmented context
- **T6:** First answer chunk streamed (TTFT)

---

## 6. Error Handling Matrix

| Error Condition | Exception Class | System Action |
|---|---|---|
| Missing / unset `EXA_API_KEY` | `SearchConfigurationError` | LLM prompted with verification failure warning; does not crash |
| Invalid API key (HTTP 401/403) | `SearchAuthenticationError` | Secret masked in error log; LLM informed of verification failure |
| Rate Limit (HTTP 429) | `SearchRateLimitError` | Logged with retry guidance; LLM informed of verification failure |
| HTTP Timeout (>10.0s) | `SearchTimeoutError` | Query aborted cleanly; LLM informed of verification failure |
| Provider / 5xx error | `SearchProviderError` | Error captured; fallback safety context injected |
| Obsolete / Superseded Question | `SearchCancelledError` | Discarded silently; zero downstream processing |
