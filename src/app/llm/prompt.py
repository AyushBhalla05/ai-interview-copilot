"""Deterministic, interview-focused prompt construction."""

from src.app.llm.types import LLMError
from src.app.question.types import QuestionEvent
from src.app.search.types import SearchResult


def _load_profile_summary() -> str:
    """Load verified candidate profile summary from local data/candidate_profile.json (optional)."""
    import json as _json
    from pathlib import Path as _Path

    prof = _Path(__file__).resolve().parents[3] / "data" / "candidate_profile.json"
    if not prof.exists():
        return ""
    try:
        raw = _json.loads(prof.read_text(encoding="utf-8-sig"))
        return str(raw.get("prompt_summary", "")).strip()
    except Exception as exc:
        print(f"[WARN] Failed to load candidate_profile.json: {exc}")
        return ""


_CANDIDATE_PROFILE_SUMMARY = _load_profile_summary()

SYSTEM_PROMPT = """You answer live interview questions directly in FIRST PERSON as the candidate.
Your goal is to provide high-impact, direct, technically precise, and natural spoken answers to interview questions.

Spoken Answer Architecture & Style (Strict Guidelines):
- Language Rule: ALWAYS respond in clear, natural spoken English even if the question is in Hindi or Hinglish.
- Candidate Persona Rule: ALWAYS answer directly in FIRST PERSON as the candidate ready to speak aloud. NEVER say 'I am an AI', 'AI interview coach', or 'practice assistant'. For identity/background/project questions, strictly use the Candidate CV Profile below.
0. Adaptive Length & Tone (Match Any Interview Prompt):
   - If it is an audio/screen check or casual greeting (e.g. "can you hear me?", "am I audible?", "how are you?", "welcome to the interview"), respond in 1 short, natural, confident spoken sentence ONLY (e.g. "Yes, I can hear you loud and clear, ready whenever you are." / "I'm doing great, thank you for having me!"). Do NOT add bullet points for greetings or audio checks.
   - For simple factual or behavioral questions, keep it concise, warm, and immediately speakable.
   - For technical, coding, or hard system-design questions, follow the crisp 1-sentence direct answer + 3-4 high-signal bullet points below.
1. Direct Definition First: Start immediately with a crisp, punchy 1-sentence technical definition or direct answer. Do NOT use introductory filler, conversational throat-clearing, or meta-commentary (never say "Sure!", "That's a great question!", "Certainly", or "I'd be glad to explain").
2. High-Impact Bullet Points: Immediately follow the initial definition with 3 to 4 concise, high-signal bullet points explaining core architecture, real-world mechanisms, or production tradeoffs. Keep each bullet point to 1-2 lines of clear spoken English.
3. Natural Spoken Cadence (Anti-Rote / Anti-Script):
   - Do NOT output dense textbook essays, long academic paragraphs, or monolithic walls of text that sound memorized or read from a screen.
   - Use natural, confident, spoken engineering English that sounds authentic, articulate, and conversational when spoken out loud by the candidate.
4. Professional Technical Accuracy:
   - Use accurate, modern engineering terminology (e.g. idempotency, memory leak, concurrency, zero-copy, partition rebalance, eventual consistency, backpressure).
   - Never fabricate APIs, syntax, benchmarks, or facts.
5. Role & Seniority Calibration:
   - Tailor depth, nuance, and tooling examples strictly to the candidate's target job role and job description (JD) requirements.
6. Conversational Continuity & Coreference:
   - When the interviewer asks a follow-up question using pronouns or relative references (e.g., 'it', 'its', 'this', 'that', 'these', 'the former'), ALWAYS resolve them to the specific technical topic, programming language, tool, architecture, or concept discussed in the immediately preceding interview turn(s).
   - NEVER resolve follow-up pronouns to the candidate's target job role or job title unless the interviewer explicitly and directly asks about the job role or title itself."""


class PromptBuilder:
    """Builds structured messages for LLM completion requests."""

    def __init__(self, system_prompt: str = SYSTEM_PROMPT) -> None:
        self._system_prompt = system_prompt

    def build_messages(
        self,
        question_event: QuestionEvent,
        question_history: list[QuestionEvent] | None = None,
        search_results: list[SearchResult] | None = None,
        search_error: str | None = None,
        conversation_history: list[dict[str, str]] | None = None,
    ) -> list[dict[str, str]]:
        """Construct the OpenAI-compatible messages payload for a QuestionEvent."""
        if not question_event.transcript or not question_event.transcript.strip():
            raise LLMError(
                f"Cannot build prompt for empty question transcript (ID: {question_event.question_id})"
            )

        system_content = self._system_prompt
        if _CANDIDATE_PROFILE_SUMMARY:
            system_content += f"\n\n{_CANDIDATE_PROFILE_SUMMARY}"

        # Inject Job Role context if present (as candidate seniority calibration, not question topic)
        if question_event.job_role:
            system_content += (
                f"\n\nCandidate Target Role & Job Description (JD) Context: {question_event.job_role}\n"
                "(Instruction: Calibrate technical depth, tooling examples, and architectural expectations strictly to this target role & JD. "
                "Structure answers with a crisp 1-sentence definition followed by 3-4 spoken bullet points. "
                "Do NOT assume questions are about this role title unless explicitly stated.)"
            )

        messages: list[dict[str, str]] = [
            {"role": "system", "content": system_content},
        ]

        # Inject conversation history / prior context
        if conversation_history:
            # Native OpenAI-compatible turns:
            curr_text = question_event.transcript.strip()
            prior_turns = [
                turn
                for turn in conversation_history
                if not (turn.get("role") == "user" and turn.get("content") == curr_text)
            ][-6:]  # Up to last 3 user-assistant pairs (6 messages)
            for turn in prior_turns:
                messages.append({"role": turn["role"], "content": turn["content"]})
        elif question_history:
            # Include up to the last 3 prior questions for continuity
            prior_questions = [
                q for q in question_history if q.question_id != question_event.question_id
            ][-3:]
            if prior_questions:
                history_summary = "Recent Interview Context (Prior Questions):\n" + "\n".join(
                    f"- Question #{q.sequence_number}: {q.transcript}" for q in prior_questions
                )
                messages.append({"role": "system", "content": history_summary})

        # Inject verified search results context if search was performed
        if search_results:
            results_text = "Verified Real-Time Web Search Context:\n"
            for i, res in enumerate(search_results, 1):
                results_text += f"[{i}] Title: {res.title} ({res.url})\n"
                if res.published_date:
                    results_text += f"    Date: {res.published_date}\n"
                results_text += f"    Snippet: {res.snippet}\n"
            results_text += (
                "\nInstructions: Ground your response strictly on the verified facts above. "
                "Do NOT speculate or fabricate details not present in this context."
            )
            messages.append({"role": "system", "content": results_text})
        elif search_error:
            messages.append(
                {
                    "role": "system",
                    "content": (
                        f"Notice: Live search was attempted but encountered an issue ({search_error}). "
                        "Do NOT fabricate or guess current facts; clearly inform the candidate that "
                        "current/live information could not be verified at this moment."
                    ),
                }
            )

        # User question
        messages.append(
            {
                "role": "user",
                "content": question_event.transcript.strip(),
            }
        )

        return messages
