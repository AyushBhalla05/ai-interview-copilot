# Step 7: NVIDIA LLM Integration

## 1. Overview

The **NVIDIA LLM Integration Layer** (Step 7) consumes finalized, immutable `QuestionEvent`s produced by Step 6 (Question + Session Handling) and generates real-time, low-latency streaming answer chunks (`AnswerChunkEvent`) using NVIDIA's hosted NIM endpoints with the approved `z-ai/glm-5.3-flash` model.

```text
Microphone
    ↓ (Step 3: 16kHz Mono PCM)
Streaming ASR
    ↓ (Step 4: TranscriptEvent)
Turn Detection / EOU
    ↓ (Step 5: TurnEvent)
Question & Session Handling
    ↓ (Step 6: QuestionEvent)
NVIDIA LLM (Step 7: THIS STEP)
    ↓
Streaming Answer Events (AnswerChunkEvent)
```

---

## 2. NVIDIA Configuration & Endpoint

- **Base URL:** `https://integrate.api.nvidia.com/v1` (OpenAI-compatible chat completion API)
- **Model:** `z-ai/glm-5.3-flash`
- **Protocol:** Server-Sent Events (SSE) streaming (`stream=True`)
- **Authentication:** `NVIDIA_API_KEY` (strictly sourced from environment variables; never logged or serialized)
- **Default Temperature:** `0.2` (deterministic interview practice)
- **Default Max Tokens:** `1024`

---

## 3. Architecture & Domain Models

### 3.1 LLM Provider Interface (`src/app/llm/base.py`)

`LLMProvider` extends `QuestionConsumer` to establish an isolated contract:

```python
class LLMProvider(QuestionConsumer, ABC):
    @abstractmethod
    async def generate_stream(
        self,
        question_event: QuestionEvent,
        question_history: list[QuestionEvent] | None = None,
    ) -> AsyncIterator[AnswerChunkEvent]:
        """Generate a stream of answer chunk events for a single question."""
        ...

    @abstractmethod
    def cancel_generation(self, session_id: str, question_id: str | None = None) -> None:
        """Cancel ongoing generation for a session or question."""
        ...
```

### 3.2 Streaming Answer Event (`AnswerChunkEvent`)

Each streamed token/word is encapsulated in an immutable `AnswerChunkEvent`:

- `session_id`: ID of the interview session.
- `question_id`: ID of the question being answered.
- `chunk_id`: Unique chunk identifier (`chunk_<question_id>_<seq>`).
- `sequence_number`: Monotonic 1-based integer for stream ordering.
- `delta`: Incremental text payload.
- `is_final`: Boolean indicating whether this chunk concludes the response.
- `finish_reason`: Termination reason (`stop`, `length`, or `cancelled`).
- `timestamp`: Generation timestamp.
- `time_to_first_token_ms`: Time from request start ($T_1$) to first usable token ($T_2$).
- `total_generation_time_ms`: Total generation duration ($T_3 - T_1$).

---

## 4. Prompt Engineering & Role Context

[`PromptBuilder`](file:///c:/Users/Ayush/OneDrive/Desktop/intervie/src/app/llm/prompt.py) structures messages deterministically:
1. **System Persona:** Expert technical interview coach emphasizing structured, direct, concise spoken delivery without meta filler or hallucinations.
2. **Target Job Role Injection:** Injects candidate job role (e.g. *Senior Distributed Systems Engineer*) when present in `QuestionEvent.job_role`.
3. **Recent Interview Context:** Appends up to the last 3 prior questions from `question_history` for interview continuity.
4. **User Question:** Exact verbatim transcript from `QuestionEvent.transcript`.

---

## 5. Reasoning & Thinking Tag Stripping

NVIDIA NIM models such as `z-ai/glm-5.3-flash` and reasoning models may emit thinking tokens in `choice.delta.reasoning_content` or enclosed in `<think>...</think>` tags in `choice.delta.content`.
- The `NvidiaLLMService` parses incoming deltas and discards `reasoning_content`.
- Any `<think>` blocks in content are filtered out so that internal reasoning is never emitted to the user as spoken answer text.

---

## 6. Cancellation & Stale Stream Protection

- When a new `QuestionEvent` arrives for an active session or `cancel_generation(session_id, question_id)` is invoked, `NvidiaLLMService` sets the cancellation flag.
- The active generator detects cancellation, terminates the upstream stream loop immediately, and emits a final `AnswerChunkEvent` with `finish_reason="cancelled"` and `is_final=True`.
- Stale responses from old questions are prevented from bleeding into subsequent interview questions.

---

## 7. Error Handling & Secret Protection

Explicit domain exceptions are mapped from upstream HTTP/SDK errors:
- `LLMConfigurationError`: Missing API key or invalid endpoint.
- `LLMAuthenticationError`: 401 / Invalid API key.
- `LLMTimeoutError`: Request timed out.
- `LLMProviderError`: 5xx upstream failure.
- `LLMCancelledError`: In-flight task cancelled.

**Secret Protection Policy:**
- `LLMConfig.sanitize_for_log()` masks `api_key`.
- Exception messages and log statements strip raw Authorization headers and API keys.

---

## 8. Latency Instrumentation

- $T_0$: Finalized `QuestionEvent` timestamp.
- $T_1$: LLM request initiated (`time.time()`).
- $T_2$: First content delta chunk received $\rightarrow \text{TTFT} = (T_2 - T_1) \times 1000\text{ ms}$.
- $T_3$: Stream completed with final chunk $\rightarrow \text{Total} = (T_3 - T_1) \times 1000\text{ ms}$.
- Local processing latency is recorded accurately without fabricating synthetic benchmarks.
