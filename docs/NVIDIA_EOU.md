# NVIDIA Streaming ASR Turn Detection & Pipecat Turn-Taking Architecture

**Project:** Real-Time AI Interview Preparation System  
**Step:** 5 — NVIDIA End-of-Utterance (EOU) / Turn Detection  
**Status:** AUDITED & VERIFIED  

---

## 1. Objective & Scope

Step 5 implements the **Turn Detection / End-of-Utterance (EOU) layer** positioned directly between the Step 4 Streaming ASR engine and downstream question/session orchestration (Step 6).

The goal of this layer is:

> **Reliably determine when the interviewer has finished speaking and the current utterance/question is complete and ready for processing, using official hosted Riva ASR streaming endpointing and Pipecat turn-taking strategy.**

```text
Interviewer Voice
      ↓
Step 3 Realtime Audio (AudioFrame: 16kHz Mono 16-bit PCM, 50ms)
      ↓
Step 4 NVIDIA Streaming ASR (Hosted Riva Streaming ASR via NVCF)
      ├── Partial Transcript Events (Interim)
      └── Final Transcript Events (is_final=True)
      ↓
Step 5 Turn Detection Layer (NvidiaTurnDetector)
      ├── Turn Lifecycle Tracking (IDLE -> SPEAKING -> UPDATING -> TURN_COMPLETE)
      ├── Duplicate EOU & Stale Stream Filtering
      ├── Interruption & Barge-in Handling
      └── Downstream Transcript Validity Filtering
      ↓
TurnEvent (TURN COMPLETE)
      ↓
[Step 6: Question Processing + Session Context]
```

---

## 2. Official Architecture & Turn-Taking Ownership

### Authoritative Turn Owner: `SpeechTimeoutUserTurnStopStrategy`

In Pipecat's hosted NVIDIA STT stack, the production turn boundary is owned by **`SpeechTimeoutUserTurnStopStrategy`**:

1. **VAD Participation:** Voice Activity Detection (VAD) detects speech start (`VADUserStartedSpeakingFrame`) and speech stop (`VADUserStoppedSpeakingFrame`).
2. **Dual-Timer Policy:**
   - **`user_speech_timeout` (default 0.6s):** Acts as the policy floor representing the conversational window in which a user might pause before resuming speech.
   - **`stt_timeout`:** Acts as the STT latency safety net, which is short-circuited as soon as the ASR engine delivers a finalized transcript chunk (`finalized=True`).
3. **Turn Stop Trigger:** The user turn is stopped only when both timers have finished and at least one non-empty transcript has been received.

### Role of `NvidiaTurnDetector`

`NvidiaTurnDetector` is the **application domain adapter and normalization layer**. It:

- Interfaces with the official `SpeechTimeoutUserTurnStopStrategy`
- Tracks the conversational lifecycle state machine (`IDLE` -> `SPEAKING` -> `TRANSCRIPT_UPDATING` -> `EOU_DETECTED` -> `TURN_COMPLETE`)
- Prevents duplicate turn event emissions (guaranteeing exactly one `TurnEvent` per interviewer utterance)
- Enforces strict stream and session generation isolation (stale event discarding)
- Handles interruptions / barge-in gracefully
- Applies downstream transcript validity filtering (minimum word and character count thresholds)
- Measures and reports high-resolution latency instrumentation

### Why `is_final=True` is NOT Independently Treated as Semantic EOU

In hosted streaming ASR (Riva / NVCF), `is_final=True` signals an **acoustic segment boundary** emitted by the recognition engine, not conversational completion. A speaker may pause naturally between clauses or phrases, producing multiple consecutive finalized chunks within a single question.

Treating `is_final=True` independently as semantic EOU causes premature turn cutoffs. The official Pipecat `SpeechTimeoutUserTurnStopStrategy` coordinates VAD speech stop and STT finalization with `user_speech_timeout` to establish the authoritative conversational turn boundary.

### Hosted Riva STT Endpointing vs Local NeMo Models

- **Hosted NVCF Path (Selected Architecture):** In NVIDIA hosted NVCF (NVIDIA Cloud Functions) / Riva gRPC, speech recognition is hosted as Riva Streaming ASR. Turn endpointing is coordinated by Pipecat's `SpeechTimeoutUserTurnStopStrategy` on top of Riva streaming recognize events.
- **No Standalone Hosted EOU Endpoint:** In the hosted NVCF environment, there is no separate standalone endpoint or model named `nemotron-eou`. The previous reference to function ID `1597a317-4aa7-404f-b6e5-aa67b6fb9552` and `nemotron-eou` has been audited and removed.
- **Local NeMo Models:** Local models such as `nvidia/parakeet_realtime_eou_120m-v1` incorporate special `<eou>` / `<eob>` tokens for on-device/local ASR pipelines. Because this project selected hosted inference to accommodate client hardware constraints (e.g. 4GB VRAM), turn detection leverages hosted Riva ASR streaming endpointing and Pipecat turn-taking orchestration.
- **Transcript Validity Filtering:** Minimum word counts and non-empty checks are designated strictly as **downstream transcript validity and noise filters**, rather than an AI semantic EOU model.

---

## 3. Turn Event Model

Every completed speaker turn is emitted as an immutable `TurnEvent`:

```python
@dataclass(frozen=True)
class TurnEvent:
    transcript: str
    session_id: str
    stream_id: str
    utterance_id: str
    start_timestamp: float
    eou_timestamp: float
    final_timestamp: float | None = None
    duration: float = 0.0
    confidence: float | None = None
    is_complete: bool = True
    source: str = "nvidia_asr_turn_detector"
    raw_metadata: dict[str, Any] = field(default_factory=dict)
```

### High-Resolution Latency Tracking

The `TurnEvent` provides granular timing metrics:

- **`latency_to_eou_ms`**: Elapsed time from speech start proxy to EOU detection.
- **`emission_latency_ms`**: In-memory dispatch latency from EOU detection to downstream consumption (< 0.1ms).

---

## 4. Turn Lifecycle State Machine

The turn detector transitions through a deterministic state machine:

```text
       ┌───────────┐
       │   IDLE    │ ◄─────────────────────────┐
       └─────┬─────┘                           │
             │ Initial PARTIAL                 │
             ▼                                 │
       ┌───────────┐                           │
       │ SPEAKING  │                           │
       └─────┬─────┘                           │
             │ Progressive PARTIALs            │
             ▼                                 │
┌──────────────────────────┐                   │
│   TRANSCRIPT_UPDATING    │                   │
└────────────┬─────────────┘                   │
             │ Riva ASR Endpoint (is_final)    │
             ▼                                 │
     ┌───────────────┐                         │
     │ EOU_DETECTED  │                         │
     └───────┬───────┘                         │
             │ Valid Non-Empty Transcript      │
             ▼                                 │
     ┌───────────────┐                         │
     │ TURN_COMPLETE ├─────────────────────────┘
     └───────────────┘ Emits exactly 1 TurnEvent
```

---

## 5. Event Ordering & Robustness Guarantees

1. **FINAL → EOU:** Final transcript is buffered; endpoint commit triggers `TurnEvent`.
2. **EOU → FINAL:** Endpoint signal latched; arrival of authoritative final text commits the turn.
3. **PARTIAL → EOU → FINAL:** Interim text buffered progressively; final transcript commits turn cleanly.
4. **Duplicate EOU Protection:** Emits exactly **one** `TurnEvent` per utterance ID.
5. **Stale Stream Isolation:** Discards delayed events belonging to superseded stream IDs.
6. **Interruption / Barge-in:** When new speech begins with a new utterance ID before the prior turn is committed, the previous uncommitted buffer is discarded and the new turn begins immediately.
7. **Empty / Noise Turn Filtering:** Discards empty strings, pure whitespace, or sub-threshold acoustic noise (< `min_words`).

---

## 6. Diagnostic Tooling

Run the turn detection diagnostic CLI at any time:

```bash
python scripts/check_eou.py
```

---

## 7. Step 6 Handoff Contract

Step 6 (Question Processing & Session Context) consumes `TurnEvent` objects from the detector's stream:

```python
async for turn_event in eou_detector.stream_turns(asr_service.stream_transcripts()):
    if turn_event.is_complete:
        # Step 6: Process question & attach session context
        await question_processor.process_turn(turn_event)
```
