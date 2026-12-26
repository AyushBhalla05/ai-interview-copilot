# Real-Time AI Interview — Realtime UI + End-to-End Streaming

## Overview

Step 9 introduces the authoritative realtime streaming frontend for the **Real-Time AI Interview Preparation System**. The frontend connects to the backend FastAPI WebSocket pipeline (`/ws` and `/ws/{session_id}`), displaying:

1. **Connection & Session State** (CONNECTING, LISTENING, QUESTION, ANSWER, ENDED, RECONNECTING, ERROR)
2. **Authoritative Question Display** (Rendered upon `QUESTION_FINAL` from Step 6 Question Handling)
3. **Streaming AI Answer** (Progressive token delta rendering upon `ANSWER_CHUNK` with strict sequence indexing)
4. **Verified Source Metadata** (Exa Search references with clickable links and authoritative publisher badges)
5. **Session Controls & Error Handling** (Start/End Session, reconnect with bounded exponential backoff, zero-leakage security)

---

## Architecture & Data Flow

```text
Microphone (Browser or Backend)
      ↓
AudioSource (Step 3)
      ↓
NVIDIA Streaming ASR (Step 4)
      ↓
SpeechTimeout EOU / Turn Detector (Step 5)
      ↓
QuestionSessionService (Step 6)
      ↓
FreshnessRouter (Step 8)
      ├── No Search ──────────────┐
      │                           ↓
      └── Search → Exa Search → NVIDIA LLM (Step 7/8)
                                  ↓
                           RealtimePipelineAdapter (Step 9)
                                  ↓
                             WebSocket
                                  ↓
                   React 19 + TypeScript Frontend
```

---

## Frontend Stack

- **Framework**: React 19 + TypeScript
- **Bundler / Dev Server**: Vite 6 / 8
- **Styling**: Tailwind CSS v4 (`@tailwindcss/vite`)
- **Testing**: Vitest + Testing Library React + jsdom

---

## Event Protocol Contract

### Backend $\rightarrow$ Frontend Events (`RealtimeEvent`)

| Event Type | Description | Key Payload Fields |
|---|---|---|
| `SESSION_CONNECTED` | Initial WebSocket connection handshake | `client_id`, `session_id`, `timestamp` |
| `SESSION_STARTED` | Session created & initialized | `session_id`, `job_role`, `timestamp` |
| `SESSION_ENDED` | Session ended by user or server | `session_id`, `timestamp` |
| `LISTENING_STARTED` | ASR listening active | `session_id`, `timestamp` |
| `LISTENING_STOPPED` | ASR listening paused | `session_id`, `timestamp` |
| `QUESTION_PARTIAL` | Intermediate live transcription | `session_id`, `transcript`, `confidence` |
| `QUESTION_FINAL` | Authoritative interview question | `session_id`, `question_id`, `transcript`, `sequence_number` |
| `SEARCH_STARTED` | Web search initiated for temporal query | `session_id`, `query`, `timestamp` |
| `SEARCH_COMPLETED` | Web search completed | `session_id`, `num_results`, `timestamp` |
| `ANSWER_STARTED` | LLM generation commenced | `session_id`, `question_id`, `timestamp` |
| `ANSWER_CHUNK` | Progressive answer token delta | `session_id`, `question_id`, `chunk`, `sequence_number`, `is_final`, `source_metadata` |
| `ANSWER_COMPLETED` | Complete LLM answer synthesized | `session_id`, `question_id`, `full_answer`, `sources`, `ttft_ms`, `total_latency_ms` |
| `ERROR` | User-safe error notification | `error_code`, `message`, `session_id`, `timestamp` |

### Frontend $\rightarrow$ Backend Actions (`ClientMessage`)

| Action | Description | Payload Fields |
|---|---|---|
| `START_SESSION` | Initialize new interview session | `job_role` (optional: `session_id`) |
| `END_SESSION` | Terminate active interview session | `session_id` |
| `START_LISTENING`| Resume ASR processing | `session_id` |
| `STOP_LISTENING` | Pause ASR processing | `session_id` |
| `SUBMIT_QUESTION`| Submit question transcript | `session_id`, `transcript` |
| `PING` | Keep-alive heartbeat | `session_id` |

---

## Streaming Answer Ingestion & Deduplication Rules

The frontend custom hook (`useInterviewSession`) enforces the following invariants:

1. **Monotonic Sequence Indexing**: Chunks are processed only if `sequence_number > lastSequenceNumber`.
2. **Duplicate Chunk Rejection**: Chunks with previously seen sequence numbers are safely ignored.
3. **Stale Answer Rejection**: Chunks belonging to mismatched `question_id` or prior sessions are rejected.
4. **Immediate Delta Rendering**: Each valid chunk is immediately concatenated to `state.answerText` without blocking.
5. **Clean Slate on New Question**: Upon receiving a new `QUESTION_FINAL`, previous answer text and sources are reset.

---

## Security Boundary

- **Zero Secrets in Frontend**: Neither `NVIDIA_API_KEY`, `EXA_API_KEY`, nor internal tokens exist in the frontend code, environment variables, or build bundle.
- **Backend Error Masking**: Unhandled server exceptions or API error details are logged server-side and mapped to generic client-safe messages (`"An unexpected server error occurred"`).

---

## How to Run

### Backend

```bash
# Activate virtual environment
.venv\Scripts\activate

# Start backend dev server
uvicorn src.app.main:app --reload --host 127.0.0.1 --port 8000
```

### Frontend

```bash
cd frontend

# Install dependencies
npm install

# Start development server
npm run dev

# Run frontend tests
npm run test

# Build production bundle
npm run build
```
