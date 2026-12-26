# FINAL APPROVED ARCHITECTURE

**Project:** Real-Time AI Interview Preparation System  
**Document:** `architecture.md`  
**Status:** AUTHORITATIVE / ARCHITECTURE LOCKED  
**Version:** 1.0  
**Purpose:** Define the exact technical architecture that all implementation agents must follow.

---

# 1. ARCHITECTURE STATUS

This document defines the **approved architecture** of the system.

Agents MUST NOT replace, restructure, or substantially modify this architecture without explicit approval.

This document answers:

- What components exist?
- How do they communicate?
- What technologies are used?
- What is on the realtime path?
- What is optional?
- Where does each responsibility belong?
- How does a question travel through the system?

It does NOT define implementation details for every individual component.

Those belong to the relevant implementation step.

---

# 2. PRODUCT OBJECTIVE

The system is a real-time AI interview preparation system.

Before starting a practice interview, the user provides a:

```text
Job Role
```

During the practice interview:

```text
Interviewer speaks
        ↓
System listens
        ↓
Speech is transcribed in realtime
        ↓
System detects that the interviewer finished the question
        ↓
Question is processed
        ↓
System determines whether current information is required
        ↓
NVIDIA LLM OR Search + NVIDIA LLM
        ↓
Answer is streamed
        ↓
Answer appears on screen
```

The system is designed as a **student interview preparation/practice tool**.

---

# 3. PRIMARY EXPERIENCE

The intended experience is:

```text
Interviewer:
"What is the difference between a process and a thread?"

        ↓

Streaming ASR

        ↓

EOU / Turn Detection

        ↓

Question:
"What is the difference between a process and a thread?"

        ↓

Freshness Router

        ↓

No current information required

        ↓

NVIDIA LLM

        ↓

Streaming answer

        ↓

Screen:

"A process is an independent program with its own
memory space, while a thread is a lightweight
execution unit within a process that shares
the process's memory."
```

The answer must begin appearing as early as possible.

---

# 4. APPROVED HIGH-LEVEL ARCHITECTURE

The canonical architecture is:

```text
                         ┌─────────────────────┐
                         │   Interviewer Voice │
                         └──────────┬──────────┘
                                    │
                                    ▼
                         ┌─────────────────────┐
                         │ NVIDIA Streaming ASR│
                         └──────────┬──────────┘
                                    │
                          Partial / Final Text
                                    │
                                    ▼
                         ┌─────────────────────┐
                         │ NVIDIA EOU / Turn   │
                         │ Detection           │
                         └──────────┬──────────┘
                                    │
                              Question Ready
                                    │
                                    ▼
                         ┌─────────────────────┐
                         │ Question Processing │
                         └──────────┬──────────┘
                                    │
                                    ▼
                         ┌─────────────────────┐
                         │  Freshness Router  │
                         └───────┬───────┬─────┘
                                 │       │
                           NO    │       │ YES
                                 │       │
                                 ▼       ▼
                       ┌────────────┐  ┌──────────────┐
                       │ NVIDIA LLM │  │ Fast Web     │
                       │            │  │ Search       │
                       └─────┬──────┘  └──────┬───────┘
                             │                │
                             │                ▼
                             │        ┌──────────────┐
                             │        │ NVIDIA LLM    │
                             │        └──────┬───────┘
                             │               │
                             └───────┬───────┘
                                     │
                              Streaming Answer
                                     │
                                     ▼
                         ┌─────────────────────┐
                         │ Realtime Answer UI  │
                         └─────────────────────┘
```

This is the source-of-truth architecture.

---

# 5. CORE COMPONENTS

The system consists of these primary components:

```text
1. Audio Input
2. Streaming ASR
3. End-of-Utterance / Turn Detection
4. Question Processor
5. Freshness Router
6. Search Provider
7. NVIDIA LLM
8. Answer Streaming Layer
9. Realtime UI
10. Session Context
11. Observability / Latency Measurement
```

---

# 6. COMPONENT 1 — AUDIO INPUT

## Responsibility

Capture the interviewer's spoken audio and provide it to the realtime ASR pipeline.

## Requirements

- realtime audio capture
- continuous streaming
- low buffering
- persistent connection where applicable
- no full-recording upload workflow

## Audio Input does NOT:

- perform speech recognition
- decide whether a question is complete
- call the LLM
- perform web search

---

# 7. COMPONENT 2 — STREAMING ASR

## Approved direction

Use NVIDIA's streaming speech-recognition stack.

Primary architecture target:

```text
NVIDIA Streaming ASR
```

The ASR component receives:

```text
Audio frames
```

and produces:

```text
Partial transcript
Final transcript
```

## Required behavior

While the interviewer is speaking:

```text
audio
 ↓
partial transcript
 ↓
updated transcript
 ↓
updated transcript
```

Do not wait for the complete recording.

---

# 8. ASR OUTPUT CONTRACT

Conceptually:

```text
ASRResult
{
    session_id
    utterance_id
    text
    is_final
    timestamp
    confidence
}
```

Exact implementation may vary.

The downstream system must be able to distinguish:

- partial transcription
- final transcription
- which utterance the text belongs to

---

# 9. COMPONENT 3 — END-OF-UTTERANCE / TURN DETECTION

## Approved direction

Use NVIDIA's EOU / turn-detection technology.

Primary target:

```text
NVIDIA realtime EOU model
```

Conceptually:

```text
ASR partial transcript
        +
speech context
        ↓
EOU / Turn Detector
        ↓
Question complete?
```

EOU must not simply be implemented as:

```text
silence > fixed_duration
```

The purpose is to determine whether the speaker has actually finished the thought/question.

---

# 10. EOU OUTPUT CONTRACT

Conceptually:

```text
TurnEvent
{
    session_id
    utterance_id
    event_type
    timestamp
}
```

Relevant event:

```text
END_OF_UTTERANCE
```

When this event is emitted, downstream question processing may begin.

---

# 11. COMPONENT 4 — QUESTION PROCESSOR

The Question Processor converts the ASR output into the question used by downstream reasoning.

Responsibilities:

- select the correct final transcript
- clean obvious transcription artifacts
- preserve technical terminology
- preserve original meaning
- identify incomplete/uncertain questions
- associate question with session and role
- assign a question ID

It must NOT:

- generate the final answer
- perform broad web research
- rewrite the question unnecessarily

---

# 12. QUESTION OBJECT

Conceptually:

```text
Question
{
    question_id
    session_id
    role
    text
    timestamp
    confidence
}
```

The exact schema can evolve during implementation while preserving these responsibilities.

---

# 13. COMPONENT 5 — SESSION CONTEXT

Every interview session has context.

Minimum required context:

```text
session_id
job_role
current_question_id
```

Example:

```text
session_id:
abc123

job_role:
Python Developer Intern

current_question_id:
q_0042
```

The role is available to the LLM when generating the answer.

---

# 14. ROLE CONTEXT

Example:

```text
Job Role:
Data Analyst Intern
```

The role can influence:

- expected depth
- vocabulary
- examples
- answer framing

The role does NOT override factual correctness.

---

# 15. COMPONENT 6 — FRESHNESS ROUTER

This is a critical architectural component.

The system must NOT search the web for every question.

The Freshness Router decides:

```text
Does this question require current/latest/external information?
```

Flow:

```text
Question
   ↓
Freshness Router
   │
   ├── NO
   │    ↓
   │ NVIDIA LLM
   │
   └── YES
        ↓
      Search
        ↓
      NVIDIA LLM
```

---

# 16. QUESTIONS THAT GENERALLY DO NOT REQUIRE SEARCH

Examples:

```text
What is polymorphism?

What is normalization in DBMS?

Explain Python decorators.

What is a process?

What is a REST API?

What is inheritance?
```

These should normally go directly to the NVIDIA LLM.

---

# 17. QUESTIONS THAT MAY REQUIRE SEARCH

Examples:

```text
Who is the current CEO of NVIDIA?

What is the latest version of Python?

What is the latest React release?

What changed in the latest Java release?

What is the company's current policy?

What happened recently in this company?
```

These should use retrieval when current information materially affects correctness.

---

# 18. COMPONENT 7 — SEARCH

The search layer is only used when required.

Preferred design:

```text
Question
   ↓
Fast targeted search
   ↓
Relevant sources/results
   ↓
NVIDIA LLM
```

The search system must prioritize:

1. low latency
2. relevant results
3. authoritative sources
4. minimal unnecessary retrieval

The search layer must not become a general research engine for every question.

---

# 19. SEARCH PROVIDER

The approved architecture permits a low-latency external search provider.

Current preferred direction:

```text
Fast Web Search
```

Candidate provider:

```text
Exa
```

A provider can be replaced later if required for latency, reliability, cost, or correctness, but such a change requires architectural approval.

---

# 20. SEARCH OUTPUT

Search should return compact information useful to the LLM.

Conceptually:

```text
SearchResult
{
    title
    url
    content/snippet
    source
}
```

The system should not unnecessarily send huge documents to the LLM.

---

# 21. COMPONENT 8 — NVIDIA LLM

The primary reasoning/generation layer is NVIDIA-based.

Approved direction:

```text
NVIDIA NIM
```

with an approved NVIDIA LLM.

The exact model version may evolve based on:

- latency
- accuracy
- deployment availability
- hardware requirements
- NVIDIA support

Changing the architecture away from NVIDIA requires approval.

---

# 22. LLM INPUT

Conceptually:

```text
System Instructions
+
Job Role
+
Question
+
Retrieved Information (if required)
```

Example:

```text
Role:
Software Developer Intern

Question:
Explain the difference between a process and a thread.
```

If search was used:

```text
Role
+
Question
+
Relevant verified information
```

---

# 23. LLM ANSWER REQUIREMENTS

The LLM must produce answers that are:

- correct
- concise
- interview-ready
- directly relevant
- technically appropriate for the role

Avoid unnecessary:

- long introductions
- repetition
- meta-commentary
- irrelevant background
- excessive formatting

---

# 24. LLM STREAMING

The LLM MUST stream its response.

Architecture:

```text
Question
   ↓
NVIDIA LLM
   ↓
token/chunk
   ↓
Answer Stream
   ↓
UI
```

Do not wait for complete generation before beginning UI rendering.

---

# 25. COMPONENT 9 — ANSWER STREAMING LAYER

The Answer Streaming Layer is responsible for transporting generated content to the UI.

Responsibilities:

- receive LLM stream
- associate output with question ID
- stream content immediately
- detect completion
- prevent stale output
- support cancellation

It must not generate answers itself.

---

# 26. STALE ANSWER PROTECTION

Every generation must be associated with:

```text
session_id
question_id
generation_id
```

Example:

```text
Question A
generation A
```

If Question B arrives:

```text
Question B
generation B
```

Then generation A must be cancelled or invalidated.

Late output from A must never overwrite B.

---

# 27. COMPONENT 10 — REALTIME UI

The UI must be minimal.

Primary states:

```text
LISTENING
QUESTION
ANSWER
```

Suggested layout:

```text
┌──────────────────────────────────────┐
│ Role: Python Developer Intern       │
├──────────────────────────────────────┤
│                                      │
│ QUESTION                             │
│ What is polymorphism in Java?       │
│                                      │
├──────────────────────────────────────┤
│ ANSWER                               │
│ Polymorphism allows the same         │
│ interface or method call to behave  │
│ differently depending on the object.│
│                                      │
└──────────────────────────────────────┘
```

The answer should appear progressively.

---

# 28. UI MUST NOT CONTROL TRUTH

The UI is a presentation layer.

The authoritative current question and answer state must exist in the application/backend pipeline.

The UI must not independently decide:

- whether a question is complete
- whether search is required
- whether an answer belongs to the current question

---

# 29. FRONTEND TECHNOLOGY

Approved direction:

```text
React
+
Vite
+
Tailwind CSS
```

The frontend communicates with the realtime backend through the approved realtime transport.

The exact transport may be WebSocket or WebRTC depending on the implementation stage and approved integration requirements.

The architecture must preserve realtime streaming.

---

# 30. ORCHESTRATION LAYER

Approved direction:

```text
Pipecat
```

Pipecat may coordinate:

```text
Audio
→ ASR
→ EOU
→ Processing
→ LLM
→ Streaming output
```

It should be used as an orchestration layer, not as a replacement for the underlying NVIDIA models.

---

# 31. BACKEND/API LAYER

Approved direction:

```text
Python
+
FastAPI
```

FastAPI handles:

- application lifecycle
- session initialization
- configuration
- health endpoints
- non-realtime APIs
- integration with realtime pipeline where appropriate

Do not force every realtime operation through slow REST request/response cycles.

---

# 32. REALTIME TRANSPORT

The realtime system requires persistent communication.

The implementation may use:

```text
WebSocket
```

or:

```text
WebRTC
```

depending on the final audio/frontend implementation.

Requirements:

- persistent connection
- low latency
- streaming data
- interruption support
- reconnect handling

Do not use repeated HTTP requests for every audio chunk or answer token.

---

# 33. LATENCY-CRITICAL PATH

The critical path is:

```text
Interviewer stops
        ↓
EOU detected
        ↓
Question finalized
        ↓
Freshness decision
        ↓
NVIDIA LLM
        ↓
First answer content
        ↓
UI
```

If search is required:

```text
Interviewer stops
        ↓
EOU
        ↓
Question
        ↓
Freshness
        ↓
Fast Search
        ↓
NVIDIA LLM
        ↓
First answer content
        ↓
UI
```

Every component on this path must be evaluated for latency.

---

# 34. NON-CRITICAL SYSTEMS

The following are NOT allowed to unnecessarily block answer generation:

```text
Database writes
Analytics
History persistence
Logging-heavy operations
User profile operations
Nonessential API calls
```

These may happen asynchronously where appropriate.

---

# 35. DATABASE

Database is NOT required for the first realtime MVP.

When introduced, the preferred direction is:

```text
PostgreSQL
```

Potential uses:

- users
- sessions
- interview history
- settings
- analytics

Database operations must remain outside the critical answer-generation path wherever possible.

---

# 36. AUTHENTICATION

Authentication is not part of the core realtime inference path.

It may be added around the session/application layer.

Authentication must not require a new authentication operation for every interview question.

---

# 37. OBSERVABILITY

The system must measure:

```text
T0 = interviewer stops speaking
T1 = EOU detected
T2 = question finalized
T3 = search begins
T4 = LLM begins
T5 = first answer content
T6 = answer completed
```

Not every timestamp is necessarily present on every path.

For non-search questions:

```text
T0
→ T1
→ T2
→ T4
→ T5
→ T6
```

For search questions:

```text
T0
→ T1
→ T2
→ T3
→ search complete
→ T4
→ T5
→ T6
```

---

# 38. PRIMARY PERFORMANCE METRIC

The most important metric is:

```text
Interviewer Stop → First Correct Useful Answer Content
```

Formally:

```text
T_first_answer - T_interviewer_stop
```

This is the primary product latency metric.

---

# 39. SECONDARY PERFORMANCE METRICS

Measure:

```text
EOU latency
Question-processing latency
Search latency
LLM time-to-first-token
LLM generation duration
UI delivery latency
End-to-end latency
```

Also measure:

- error rate
- cancellation rate
- stale-response rate
- ASR confidence/error behavior
- search failure rate

---

# 40. TARGET LATENCY

Engineering target:

```text
Normal question:
~1–2 seconds to first useful answer content
```

Aspirational target:

```text
~1 second
```

This is NOT a guaranteed SLA.

Current-information questions may exceed this due to retrieval.

The project must optimize toward the target through measurement rather than assuming the target has been achieved.

---

# 41. CORRECTNESS PATH

For a normal question:

```text
Voice
 ↓
ASR
 ↓
EOU
 ↓
Question
 ↓
NVIDIA LLM
 ↓
Answer
```

For a current-information question:

```text
Voice
 ↓
ASR
 ↓
EOU
 ↓
Question
 ↓
Freshness Router
 ↓
Search
 ↓
Relevant information
 ↓
NVIDIA LLM
 ↓
Answer
```

---

# 42. FAILURE PATH

If ASR fails:

```text
ASR failure
 ↓
do not fabricate question
 ↓
recover / retry
```

If EOU fails:

```text
EOU failure
 ↓
do not prematurely generate answer
```

If search fails:

```text
Search failure
 ↓
if current information is essential:
    do not pretend information is current
else:
    use approved fallback only if factually safe
```

If LLM fails:

```text
LLM failure
 ↓
do not fabricate answer
 ↓
recover / retry
```

If UI connection fails:

```text
UI failure
 ↓
backend state remains authoritative
 ↓
reconnect if possible
```

---

# 43. CANCELLATION PATH

When the interviewer continues speaking after the system begins processing:

```text
Old processing
      ↓
New speech detected
      ↓
new question context
      ↓
cancel/invalidate stale work
      ↓
process new question
```

The architecture must support interruption.

---

# 44. QUESTION IDENTITY

Every question must have a unique identity within the session.

Conceptually:

```text
session_id
+
question_id
+
generation_id
```

This prevents race conditions between:

- ASR
- search
- LLM
- UI

---

# 45. DATA FLOW CONTRACT

Canonical data flow:

```text
AudioFrame
   ↓
ASRResult
   ↓
TurnEvent
   ↓
Question
   ↓
FreshnessDecision
   ↓
SearchResult (optional)
   ↓
LLMStream
   ↓
AnswerChunk
   ↓
UI
```

Do not bypass the architecture by allowing arbitrary components to communicate directly.

---

# 46. COMPONENT OWNERSHIP

| Component | Owns |
|---|---|
| Audio | Audio capture/transport |
| ASR | Speech → text |
| EOU | Turn completion detection |
| Question Processor | Final question construction |
| Session Context | Role/session/current-question state |
| Freshness Router | Decide whether retrieval is needed |
| Search | External current information |
| NVIDIA LLM | Reasoning and answer generation |
| Answer Stream | Generated-answer transport |
| UI | Presentation |
| Observability | Metrics/logging |

A component should not silently absorb another component's responsibilities.

---

# 47. DIRECTORY ARCHITECTURE

The project should conceptually follow:

```text
project-root/
│
├── rules.md
├── architecture.md
├── progress.md
├── README.md
├── .env.example
├── pyproject.toml
│
├── src/
│   └── app/
│       │
│       ├── main.py
│       │
│       ├── config/
│       │
│       ├── audio/
│       │
│       ├── asr/
│       │
│       ├── eou/
│       │
│       ├── question/
│       │
│       ├── session/
│       │
│       ├── search/
│       │
│       ├── llm/
│       │
│       ├── pipeline/
│       │
│       ├── streaming/
│       │
│       ├── observability/
│       │
│       └── api/
│
├── tests/
│
├── scripts/
│
└── docs/
```

The exact directory implementation can be adjusted slightly if required by an approved dependency, but the component boundaries must remain.

---

# 48. TECHNOLOGY STACK

## Primary

```text
Language:
Python

Backend:
FastAPI

Realtime orchestration:
Pipecat

ASR:
NVIDIA Streaming ASR

EOU:
NVIDIA realtime EOU / turn detection

LLM:
NVIDIA NIM / approved NVIDIA LLM

Search:
Fast external search provider
(current preferred direction: Exa)

Frontend:
React
Vite
Tailwind CSS
```

---

# 49. OPTIONAL / LATER COMPONENTS

These are NOT required for the first MVP:

```text
PostgreSQL
Authentication
User accounts
Interview history
Analytics dashboard
NVIDIA Dynamo
Distributed inference
Advanced caching
Kubernetes
Cloud autoscaling
```

They may be introduced later without changing the core realtime architecture.

---

# 50. NVIDIA DYNAMO

NVIDIA Dynamo is considered a later-stage optimization/scaling layer.

It is NOT mandatory for the initial working MVP.

Potential future role:

```text
High concurrency
KV-cache optimization
Inference routing
Distributed serving
```

Do not introduce Dynamo merely because it exists.

It should be added only when actual workload measurements justify it.

---

# 51. LOCAL VS REMOTE DEPLOYMENT

The architecture must support NVIDIA-backed inference without assuming that every developer has a high-end NVIDIA GPU.

Possible deployment models:

```text
Local NVIDIA GPU
        OR
NVIDIA-hosted inference
        OR
approved remote NVIDIA deployment
```

The application interfaces must remain compatible.

---

# 52. HARDWARE INDEPENDENCE OF APPLICATION LAYER

The application layer should not contain hardware-specific assumptions such as:

```text
"RTX 4090 only"
```

unless required by a specific deployment configuration.

Hardware requirements belong to deployment configuration.

---

# 53. MODEL LOADING

Models must not be repeatedly loaded for each question.

Preferred:

```text
Application startup
        ↓
initialize/warm required services
        ↓
many interview questions
```

not:

```text
Question 1
 ↓
load model

Question 2
 ↓
load model
```

---

# 54. CONNECTION LIFETIME

Where supported:

```text
Session starts
 ↓
persistent realtime connections
 ↓
multiple questions
 ↓
session ends
```

Do not reconnect unnecessarily for each question.

---

# 55. STREAMING ANSWER PROTOCOL

Conceptually:

```text
AnswerStart
    ↓
AnswerChunk
    ↓
AnswerChunk
    ↓
AnswerChunk
    ↓
AnswerComplete
```

Each event must identify the relevant:

```text
session_id
question_id
generation_id
```

---

# 56. UI STATE MACHINE

The UI should conceptually support:

```text
IDLE
 ↓
LISTENING
 ↓
PROCESSING
 ↓
ANSWERING
 ↓
READY
```

Possible interruption:

```text
ANSWERING
   ↓
new speech/question
   ↓
LISTENING
```

The exact visual implementation can evolve.

---

# 57. NO STALE UI

When a new question becomes active:

```text
old answer
 ↓
clear / replace / visually separate
 ↓
new question
```

Old answer must never appear to be the answer to the new question.

---

# 58. SEARCH FRESHNESS POLICY

Search should be triggered by:

- explicit "latest"
- explicit "current"
- time-sensitive facts
- information known to change frequently
- questions where model knowledge may be stale
- external company-specific current information

Search should normally NOT be triggered by:

- basic CS concepts
- standard programming concepts
- established algorithms
- stable definitions
- normal technical interview questions

---

# 59. ANSWER GENERATION POLICY

The LLM receives the minimum sufficient context.

Preferred:

```text
Role
+
Question
+
Relevant retrieved information if required
```

Avoid unnecessarily large prompts.

---

# 60. ANSWER LENGTH POLICY

Default answer style:

```text
1–4 concise sentences
```

depending on question complexity.

For technical questions, the answer may include:

- definition
- key distinction
- short example

when useful.

The system should not automatically produce long-form explanations.

---

# 61. TECHNICAL ACCURACY

For technical interview questions, the answer should prioritize:

```text
correct terminology
correct concepts
correct syntax when applicable
correct distinctions
```

Never simplify a technical concept to the point that it becomes incorrect.

---

# 62. CURRENT INFORMATION ACCURACY

For current questions:

```text
Search
 ↓
verify relevant information
 ↓
LLM synthesis
```

The LLM should not invent unsupported current facts.

---

# 63. ARCHITECTURAL BOUNDARIES

The following boundaries are mandatory:

```text
ASR ≠ LLM
EOU ≠ ASR
Question Processor ≠ LLM
Freshness Router ≠ Search
Search ≠ Answer Generator
LLM ≠ UI
UI ≠ Source of Truth
Database ≠ Realtime inference path
```

---

# 64. WHAT MUST NEVER HAPPEN

The following architectures are explicitly rejected:

### Rejected A

```text
Browser
 ↓
record complete audio
 ↓
upload
 ↓
transcribe
 ↓
LLM
```

### Rejected B

```text
Every question
 ↓
web search
 ↓
LLM
```

### Rejected C

```text
Frontend
 ↓
LLM directly
```

when this bypasses the controlled backend/session architecture.

### Rejected D

```text
main.py
 ↓
everything
```

### Rejected E

```text
Question A generating
+
Question B arrives
+
Question A answer displayed after B
```

---

# 65. CORE ARCHITECTURE IN ONE VIEW

```text
                         USER / INTERVIEW
                                │
                                ▼
                         ┌───────────────┐
                         │ Audio Capture │
                         └───────┬───────┘
                                 │
                                 ▼
                       ┌────────────────────┐
                       │ NVIDIA Streaming   │
                       │ ASR                │
                       └─────────┬──────────┘
                                 │
                          Partial / Final
                              Transcript
                                 │
                                 ▼
                       ┌────────────────────┐
                       │ NVIDIA EOU / Turn  │
                       │ Detection          │
                       └─────────┬──────────┘
                                 │
                            Question Ready
                                 │
                                 ▼
                       ┌────────────────────┐
                       │ Question Processor │
                       └─────────┬──────────┘
                                 │
                                 ▼
                       ┌────────────────────┐
                       │ Freshness Router   │
                       └───────┬─────┬──────┘
                               │     │
                         NO    │     │ YES
                               │     │
                               ▼     ▼
                        ┌────────┐ ┌──────────┐
                        │NVIDIA  │ │ Fast Web │
                        │ LLM    │ │ Search   │
                        └────┬───┘ └────┬─────┘
                             │          │
                             │          ▼
                             │     ┌──────────┐
                             │     │ NVIDIA   │
                             │     │ LLM      │
                             │     └────┬─────┘
                             │          │
                             └────┬─────┘
                                  │
                           Streaming Answer
                                  │
                                  ▼
                       ┌────────────────────┐
                       │ Answer Stream Layer│
                       └─────────┬──────────┘
                                 │
                                 ▼
                       ┌────────────────────┐
                       │ React Realtime UI  │
                       └────────────────────┘
```

---

# 66. FINAL ARCHITECTURAL RULE

The system is built around one primary optimization problem:

> **Minimize the time between the interviewer finishing the question and the first correct, useful answer appearing on screen.**

Everything else is secondary.

The architecture must therefore remain:

```text
STREAMING
+
LOW-LATENCY
+
CORRECT
+
CURRENT WHEN REQUIRED
+
MODULAR
+
MEASURABLE
```

---

# 67. ARCHITECTURE CHANGE POLICY

This architecture is locked.

An agent MUST NOT:

- replace NVIDIA with another primary stack
- add mandatory database operations to the realtime path
- search the web for every question
- remove streaming
- remove EOU/turn detection
- replace semantic turn detection with a simple fixed silence timer
- remove stale-response protection
- convert the system into a batch pipeline
- introduce unnecessary microservices
- redesign the entire project

If a change is genuinely necessary:

```text
Problem
 ↓
Evidence
 ↓
Proposed change
 ↓
Trade-offs
 ↓
Explicit approval
 ↓
Architecture update
```

Only after approval may the implementation change.

---

# 68. IMPLEMENTATION SEQUENCE

The architecture will be implemented progressively.

## STEP 1

Project Foundation

## STEP 2

NVIDIA Environment + Dependency Foundation

## STEP 3

Realtime Audio Input

## STEP 4

NVIDIA Streaming ASR

## STEP 5

NVIDIA EOU / Turn Detection

## STEP 6

Question Processing + Session Context

## STEP 7

NVIDIA LLM Streaming

## STEP 8

Freshness Router + Fast Search

## STEP 9

Realtime UI + End-to-End Streaming

## STEP 10

Latency Optimization + Reliability + End-to-End Validation

Agents must follow this sequence unless explicitly instructed otherwise.

---

# 69. DEFINITION OF COMPLETE SYSTEM

The architecture is considered successfully implemented only when:

```text
Real interviewer voice
        ↓
Real streaming ASR
        ↓
Real EOU detection
        ↓
Correct question
        ↓
Correct freshness decision
        ↓
Search when genuinely required
        ↓
NVIDIA LLM
        ↓
Streaming answer
        ↓
Correct realtime UI
```

and the system successfully handles:

- multiple consecutive questions
- ASR corrections
- interviewer pauses
- interviewer interruptions
- current-information questions
- search failures
- LLM failures
- stale generation
- reconnects
- latency measurement

---

# 69.1 REALTIME TRANSPORT & FRONTEND PROTOCOL (STEP 9)

### Selected Realtime Transport: WebSocket

**Decision**: Native WebSocket transport (`/ws` and `/ws/{session_id}`).

**Rationale**:
1. Minimum compatible solution: WebSocket provides full-duplex, low-latency JSON event streaming natively supported by FastAPI/Starlette and modern browsers.
2. Avoids unnecessary WebRTC signaling or media gateway infrastructure for text and event messaging.
3. Supports bidirectional events (Session Lifecycle, Authoritative QuestionEvents, progressive AnswerChunkEvents, Exa source metadata, and error handling).

### Frontend Event Protocol

- **Server $\rightarrow$ Client (`RealtimeEvent`)**:
  - `SESSION_CONNECTED`, `SESSION_STARTED`, `SESSION_ENDED`
  - `LISTENING_STARTED`, `LISTENING_STOPPED`
  - `QUESTION_PARTIAL`, `QUESTION_FINAL`
  - `SEARCH_STARTED`, `SEARCH_COMPLETED`
  - `ANSWER_STARTED`, `ANSWER_CHUNK`, `ANSWER_COMPLETED`
  - `ERROR`
- **Client $\rightarrow$ Server (`ClientMessage`)**:
  - `START_SESSION`, `END_SESSION`, `START_LISTENING`, `STOP_LISTENING`, `SUBMIT_QUESTION`, `PING`

### Deduplication & Stale Answer Invariant

Frontend enforces monotonic sequence indexing (`sequence_number`) and rejects chunks if `question_id` does not match the active question or if sequence number is non-increasing.

---

# 70. FINAL STATEMENT

This document is the **single source of truth for the system architecture**.

Implementation agents may improve code quality and implementation details.

They may NOT silently change the system architecture.

The final product must remain faithful to this design:

> **Interviewer Voice → NVIDIA Streaming ASR → NVIDIA EOU → Question → Freshness Router → NVIDIA LLM OR Search + NVIDIA LLM → Streaming Answer → Realtime UI**

**END OF ARCHITECTURE**