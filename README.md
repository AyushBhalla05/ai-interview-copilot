# Real-Time AI Interview Preparation System

A low-latency, real-time interview preparation platform powered by NVIDIA streaming ASR, end-of-utterance turn detection, smart freshness routing, and streamed LLM answers.

---

## 📌 Current Project Status

```text
STATUS: STEP 5 — NVIDIA END-OF-UTTERANCE / TURN DETECTION AUDITED & APPROVED
PHASE: REALTIME TURN DETECTION & EOU ESTABLISHED
```

> **Note on Implementation Scope:**
> Step 5 establishes the verified Turn Detection / EOU layer (`NvidiaTurnDetector`), leveraging official hosted Riva Streaming ASR acoustic endpointing events and Pipecat turn-taking strategy, duplicate EOU protection, stale stream isolation, and interruption/barge-in protection. Downstream Question Processing + Session Context (Step 6) will consume this turn event stream directly according to `architecture.md`.

---

## 📋 Requirements

- **Python:** Python 3.11+ (Python 3.11 recommended for maximum NVIDIA/CUDA compatibility)
- **Git:** 2.30+
- **OS:** Windows / Linux / macOS (Cross-platform local development supported)
- **Audio:** Microphone / audio input device (or simulated source for headless testing)
- **NVIDIA GPU (Optional):** Supported for local acceleration; cloud NIM inference used as primary path.

---

## 🚀 Quickstart & Setup

### 1. Clone Repository

```bash
git clone <repository-url>
cd intervie
```

### 2. Create Virtual Environment

```bash
# Windows
py -3.11 -m venv .venv
.venv\Scripts\activate

# Linux / macOS
python3.11 -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install --upgrade pip
pip install -e ".[dev]"
```

### 4. Configure Environment

Copy the example environment configuration:

```bash
# Windows (PowerShell)
Copy-Item .env.example .env

# Linux / macOS
cp .env.example .env
```

Inspect and modify `.env` as needed. Defaults are safe for local development.

---

## 🔍 Diagnostics

### 1. NVIDIA & Hardware Environment Diagnostic

```bash
python scripts/check_nvidia_env.py
```

### 2. Audio Hardware & Capture Diagnostic

```bash
python scripts/check_audio.py
```

### 3. Streaming ASR Diagnostic

```bash
python scripts/check_asr.py
```

### 4. End-of-Utterance / Turn Detection Diagnostic

```bash
python scripts/check_eou.py
```

---

## 🏃 Running the Application

### Start Development Server

```bash
# Using uvicorn directly
uvicorn src.app.main:app --reload --host 127.0.0.1 --port 8000

# Or using the helper script
python scripts/dev.py
```

### Endpoints

- **Root Info:** [http://127.0.0.1:8000/](http://127.0.0.1:8000/)
- **Health Check:** [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)
- **WebSocket Streaming:** `ws://127.0.0.1:8000/ws` and `ws://127.0.0.1:8000/ws/{session_id}`
- **Interactive OpenAPI Docs:** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

---

## 💻 Frontend (React 19 + TypeScript + Vite + Tailwind CSS)

### Start Frontend Dev Server

```bash
cd frontend
npm install
npm run dev
```

Open [http://localhost:5173/](http://localhost:5173/) to launch the real-time AI interview practice interface.

### Run Frontend Tests & Build

```bash
cd frontend
npm run test    # Run Vitest test suite
npm run build   # Run TypeScript type check and production bundle build
```

## 🧪 Testing

Run the full deterministic test suite:

```bash
# Using pytest directly
pytest -v

# Or using the helper script
python scripts/run_tests.py
```

---

## 🧹 Code Quality & Linting

```bash
# Check code style and imports
ruff check .

# Check code formatting
ruff format --check .

# Auto-format code
ruff format .
```

---

## 📁 Repository Structure

```text
intervie/
├── rules.md                   # Non-negotiable engineering rules (Authoritative)
├── architecture.md            # Approved technical architecture (Authoritative)
├── progress.md                # Progress tracker & decisions log (Living doc)
├── README.md                  # Project overview & quickstart guide
├── pyproject.toml             # Python packaging and dependency management
├── .env.example               # Environment variable templates
├── .gitignore                 # Git ignore rules for secrets and build artifacts
│
├── src/
│   └── app/
│       ├── __init__.py        # Package root & version
│       ├── main.py            # FastAPI app & lifespan handlers
│       │
│       ├── config/            # Centralized settings (pydantic-settings)
│       │   ├── __init__.py
│       │   └── settings.py
│       │
│       ├── logging/           # Structured logging & PipelineTimer utility
│       │   ├── __init__.py
│       │   └── logger.py
│       │
│       ├── api/               # API routes & health check
│       │   ├── __init__.py
│       │   ├── health.py
│       │   └── router.py
│       │
│       ├── audio/             # [Step 3 COMPLETE] Realtime audio capture & stream
│       │   ├── __init__.py
│       │   ├── base.py        # AudioSource abstract async iterator interface
│       │   ├── device.py      # Device enumeration & validation
│       │   ├── microphone.py  # Non-blocking PortAudio microphone capture
│       │   ├── simulated.py   # Deterministic synthetic audio generator
│       │   └── types.py       # AudioFormat, AudioFrame, AudioLifecycleState
│       │
│       ├── asr/               # [Step 4 COMPLETE] NVIDIA Streaming ASR
│       │   ├── __init__.py
│       │   ├── base.py        # StreamingASRService abstract interface
│       │   ├── service.py     # NvidiaStreamingASR (Pipecat driver)
│       │   ├── simulated.py   # Deterministic synthetic ASR test fixture
│       │   └── types.py       # TranscriptEvent, TranscriptType, ASRConfig
│       │
│       ├── eou/               # [Step 5 COMPLETE] NVIDIA EOU / Turn Detection
│       │   ├── __init__.py
│       │   ├── base.py        # TurnDetectorService abstract interface
│       │   ├── service.py     # NvidiaTurnDetector (hybrid acoustic/semantic)
│       │   ├── simulated.py   # Deterministic synthetic EOU test fixture
│       │   └── types.py       # TurnEvent, TurnLifecycleState, EOUConfig, EOUMode
│       │
│       ├── question/          # [Planned Step 6] Question normalization
│       ├── session/           # [Planned Step 6] Role & session context
│       ├── search/            # [Planned Step 8] Freshness router & search
│       ├── llm/               # [Planned Step 7] NVIDIA LLM streaming
│       ├── pipeline/          # [Planned Steps 7-9] Orchestration
│       ├── streaming/         # [Planned Step 9] Answer streaming layer
│       └── observability/     # Diagnostics & latency tracking
│           ├── __init__.py
│           └── diagnostic.py
│
├── tests/
│   ├── conftest.py            # Pytest fixtures & async test client
│   ├── unit/                  # Unit tests (config, logging, timer, diagnostic, audio, asr, eou)
│   └── integration/           # Integration tests (health, startup, audio stream, asr stream, eou pipeline)
│
├── scripts/
│   ├── check_asr.py           # NVIDIA streaming ASR diagnostic
│   ├── check_audio.py         # Realtime audio hardware diagnostic
│   ├── check_eou.py           # NVIDIA EOU & turn detection diagnostic
│   ├── check_nvidia_env.py    # Environment & hardware diagnostic script
│   ├── dev.py                 # Development server launcher
│   └── run_tests.py           # Test runner
│
└── docs/
    ├── ARCHITECTURE_OVERVIEW.md # Architecture notes & package mapping
    ├── NVIDIA_ENVIRONMENT.md    # NVIDIA hardware, deployment & component specs
    ├── NVIDIA_EOU.md            # NVIDIA EOU / Turn Detection architecture & Step 6 handoff
    ├── NVIDIA_STREAMING_ASR.md  # NVIDIA ASR architecture & Step 5 handoff
    └── REALTIME_AUDIO.md        # Realtime audio architecture & Step 4 handoff
```

---

## 🔒 Security & Git Hygiene

- No credentials, secrets, or API keys are stored in the codebase.
- `.env` and local virtual environments (`.venv/`) are strictly gitignored.
- External service connectivity status is reported truthfully without fake credentials or mock successes.
