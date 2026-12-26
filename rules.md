# MASTER ENGINEERING RULES

**Project:** Real-Time AI Interview Preparation System  
**Document Type:** Non-Negotiable Engineering Rules  
**Status:** AUTHORITATIVE  
**Audience:** All AI coding agents, development agents, reviewers, and automation agents

---

# 1. PURPOSE OF THIS FILE

This file contains the permanent engineering rules for the project.

Every AI agent working on this repository MUST read this file before making any change.

These rules apply to:

- code
- architecture
- dependencies
- APIs
- models
- services
- UI
- testing
- performance
- security
- documentation
- project progress

An agent MUST NOT ignore these rules because a different implementation appears easier, faster, or more convenient.

---

# 2. AUTHORITY ORDER

When making an implementation decision, use this priority order:

1. `rules.md`
2. `architecture.md`
3. Current task specification
4. `progress.md`
5. Existing implementation
6. Agent preference

Never override a higher-priority rule with a lower-priority preference.

If a requested change conflicts with `rules.md` or `architecture.md`, STOP and report the conflict instead of silently changing the architecture.

---

# 3. CORE PRODUCT OBJECTIVE

The system is a real-time AI interview preparation system.

The core workflow is:

```text
Interviewer Voice
      ↓
Streaming ASR
      ↓
End-of-Utterance / Turn Detection
      ↓
Question
      ↓
Freshness Decision
   ↙          ↘
Normal       Current/Fresh
Question      Information
  ↓              ↓
NVIDIA LLM   Fast Web Search
                  ↓
              NVIDIA LLM
        ↘          ↙
        Streaming Answer
              ↓
            Screen
```

The primary performance objective is:

> After the interviewer finishes speaking, the system should begin displaying the correct answer as quickly as possible.

Target:

- approximately 1–2 seconds to first useful answer text for normal questions
- aspirational target around 1 second
- current-information questions may take longer because retrieval may be required

These are engineering targets, not guarantees.

---

# 4. CORRECTNESS COMES BEFORE SPEED

The fundamental rule is:

> FAST BUT WRONG IS UNACCEPTABLE.

The system must prioritize:

1. correctness
2. relevance
3. freshness when required
4. latency
5. presentation

Never deliberately sacrifice factual correctness merely to reduce latency.

A faster hallucinated answer is a product failure.

---

# 5. REALTIME-FIRST DESIGN

The system is latency-sensitive.

Use streaming wherever technically appropriate.

Do NOT design the critical path around:

```text
record entire question
→ upload entire recording
→ transcribe
→ process
→ answer
```

Instead use:

```text
audio stream
→ partial transcript
→ turn detection
→ question
→ answer
```

The system should continuously process information as it arrives.

---

# 6. PERSISTENT CONNECTIONS

Do not repeatedly create expensive connections for every question if the underlying technology supports persistent sessions.

Prefer:

- persistent streaming connections
- connection reuse
- session reuse
- warm services

Avoid unnecessary:

- reconnects
- process spawning
- model loading
- initialization
- authentication handshakes

on every question.

---

# 7. STREAMING ASR IS REQUIRED

Speech recognition must be designed around streaming.

The system should receive partial transcription while the interviewer is speaking.

Do not wait for the complete audio recording before starting transcription.

Future ASR implementation must support:

- partial transcript
- final transcript
- low-latency updates
- cancellation/revision where supported

---

# 8. END-OF-UTTERANCE IS NOT THE SAME AS SILENCE

Do NOT rely solely on a fixed silence threshold such as:

```text
if silence > 1 second:
    question_finished = true
```

The system must use semantic or model-based end-of-utterance / turn detection where supported by the approved architecture.

Reason:

A speaker may:

- pause while thinking
- continue the same sentence
- say "and..."
- resume after a short pause

The system must avoid prematurely treating a pause as the end of the question.

---

# 9. DO NOT WAIT LONGER THAN NECESSARY

Once the system has sufficient evidence that the interviewer has finished the question, downstream processing should begin immediately.

Avoid unnecessary sequential delays.

Bad:

```text
EOU
 ↓
wait
 ↓
search
 ↓
wait
 ↓
LLM
```

Prefer parallel or overlapped work where correctness permits.

---

# 10. EAGER / SPECULATIVE PROCESSING

Where the approved technology safely supports it, the system may begin processing partial information before the final transcript is available.

However:

> Speculative speed must never create stale or incorrect answers.

If the question changes materially, speculative work must be cancelled, replaced, or ignored.

---

# 11. LLM STREAMING IS MANDATORY

The final answer must be streamed.

Do NOT wait for the complete LLM response before displaying anything.

Preferred:

```text
Question
 ↓
LLM
 ↓
" A process..."
       ↓
" A process is..."
       ↓
" A process is an..."
       ↓
complete answer
```

The first useful answer content should reach the UI as early as possible.

---

# 12. FIRST TOKEN / FIRST USEFUL CONTENT

The primary latency metric is NOT:

> Time until the entire answer is generated.

The primary metric is:

> Interviewer stops speaking → first correct useful answer content appears.

The system should progressively render the answer.

Do not artificially buffer a large amount of generated text before displaying it.

---

# 13. ANSWERS MUST BE INTERVIEW-READY

The system is not intended to generate unnecessarily long essays.

Answers should normally be:

- concise
- technically correct
- directly relevant
- easy to speak
- interview-appropriate

Avoid unnecessary:

- introductions
- disclaimers
- repetition
- long explanations
- unrelated background

The answer should contain enough information to answer the question correctly, not merely the shortest possible sentence.

---

# 14. ROLE CONTEXT MUST BE AVAILABLE

The selected job role is an important part of the session context.

Example:

```text
Role:
Python Developer Intern
```

The role may influence:

- expected technical depth
- terminology
- answer framing
- examples
- difficulty

The role must not cause the system to fabricate facts.

---

# 15. FRESHNESS RULE

Never assume that every question requires web search.

Use the freshness decision:

```text
Question
   ↓
Does answering require current/latest information?
   ↓
NO → NVIDIA LLM
YES → Fast Web Search → NVIDIA LLM
```

Examples that may require retrieval:

- current CEO
- latest software version
- current company policy
- latest framework release
- current market information
- recent events

Static technical concepts normally do not require web search.

---

# 16. DO NOT WEB SEARCH EVERYTHING

Unnecessary search adds:

- latency
- cost
- complexity
- failure points

Therefore:

> Search only when freshness or external verification is actually required.

Do not turn the system into a search-first architecture.

---

# 17. CURRENT INFORMATION MUST BE VERIFIED

If a question explicitly requires current or latest information, the system must not blindly rely on potentially stale model knowledge.

Use an approved retrieval mechanism.

The final answer should be based on current information when current information is required.

---

# 18. SOURCE PRIORITY

When current information is required, prefer authoritative sources.

General preference:

```text
Official / primary source
        ↓
Highly authoritative source
        ↓
Reliable secondary source
        ↓
Other source
```

Do not treat the first search result as automatically correct.

---

# 19. SEARCH + LLM LATENCY

When web retrieval is necessary:

- minimize search latency
- avoid unnecessary search queries
- retrieve only information needed to answer
- pass relevant information efficiently to the LLM
- stream the final answer

Do not perform multiple sequential searches unless required for correctness.

---

# 20. NO HALLUCINATION

The system must not confidently invent:

- facts
- APIs
- functions
- company information
- people
- dates
- statistics
- technical behavior
- current information

If information is insufficient, the system should handle uncertainty rather than fabricate an answer.

---

# 21. AMBIGUOUS QUESTIONS

If ASR produces an incomplete or ambiguous question, do not confidently generate an unrelated answer.

The system should distinguish between:

- complete question
- incomplete question
- uncertain transcript
- potentially misrecognized terminology

Where necessary, wait for additional speech or use context.

---

# 22. ASR ERRORS MUST BE EXPECTED

Speech recognition can produce errors.

Technical terminology may be misrecognized.

Examples:

```text
"TensorFlow"
"Tensor flow"

"Kubernetes"
"Kuber net ease"

"polymorphism"
"poly morphism"
```

The question-processing layer should be designed to tolerate realistic ASR errors without blindly changing the user's meaning.

---

# 23. NEW QUESTION INVALIDATES OLD ANSWER

When a new question begins:

> The previous answer must not remain visually associated with the new question.

The system must clearly establish which answer belongs to which question.

---

# 24. STALE RESPONSE PROTECTION

If generation for Question A is still running and Question B arrives:

```text
Question A
    ↓
generation running

Question B arrives
    ↓
cancel / invalidate A
    ↓
generate B
```

Never allow a late response from Question A to overwrite Question B.

This is a critical realtime correctness rule.

---

# 25. CANCELLATION IS REQUIRED

Long-running work should be cancellable where the underlying technology supports it.

Potential cancellation points:

- speculative generation
- web search
- LLM generation
- UI streaming
- old question processing

Cancellation must prevent stale output from reaching the user.

---

# 26. SINGLE SOURCE OF TRUTH FOR CURRENT QUESTION

At any moment, the application must know which question is currently active.

All downstream output must be associated with the active question/session.

Do not rely on UI state alone.

---

# 27. MODULAR ARCHITECTURE

The system must remain modular.

Conceptual boundaries:

```text
Audio
 ↓
ASR
 ↓
EOU
 ↓
Question Processing
 ↓
Freshness Router
 ↓
Search / LLM
 ↓
Answer Streaming
 ↓
UI
```

Do not put the entire system into one giant file.

---

# 28. COMPONENTS MUST BE REPLACEABLE

Do not tightly couple the entire system to one provider unnecessarily.

Where practical, interfaces should allow components to be replaced.

For example:

```text
ASR interface
LLM interface
Search interface
Audio interface
```

This does NOT mean building an over-engineered abstraction framework.

Use lightweight interfaces only where they provide real value.

---

# 29. NVIDIA IS THE APPROVED PRIMARY STACK

The approved architecture is NVIDIA-centered.

Primary direction includes:

- NVIDIA Streaming ASR
- NVIDIA EOU / turn detection
- NVIDIA NIM / approved NVIDIA LLM
- Pipecat orchestration where specified
- NVIDIA ecosystem components where appropriate

Do not replace the approved NVIDIA architecture with another architecture merely because another vendor appears faster.

Alternative technologies may be evaluated only if explicitly requested.

---

# 30. NO ARCHITECTURE DRIFT

An agent must NOT independently decide:

> "I think another architecture is better, so I'll rebuild the system."

No.

If an alternative is genuinely necessary:

1. identify the issue
2. document it
3. explain the trade-off
4. request approval before changing the approved architecture

---

# 31. NO UNNECESSARY TECHNOLOGY

Do not add technology just because it is popular.

Every dependency must have a reason.

Avoid unnecessary:

- databases
- message queues
- microservices
- cloud services
- frameworks
- SDKs
- background workers
- caching systems
- orchestration systems

especially on the latency-critical path.

---

# 32. DATABASE IS NOT ON THE CRITICAL PATH

PostgreSQL or another database may be used later for:

- users
- sessions
- interview history
- analytics
- configuration

But database operations must not unnecessarily block:

```text
interviewer stops
→ answer generation
```

The realtime answer path must remain as short as possible.

---

# 33. AUTHENTICATION IS NOT ON THE CRITICAL PATH

Authentication/session initialization may happen before the interview.

Do not perform unnecessary authentication or database calls for every question.

---

# 34. UI MUST REMAIN SIMPLE

The core realtime UI should clearly communicate:

```text
LISTENING
QUESTION
ANSWER
```

The UI must prioritize:

- readability
- low visual noise
- immediate answer visibility
- current-question clarity

Do not add unnecessary dashboards or animations to the realtime answer surface.

---

# 35. PROGRESSIVE ANSWER RENDERING

The answer should appear progressively.

Do not wait for the entire answer if streaming output is available.

The UI must be optimized around:

> seeing the first useful answer quickly.

---

# 36. LATENCY MUST BE MEASURED END-TO-END

Never claim the system is "1 second" merely because one component reports 1 second.

Measure:

```text
T0 = interviewer stops speaking
T1 = EOU detected
T2 = question finalized
T3 = search/LLM begins
T4 = first answer content arrives
T5 = answer complete
```

Primary metric:

```text
T4 - T0
```

Secondary metrics:

```text
T1 - T0
T2 - T1
T4 - T2
T5 - T4
```

---

# 37. NEVER FABRICATE BENCHMARKS

Do not report:

- latency
- throughput
- accuracy
- GPU utilization
- search speed
- token speed

unless it was actually measured or is explicitly identified as an external benchmark.

Vendor benchmark ≠ project benchmark.

---

# 38. COMPONENT LATENCY MUST BE VISIBLE

The system should eventually make it possible to determine where latency is being spent.

Example:

```text
EOU:       120 ms
Question:   20 ms
Search:    280 ms
LLM TTFT:  310 ms
UI:         10 ms
-------------------
Total:     740 ms
```

These numbers are examples only.

Never fabricate measurements.

---

# 39. PERFORMANCE OPTIMIZATION ORDER

Optimize in this order:

```text
1. Correctness
2. Architecture
3. End-to-end latency
4. First-token latency
5. Throughput
6. Resource efficiency
7. Cost
```

Do not prematurely optimize a component that does not dominate end-to-end latency.

---

# 40. NO BLOCKING OPERATIONS ON THE REALTIME PATH

Avoid unnecessary synchronous/blocking work between:

```text
EOU
→
first answer content
```

Examples of problematic operations:

- database writes
- filesystem operations
- unnecessary logging
- unnecessary network calls
- expensive CPU processing
- model initialization

If something is not required to produce the answer, it should generally not block the answer.

---

# 41. ERROR HANDLING

Errors must be:

- explicit
- observable
- recoverable where possible
- safe

Never silently ignore errors.

Never use:

```text
except:
    pass
```

unless there is an explicitly documented reason.

---

# 42. FAIL SAFE

If a dependency fails:

- do not fabricate an answer
- do not display stale information as current
- do not silently use an unrelated answer
- clearly identify the failure internally
- recover where possible

Correct failure behavior is better than incorrect success.

---

# 43. SECRETS

Never commit:

- API keys
- tokens
- passwords
- private keys
- credentials
- cookies
- authorization headers

Use environment variables or the project's approved secret-management mechanism.

Never print secrets into logs.

Never place real credentials in documentation.

---

# 44. ENVIRONMENT VARIABLES

Use `.env.example` for documenting configuration.

Never commit `.env`.

Do not hardcode:

```text
API_KEY = "actual-secret"
```

---

# 45. DEPENDENCY DISCIPLINE

Before adding a dependency, ask:

1. Is it required?
2. Is it compatible with the approved architecture?
3. Does it materially improve the implementation?
4. Is there already an existing dependency that solves the problem?
5. Does it add latency or operational complexity?

If not necessary, do not add it.

---

# 46. TESTING IS REQUIRED

Every meaningful implementation change must be testable.

Tests should cover:

- normal behavior
- error behavior
- edge cases
- cancellation
- stale-response prevention where applicable
- configuration behavior

Do not write tests merely to increase test count.

---

# 47. NO FAKE IMPLEMENTATIONS

Never create code that pretends to perform a real operation.

Bad:

```text
def connect_to_nvidia():
    return True
```

if no NVIDIA connection exists.

Bad:

```text
answer = "AI processing complete"
```

if no model was actually called.

Mocks are allowed only in tests and must be clearly identified.

---

# 48. DOCUMENT REAL STATUS

Documentation must accurately reflect implementation status.

Use statuses such as:

```text
PLANNED
IN PROGRESS
IMPLEMENTED
TESTED
BLOCKED
DEPRECATED
```

Do not mark something `COMPLETE` merely because code was written.

---

# 49. PROGRESS.MD IS THE PROJECT MEMORY

After completing a meaningful task, update `progress.md`.

Record:

- what was completed
- what was tested
- what failed
- what remains
- next step
- important decisions

Do not erase historical progress.

---

# 50. DO NOT REPEAT COMPLETED WORK

Before implementing a task:

1. read `progress.md`
2. inspect the current code
3. determine what already exists
4. continue from the existing state

Do not rebuild an already completed component without reason.

---

# 51. ONE STEP AT A TIME

The project is intentionally divided into implementation steps.

An agent assigned to Step N should primarily complete Step N.

Do not silently implement future steps.

Example:

If assigned:

```text
STEP 1 — FOUNDATION
```

do not also implement:

```text
STEP 4 — ASR
STEP 5 — EOU
STEP 7 — LLM
```

unless explicitly instructed.

---

# 52. DO NOT CHANGE MULTIPLE MAJOR SYSTEMS AT ONCE

Avoid large unrelated changes.

If implementing ASR, do not simultaneously redesign:

- UI
- database
- authentication
- deployment

unless required.

Small controlled changes make debugging possible.

---

# 53. PRESERVE BACKWARD COMPATIBILITY

When changing an existing interface:

1. inspect all consumers
2. update dependent code
3. run tests
4. document the change

Never break another module unknowingly.

---

# 54. VALIDATE AFTER CHANGES

After meaningful changes:

```text
implement
→ test
→ diagnose
→ fix
→ test again
```

Do not stop after writing code.

---

# 55. IF SOMETHING FAILS

Never hide a failure.

Report:

```text
WHAT FAILED
WHY IT FAILED
WHAT WAS ATTEMPTED
WHAT REMAINS
```

If the issue requires a decision that conflicts with the architecture, stop and ask for approval.

---

# 56. WINDOWS / DEVELOPMENT ENVIRONMENT

The project should remain practical for local development.

Do not assume a Linux-only environment unless explicitly required.

If a dependency requires:

- Linux
- WSL
- Docker
- NVIDIA GPU
- specific CUDA version

document the requirement clearly before relying on it.

---

# 57. GPU REQUIREMENTS MUST BE EXPLICIT

Never assume the developer has a specific NVIDIA GPU.

Before requiring local GPU inference:

- identify the required hardware
- identify VRAM requirements
- identify CUDA/runtime requirements
- provide the approved deployment alternative if applicable

Do not make the entire project impossible to run merely because one component benefits from a GPU.

---

# 58. MODEL SELECTION

Do not change the approved model merely because another model is popular.

Model changes must consider:

- latency
- accuracy
- streaming support
- hardware requirements
- compatibility
- licensing
- deployment model

Any major model change requires explicit architectural approval.

---

# 59. CURRENT / LATEST QUESTIONS

If a question requires current information:

```text
Question
 ↓
Freshness detection
 ↓
Approved fast retrieval
 ↓
Relevant information
 ↓
NVIDIA LLM
 ↓
Concise answer
```

Do not treat model memory as authoritative for current information.

---

# 60. SECURITY AND PRIVACY

The system may process spoken interview content.

Therefore:

- minimize unnecessary retention
- do not permanently store audio unless explicitly required
- do not log raw sensitive conversation unnecessarily
- do not expose transcripts to unrelated services
- do not transmit data to unapproved services
- keep credentials secure

The system should process only what is required for its intended function.

---

# 61. NO UNAPPROVED EXTERNAL SERVICES

Do not introduce an external API/provider into the production architecture without checking:

- why it is needed
- latency impact
- privacy impact
- cost
- reliability
- compatibility
- architectural fit

The approved architecture takes precedence.

---

# 62. NO UI-ONLY SUCCESS

A feature is not complete because the UI displays something.

A feature is complete only when:

```text
backend logic
+
integration
+
error handling
+
testing
+
actual execution
```

have been validated as appropriate.

---

# 63. NO BACKEND-ONLY SUCCESS

Likewise, a realtime feature is not complete if the backend works but the user cannot reliably see the correct current answer.

End-to-end behavior matters.

---

# 64. END-TO-END VALIDATION

Eventually the complete system must be tested as:

```text
real voice
→ real ASR
→ real EOU
→ real question
→ real freshness decision
→ real search if required
→ real NVIDIA LLM
→ real streaming output
→ real UI
```

Mocks alone are insufficient for final validation.

---

# 65. FINAL PRODUCT RULE

The product must optimize for this experience:

```text
Interviewer asks
        ↓
System understands
        ↓
System decides whether freshness is needed
        ↓
System gets the correct information
        ↓
Answer begins appearing quickly
        ↓
Answer is concise and technically correct
```

The user should never have to wonder:

> "Is this answer for my current question?"

---

# 66. GOLDEN RULE

## FASTEST CORRECT ANSWER WINS.

Not:

> fastest answer

Not:

> longest answer

Not:

> most complicated architecture

Not:

> most technologies

The objective is:

> **The fastest reliable path to a correct, relevant, interview-ready answer.**

---

# 67. AGENT COMPLETION RULE

Before declaring any task complete, the agent MUST verify:

- Did I follow `rules.md`?
- Did I preserve `architecture.md`?
- Did I read `progress.md`?
- Did I avoid unnecessary scope?
- Did I test the implementation?
- Did I avoid fake functionality?
- Did I avoid secrets?
- Did I document important decisions?
- Did I update `progress.md`?
- Can the next agent continue without undoing my work?

If any answer is **NO**, the task is not complete.

---

# 68. FINAL PRINCIPLE

Build the system as an engineer, not as a demo generator.

Prefer:

```text
simple
correct
measurable
modular
testable
replaceable
low-latency
```

over:

```text
complex
fragile
bloated
unmeasured
tightly coupled
```

Every implementation decision must serve the final product objective.

**END OF RULES**