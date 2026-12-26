# Real-Time AI Interview Preparation System — Architecture & Foundation

## Current Status: STEP 1 — PROJECT FOUNDATION

This document summarizes the modular structure established in Step 1 to support the canonical NVIDIA-centric streaming architecture defined in `architecture.md`.

---

## Canonical Pipeline Flow

```text
Interviewer Voice
      ↓
NVIDIA Streaming ASR (src/app/asr)
      ↓
NVIDIA EOU / Turn Detection (src/app/eou)
      ↓
Question Processor (src/app/question)
      ↓
Freshness Router (src/app/search)
   ↙              ↘
Normal          Current/Latest
Question         Information
  ↓                ↓
NVIDIA LLM       Fast Web Search
(src/app/llm)      ↓
                 NVIDIA LLM
        ↘         ↙
        Streaming Answer (src/app/streaming)
               ↓
        Realtime UI
```

---

## Package Directory Mapping

| Directory | Responsibility | Planned Implementation Step |
|---|---|---|
| `src/app/config/` | Centralized settings (`BaseSettings`) and environment parsing | Step 1 (Complete) |
| `src/app/logging/` | Structured logging and high-resolution `PipelineTimer` | Step 1 (Complete) |
| `src/app/api/` | FastAPI routes (`/health`, `/`) | Step 1 (Complete) |
| `src/app/audio/` | Realtime audio capture & transport | Step 3 |
| `src/app/asr/` | NVIDIA Streaming ASR integration | Step 4 |
| `src/app/eou/` | NVIDIA End-of-Utterance / Turn Detection | Step 5 |
| `src/app/question/` | Question normalization & transcript processing | Step 6 |
| `src/app/session/` | Session context and job role management | Step 6 |
| `src/app/llm/` | NVIDIA LLM / NIM streaming inference | Step 7 |
| `src/app/search/` | Freshness decision & fast web search | Step 8 |
| `src/app/pipeline/` | Pipeline orchestration & state synchronization | Steps 7–9 |
| `src/app/streaming/` | Streaming answer transport & stale response cancellation | Step 9 |
| `src/app/observability/` | End-to-end latency and metrics tracking | Step 10 |

---

## Authoritative Project References

- **Rules & Non-Negotiables:** `rules.md`
- **Approved Architecture:** `architecture.md`
- **Implementation Tracker:** `progress.md`
