"""Speech Intent and Utterance Classifier for Real-Time Interviews.

Differentiates actual technical interview questions from:
1. Pacing / Nudge remarks ("jaldi bataiye ayush ji", "take your time", "any idea?")
2. Audio / Connection checks ("can you hear me", "am i audible", "awaz aa rahi hai")
3. Casual chitchat / Administrative banter ("how are you", "ek second ruko")
4. Short filler acknowledgments ("ok", "yeah", "got it", "theek hai")
"""

from __future__ import annotations

import re
from enum import StrEnum

from src.app.logging.logger import get_logger

logger = get_logger("audio.intent")


class SpeechIntent(StrEnum):
    """Categorized intent of a spoken utterance in an interview session."""

    TECHNICAL_QUESTION = "TECHNICAL_QUESTION"
    NUDGE_PACING = "NUDGE_PACING"
    AUDIO_CHECK = "AUDIO_CHECK"
    CHITCHAT_ADMIN = "CHITCHAT_ADMIN"
    FILLER_ACKNOWLEDGEMENT = "FILLER_ACKNOWLEDGEMENT"


CONVERSATIONAL_FILLERS = {
    "ok", "okay", "yeah", "yes", "yep", "got it", "right", "all right",
    "alright", "cool", "sure", "fine", "understood", "makes sense",
    "great", "nice", "uh huh", "uhhuh", "hmm", "hm", "thank you",
    "thanks", "go ahead", "perfect", "good", "no problem", "sounds good",
    "haan", "theek hai", "sahi hai", "accha", "achha", "done", "clear",
}

AUDIO_CHECK_PATTERNS = [
    r"\b(can you hear me|am i audible|are you audible)\b",
    r"\b(hear me|audible)\b",
    r"\b(awaz aa rahi|aawaz aa rahi|awaz aa rhi|sun pa rahe)\b",
    r"\b(can you see my screen|screen dikh rahi|screen visible)\b",
    r"\b(mic check|audio check|testing mic)\b",
]

CHITCHAT_PATTERNS = [
    r"^(hello|hi|hey|namaste|good morning|good afternoon|good evening)\b",
    r"\b(how are you|how are you doing|kaise ho|sab theek|sab badhiya)\b",
    r"\b(give me a second|one second|wait a second|wait a minute|ek second|ek minute|hold on)\b",
    r"\b(let me check your resume|opening your resume|resume dekh raha|profile dekh raha)\b",
    r"\b(let's start|chalo start karte|chalo shuru karte)\b",
]

# Nudges where interviewer prompts the candidate to hurry, answer, or think
NUDGE_KEYWORDS = [
    r"\b(jaldi|jldi)\b",
    r"\b(bataiye|batao|boliye|bolo)\b",
    r"\b(hurry|quickly|fast)\b",
    r"\b(any idea|any thoughts|kuch idea|kuch pata)\b",
    r"\b(take your time|think about it|soch ke|sochiye)\b",
    r"\b(are you there|sun rahe ho|kuch to bolo|kuch boliye)\b",
    r"\b(please answer|can you answer|answer me)\b",
]

TECHNICAL_QUESTION_TRIGGERS = [
    r"\b(what is|what are|what does|whats|what's)\b",
    r"\b(how does|how do|how can|how to|how would)\b",
    r"\b(why do|why does|why is|why are)\b",
    r"\b(explain|difference between|compare|differentiate|describe)\b",
    r"\b(pros and cons|tradeoffs|trade-offs|advantages|drawbacks)\b",
    r"\b(architecture|lifecycle|mechanism|internals|pattern)\b",
    r"\b(kya hota hai|kya hai|kaise kaam karta|antar kya hai|farak kya hai)\b",
]


def classify_interview_speech(
    text: str,
    has_active_question: bool = False,
) -> SpeechIntent:
    """Classify spoken interview utterance into actionable intent.

    Args:
        text: Raw transcribed speech text.
        has_active_question: True if an earlier question is currently in-flight / generating.

    Returns:
        SpeechIntent indicating whether this is a technical question, nudge, audio check, or chitchat.
    """
    clean_text = text.strip()
    if not clean_text or len(clean_text) < 2:
        return SpeechIntent.FILLER_ACKNOWLEDGEMENT

    lower = clean_text.lower()
    normalized = re.sub(r"[^\w\s]", "", lower).strip()

    # 1. Exact filler check
    if normalized in CONVERSATIONAL_FILLERS:
        return SpeechIntent.FILLER_ACKNOWLEDGEMENT

    # 2. Audio / Connection checks
    for pat in AUDIO_CHECK_PATTERNS:
        if re.search(pat, lower):
            return SpeechIntent.AUDIO_CHECK

    # 3. Chitchat / Administrative banter
    for pat in CHITCHAT_PATTERNS:
        if re.search(pat, lower):
            # If it's a pure greeting / pleasantry without technical question triggers
            has_tech_q = any(re.search(tp, lower) for tp in TECHNICAL_QUESTION_TRIGGERS)
            if not has_tech_q:
                return SpeechIntent.CHITCHAT_ADMIN

    # 4. Check for Nudge / Pacing prompts
    has_nudge_words = any(re.search(np, lower) for np in NUDGE_KEYWORDS)
    if has_nudge_words:
        # Check if the sentence ALSO has a full technical question trigger
        # E.g., "Can you tell me what is Docker?" has a real technical question
        # Whereas "jldi bataiye ayush ji", "batao bhai", "can you tell me quickly?" are pure nudges
        has_tech_q = any(re.search(tp, lower) for tp in TECHNICAL_QUESTION_TRIGGERS)
        if not has_tech_q:
            # Pure nudge / hurry-up
            return SpeechIntent.NUDGE_PACING

    # 5. Question heuristic
    # If it has technical question trigger words or ends with a question mark
    has_tech_trigger = any(re.search(tp, lower) for tp in TECHNICAL_QUESTION_TRIGGERS)
    if has_tech_trigger or clean_text.endswith("?"):
        return SpeechIntent.TECHNICAL_QUESTION

    # If it's a short 1-4 word utterance without technical triggers and an active question is running,
    # it's likely conversational chatter or thinking aloud
    word_count = len(normalized.split())
    if word_count <= 4 and not has_tech_trigger:
        if has_active_question:
            # During active question generation, short non-question utterances are conversational
            return SpeechIntent.CHITCHAT_ADMIN

    # Default to technical question if it has substantial content
    return SpeechIntent.TECHNICAL_QUESTION
