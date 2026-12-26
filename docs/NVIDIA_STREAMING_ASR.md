# NVIDIA Streaming ASR Architecture & Integration

**Project:** Real-Time AI Interview Preparation System  
**Step:** 4 — NVIDIA Streaming ASR  
**Status:** IMPLEMENTED & VALIDATED  

---

## 1. Objective & Scope

Step 4 implements the **Streaming Automatic Speech Recognition (ASR)** layer directly consuming audio frames from the Step 3 `AudioSource` abstraction and exposing incremental transcription events (`PARTIAL` and `FINAL`) to downstream pipeline layers.

```text
Microphone (Step 3)
        ↓
AudioSource (AudioFrame: 16kHz Mono 16-bit PCM, 50ms)
        ↓
NVIDIA Streaming ASR (Step 4)
        ├── Partial Transcript Events (Interim)
        └── Final Transcript Events (Committed)
        ↓
[Step 5: NVIDIA EOU / Turn Detection]
```

---

## 2. NVIDIA Streaming ASR Specifications

- **Service Protocol:** gRPC streaming audio chunk transport over TLS.
- **Service Endpoint:** `grpc.nvcf.nvidia.com:443` (NVIDIA NVCF Cloud Riva/Nemotron endpoint).
- **Model Identifier:** `nemotron-asr-streaming`
- **NVCF Function ID:** `bb0837de-8c7b-481f-9ec8-ef5663e9c1fa` (Matched deployment pair for hosted Nemotron streaming ASR).
- **Pipecat Driver:** `pipecat-ai[nvidia]` (`pipecat.services.nvidia.stt.NvidiaSTTService`).
- **Audio Ingestion Format:**
  - **Sample Rate:** 16,000 Hz
  - **Channels:** 1 (Mono)
  - **Sample Format:** 16-bit Signed Linear PCM (`pcm_s16le`)
  - **Chunk Size:** 50 ms (800 samples = 1,600 bytes)

---

## 3. Transcript Event Model

Every transcription output is emitted as an immutable `TranscriptEvent`:

```python
@dataclass(frozen=True)
class TranscriptEvent:
    text: str
    type: TranscriptType  # PARTIAL or FINAL
    is_final: bool
    session_id: str
    stream_id: str
    utterance_id: str
    timestamp: float  # High-resolution time.perf_counter()
    confidence: float | None = None
    capture_timestamp: float | None = None
    raw_metadata: dict[str, Any] = field(default_factory=dict)
```

### Latency Measurement & Classification

To ensure rigorous performance reporting without misleading claims, latency is classified into two distinct metrics:

1. **Local Pipeline Transport Latency (Measured Offline):**
   $$\text{Latency}_{\text{local}} = (T_{\text{event\_emitted}} - T_{\text{capture}}) \times 1000 \text{ ms}$$
   *Measures in-memory frame ingestion, queue dispatch, and event propagation (< 0.10 ms).*

2. **NVIDIA Cloud ASR Inference Latency (Measured with Live API Key):**
   $$\text{Latency}_{\text{cloud}} = (T_{\text{cloud\_transcript\_received}} - T_{\text{capture}}) \times 1000 \text{ ms}$$
   *Requires valid `NVIDIA_API_KEY`. When unconfigured, cloud latency is explicitly reported as **NOT MEASURED**.*

---

## 4. Stale Event & Session Protection

To prevent delayed transcript events from previous utterances or reconnections from contaminating the current interview question:
- Every active session generates a unique `session_id` and `stream_id`.
- The `stream_transcripts()` async generator automatically validates `event.stream_id == self._stream_id` and discards mismatched events.

---

## 5. Lifecycle Management

The service transitions through explicit lifecycle states:

```text
DISCONNECTED ──> CONNECTING ──> CONNECTED ──> STREAMING ──> STOPPING ──> STOPPED
     │                                                                      │
     └───────────────────────────────> ERROR <──────────────────────────────┘
```

---

## 6. Diagnostic CLI

Run the streaming ASR diagnostic at any time:

```bash
python scripts/check_asr.py
```

---

## 7. Step 5 Handoff Contract

The ASR layer exposes an asynchronous stream of `TranscriptEvent` objects:

```python
async for event in asr_service.stream_transcripts():
    if event.is_final:
        # Step 5: Evaluate turn completion / EOU
        await eou_detector.evaluate(event)
```
