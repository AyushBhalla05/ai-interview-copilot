# NVIDIA Environment & Deployment Architecture

**Project:** Real-Time AI Interview Preparation System  
**Step:** 2 — NVIDIA Environment + Dependency Foundation  
**Status:** VERIFIED & DOCUMENTED  

---

## 1. Environment & Hardware Status

The host environment has been inspected via native system diagnostic tools:

| Attribute | Detected Value | Status |
|---|---|---|
| **Operating System** | Windows 11 (64-bit AMD64) | Verified |
| **Python Runtime** | Python 3.11.9 (64-bit) | Compatible (Pipecat & NVIDIA standard) |
| **GPU Model** | NVIDIA GeForce RTX 3050 Laptop GPU | Detected |
| **GPU Architecture** | Ampere (Compute Capability 8.6) | Compatible |
| **VRAM Total** | 4,096 MB (4 GB) | Verified |
| **NVIDIA Driver** | 591.74 | Compatible |
| **Driver CUDA Version** | 13.1 | Compatible |
| **Docker Engine** | Docker 29.8.2 | Available |
| **WSL2** | Ubuntu (WSL2) | Available |

---

## 2. Approved Deployment Strategy

### Deployment Decision: NVIDIA-Hosted / NIM Cloud Inference

Per `architecture.md` (Section 51 & 52), the system is designed for hardware independence:

1. **VRAM Constraints:** The host GPU possesses 4 GB VRAM. Large Language Models (such as 70B parameter models) require 40 GB to 140+ GB VRAM, making local full-precision serving impossible on a 4 GB laptop GPU.
2. **Standardized High-Performance Serving:** NVIDIA NIM Cloud endpoints provide optimized TensorRT-LLM execution with speculative decoding and low Time-To-First-Token (TTFT) without hardware bottlenecks.
3. **Primary Architecture Path:**
   - **ASR & Audio:** Streamed via Pipecat using `NvidiaSTTService` (NVIDIA Riva / Nemotron ASR cloud endpoints).
   - **EOU / Turn Detection:** Realtime semantic turn detection / EOU events.
   - **LLM / NIM:** OpenAI-compatible streaming API hosted at `https://integrate.api.nvidia.com/v1`.
   - **Local GPU Acceleration:** Can optionally be utilized for lightweight preprocessing or local audio models in subsequent steps without blocking the application core.

---

## 3. Verified NVIDIA Components & Official Sources

### A. NVIDIA Streaming ASR
- **Verified Service:** NVIDIA Riva / Nemotron STT (`NvidiaSTTService`).
- **Protocol:** Realtime streaming gRPC / WebSocket audio chunk transport.
- **Pipecat Driver:** `pipecat-ai[nvidia]`
- **Official References:**
  - [NVIDIA Riva Speech Skills](https://developer.nvidia.com/riva)
  - [Pipecat Supported Services - NVIDIA](https://daily.mintlify.app/)
  - [NVIDIA Voice Agent Examples](https://github.com/NVIDIA/voice-agent-examples)

### B. NVIDIA End-of-Utterance (EOU) / Turn Detection
- **Verified Service:** NVIDIA Realtime Turn Detection / EOU model.
- **Role:** Emits `END_OF_UTTERANCE` event based on acoustic and semantic cues, avoiding premature cutoffs from simple silence timers.
- **Official References:**
  - [NVIDIA NeMo Conversational AI](https://github.com/NVIDIA/NeMo)
  - [NVIDIA Voice AI Architecture](https://developer.nvidia.com/conversational-ai)

### C. NVIDIA LLM / NIM Inference
- **Verified Model:** `meta/llama-3.1-70b-instruct` or `nvidia/llama-3.1-nemotron-70b-instruct`.
- **API Style:** OpenAI-compatible streaming chat completions endpoint.
- **Base URL:** `https://integrate.api.nvidia.com/v1`
- **Streaming:** Server-Sent Events (SSE) token chunks.
- **Official References:**
  - [NVIDIA NIM Documentation](https://docs.nvidia.com/nim/)
  - [NVIDIA Build API Catalog](https://build.nvidia.com/)

### D. Realtime Pipeline Orchestrator: Pipecat
- **Framework:** `pipecat-ai` (Version 1.x+)
- **Python Compatibility:** Python 3.11+ (Fully compatible).
- **Official Reference:** [Pipecat AI GitHub](https://github.com/pipecat-ai/pipecat)

---

## 4. Environment Variables Specification

The application requires the following environment variables (stored in `.env`, never committed):

| Variable Name | Required For | Default / Format | Description |
|---|---|---|---|
| `NVIDIA_API_KEY` | Steps 4, 5, 7 | `nvapi-...` | Authentication token for NVIDIA Cloud / NIM APIs |
| `NVIDIA_BASE_URL` | Step 7 | `https://integrate.api.nvidia.com/v1` | NVIDIA NIM OpenAI-compatible API base URL |
| `NVIDIA_LLM_MODEL` | Step 7 | `meta/llama-3.1-70b-instruct` | Primary LLM identifier for answer generation |
| `NVIDIA_ASR_MODEL` | Step 4 | `nemotron-asr-streaming` | ASR model identifier (NVCF) |
| `NVIDIA_ASR_FUNCTION_ID` | Step 4 | `bb0837de-8c7b-481f-9ec8-ef5663e9c1fa` | NVCF function deployment ID for Nemotron ASR |
| `NVIDIA_ASR_SERVER` | Step 4 | `grpc.nvcf.nvidia.com:443` | NVCF gRPC streaming endpoint |
| `EXA_API_KEY` | Step 8 | `...` | Search provider API key for freshness retrieval |

---

## 5. Dependency Roadmap

To strictly avoid premature dependency bloat, dependencies are staged across implementation phases:

### Phase 1: Foundation (Step 1 - Complete)
- `fastapi`, `uvicorn[standard]`, `pydantic`, `pydantic-settings`, `python-dotenv`, `httpx`, `pytest`, `pytest-asyncio`, `ruff`

### Phase 2: Environment & Diagnostics (Step 2 - Complete)
- Built-in system inspection utilities and `PipelineTimer` instrumentation; no external SDK bloat added.

### Phase 3+: Realtime Audio & Streaming (Planned Steps 3–9)
- `pipecat-ai`
- `pipecat-ai[nvidia]`
- `sounddevice` / audio capture dependencies
- `exa-py` (Step 8)
- `websockets` (included with uvicorn)

---

## 6. Diagnostic Tooling

Run the environment diagnostic at any time:

```bash
# Via CLI script
python scripts/check_nvidia_env.py
```
