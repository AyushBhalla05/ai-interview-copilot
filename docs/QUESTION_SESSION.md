# Question & Session Handling Architecture

**Project:** Real-Time AI Interview Preparation System  
**Step:** 6 — Question + Session Handling  
**Status:** IMPLEMENTED & VALIDATED  

---

## 1. Objective & Scope

Step 6 implements the **Question & Session Handling layer** positioned directly between the Step 5 Turn Detection engine and downstream LLM answer generation (Step 7).

The goal of this layer is:

> **Transform validated speaker turn events (`TurnEvent`) into structured, immutable, sequentially ordered question events (`QuestionEvent`) tied to an active interview session, without modifying or paraphrasing the transcript.**

```text
Microphone
    ↓
VAD
    ↓
Step 4 NVIDIA Streaming ASR
    ↓
Step 5 Pipecat SpeechTimeoutUserTurnStopStrategy
    ↓
TurnEvent (TURN_COMPLETE)
    ↓
Step 6 QuestionSessionService
    ├── Session Lifecycle (CREATED -> ACTIVE -> ENDED)
    ├── Duplicate Utterance Protection
    ├── Stale Session & Session Mismatch Isolation
    ├── Monotonic Sequence Numbering
    └── Ordered In-Memory Question History
    ↓
QuestionEvent
    ↓
[Step 7: NVIDIA LLM Streaming Answer Engine]
```

---

## 2. Session Domain Model & Lifecycle

The session model provides an in-memory lifecycle container for practice interviews:

```python
@dataclass
class Session:
    session_id: str
    created_at: float
    status: SessionStatus  # CREATED -> ACTIVE -> ENDED
    job_role: str | None = None
    question_count: int = 0
    current_question_id: str | None = None
    started_at: float | None = None
    ended_at: float | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
```

### Deterministic Lifecycle State Transitions

- **`create_session(session_id, job_role)`**: Initializes session in `CREATED` (or `ACTIVE` if `auto_start=True`).
- **`start_session(session_id)`**: Transitions `CREATED` $\rightarrow$ `ACTIVE`. (Raises `InvalidSessionTransitionError` if session is already `ENDED`).
- **`end_session(session_id)`**: Transitions `ACTIVE` $\rightarrow$ `ENDED`.
- **`get_active_session()`**: Returns the currently active session.

---

## 3. Question Domain Model

Every interviewer question is emitted as an immutable `QuestionEvent`:

```python
@dataclass(frozen=True)
class QuestionEvent:
    session_id: str
    question_id: str
    utterance_id: str
    stream_id: str
    transcript: str
    timestamp: float
    sequence_number: int
    duration: float = 0.0
    confidence: float | None = None
    job_role: str | None = None
    raw_metadata: dict[str, Any] = field(default_factory=dict)
```

---

## 4. TurnEvent $\rightarrow$ QuestionEvent Transformation Rules

1. **Active Session Verification:** Rejects events if no active session exists (`SessionNotFoundError`) or if the session is not `ACTIVE` (`SessionNotActiveError` / `SessionAlreadyEndedError`).
2. **Session Mismatch Protection:** Rejects events whose `session_id` does not match the active session (`SessionMismatchError`).
3. **Duplicate Protection:** Tracks processed `utterance_id`s per session; duplicate arrivals are safely ignored without generating duplicate questions.
4. **Empty Transcript Filtering:** Discards empty or whitespace-only transcripts.
5. **Exact Transcript Preservation:** The transcript text is validated and preserved verbatim without semantic rewriting or paraphrasing.
6. **Monotonic Sequencing:** Assigns sequential IDs `q_<session_prefix>_<sequence>` and increments session `question_count`.
7. **History Preservation:** Maintains an ordered, read-only question history for context assembly.

---

## 5. Step 7 Interface Boundary

Downstream components (Step 7 NVIDIA LLM) consume `QuestionEvent` objects via the abstract [`QuestionConsumer`](file:///c:/Users/Ayush/OneDrive/Desktop/intervie/src/app/question/base.py) boundary:

```python
class QuestionConsumer(ABC):
    @abstractmethod
    async def process_question(self, question_event: QuestionEvent) -> None: ...

    @abstractmethod
    async def stream_questions(
        self, question_stream: AsyncIterator[QuestionEvent]
    ) -> AsyncIterator[Any]: ...
```

Step 7 remains completely decoupled from session storage and audio transcription details.

---

## 6. Diagnostic Tooling

Run the question and session diagnostic CLI:

```bash
python scripts/check_session.py
```
