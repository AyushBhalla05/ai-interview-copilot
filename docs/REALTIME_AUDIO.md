# Realtime Audio Input Architecture

**Project:** Real-Time AI Interview Preparation System  
**Step:** 3 — Realtime Audio Input  
**Status:** IMPLEMENTED & VERIFIED  

---

## 1. Overview & Architectural Boundary

The realtime audio input module captures live speech from the interviewer via physical microphone and streams raw, incremental audio frames into the application pipeline.

### Architectural Boundary

```text
[Interviewer Voice]
        ↓
  Microphone Hardware
        ↓
MicrophoneAudioSource (PortAudio / sounddevice)
        ↓
Bounded Queue (Async Ring Buffer / Drop-Oldest Policy)
        ↓
AudioFrame Stream (16 kHz, 16-bit Mono PCM, 50ms Chunks)
        ↓
[Step 4: NVIDIA Streaming ASR / NvidiaSTTService]
```

**Key Architectural Rules:**
1. **Separation of Concerns:** The audio module knows nothing about ASR models, prompts, questions, LLMs, or web search.
2. **Streaming-First:** Audio is never written to disk or recorded as full-session files before processing.
3. **No Unbounded Memory:** Queues are bounded to avoid memory growth or stale audio latency buildup.

---

## 2. Audio Format Specification

The audio format strictly adheres to the official input standard required by NVIDIA Riva and Nemotron Streaming ASR:

| Attribute | Specification | Justification |
|---|---|---|
| **Sample Rate** | 16,000 Hz (16 kHz) | NVIDIA Riva / Nemotron STT standard rate |
| **Channels** | 1 (Mono) | Single-speaker speech recognition standard |
| **Bit Depth** | 16-bit Signed Integer (`int16` / `pcm_s16le`) | Linear PCM standard for streaming ASR |
| **Sample Width** | 2 bytes per sample | 16-bit encoding (Little Endian) |
| **Chunk Duration** | 50 ms | Low-latency streaming interval (~20 fps) |
| **Samples Per Chunk**| 800 samples | `16,000 * 0.050 = 800` samples |
| **Bytes Per Chunk** | 1,600 bytes | `800 samples * 1 channel * 2 bytes = 1,600` bytes |

---

## 3. Capture Engine & Library Selection

### Selected Engine: `sounddevice` (PortAudio)
- **Library:** `sounddevice` (version 0.5.0+)
- **Underlying Driver:** PortAudio with native Windows WASAPI/DirectSound support.
- **Callback Architecture:** Non-blocking `RawInputStream` operating on a high-priority audio callback thread.
- **Thread Bridge:** Audio frames captured in the PortAudio callback are dispatched thread-safely to the `asyncio` event loop using `call_soon_threadsafe`.

---

## 4. Buffering, Backpressure & Latency Control

Real-time interview preparation requires immediate response time. Preserving stale audio when the downstream consumer is slow leads to accumulating lag.

### Backpressure Strategy: Bounded Queue with Drop-Oldest Policy
- **Queue Type:** `asyncio.Queue[AudioFrame](maxsize=50)` (~2.5 seconds of audio buffer).
- **Overflow Handling:** If the queue reaches capacity (`queue.full()`), the oldest audio frame is discarded (`queue.get_nowait()`) before the newest frame is queued.
- **Latency Guarantee:** Downstream components always receive the freshest interviewer speech without memory leaks or latency drift.

---

## 5. Explicit Lifecycle State Machine

Audio sources transition through deterministic lifecycle states:

```text
       ┌───────────┐
       │  STOPPED  │◄────────────┐
       └─────┬─────┘             │
             │ start()           │
             ▼                   │
       ┌───────────┐             │
       │ STARTING  │             │ stop()
       └─────┬─────┘             │
             │ driver init       │
             ▼                   │
       ┌───────────┐             │
       │  RUNNING  ├─────────────┤
       └─────┬─────┘             │
             │ error             │
             ▼                   │
       ┌───────────┐             │
       │   ERROR   ├─────────────┘
       └───────────┘
```

- Invalid transitions (e.g. double start, stop before start) are safely handled and logged without raising unhandled crashes.

---

## 6. Device Discovery & Diagnostics

The module provides full device inspection via `src.app.audio.device`:
- `list_input_devices()`: Enumerates all hardware audio inputs with index, channel count, and default rate.
- `get_default_input_device()`: Resolves system default input.
- `validate_input_device()`: Tests driver compatibility with 16 kHz Mono PCM.

### Diagnostic Command

```bash
python scripts/check_audio.py
```

---

## 7. Security & Privacy Model

- **Zero Audio Persistence:** Audio exists solely in transient RAM buffers during live capture.
- **No Log Content:** Raw audio bytes and speech content are strictly excluded from all log records.
- **No Network Egress:** The audio module does not perform external network calls.

---

## 8. Test Strategy

1. **Unit Tests (`tests/unit/test_audio.py`):**
   - Audio format metrics and byte calculations.
   - Lifecycle state transitions and double-call safety.
   - Bounded buffer overflow and drop-oldest validation.
   - Device discovery and validation mock tests.
2. **Synthetic Fixture (`SimulatedAudioSource`):**
   - Deterministic audio generator providing exact 16-bit PCM frames at 50ms intervals for CI/headless testing without physical microphones.
3. **Live Hardware Diagnostics (`scripts/check_audio.py`):**
   - Validates live PortAudio microphone input on host machines.

---

## 9. Step 4 Handoff Contract

Downstream components in Step 4 (NVIDIA Streaming ASR) can consume the audio source using standard async iteration:

```python
from src.app.audio import MicrophoneAudioSource, AudioFormat

audio_source = MicrophoneAudioSource(AudioFormat(sample_rate=16000, chunk_duration_ms=50))
await audio_source.start()

async for frame in audio_source:
    # frame.data -> 1600 raw bytes (16-bit PCM, 16kHz Mono)
    # frame.captured_at -> monotonic time.perf_counter() timestamp
    await nvidia_asr.send_chunk(frame.data)
```
