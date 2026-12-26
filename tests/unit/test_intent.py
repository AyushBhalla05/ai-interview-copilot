"""Unit tests for Speech Intent classifier."""

from src.app.audio.intent import SpeechIntent, classify_interview_speech


def test_classify_technical_questions() -> None:
    assert classify_interview_speech("What is opera cloud") == SpeechIntent.TECHNICAL_QUESTION
    assert classify_interview_speech("What is Kafka?") == SpeechIntent.TECHNICAL_QUESTION
    assert classify_interview_speech("Explain database indexing in PostgreSQL") == SpeechIntent.TECHNICAL_QUESTION
    assert classify_interview_speech("What are its key components?") == SpeechIntent.TECHNICAL_QUESTION
    assert classify_interview_speech("How does Redis handle persistence?") == SpeechIntent.TECHNICAL_QUESTION
    assert classify_interview_speech("Difference between process and thread") == SpeechIntent.TECHNICAL_QUESTION
    assert classify_interview_speech("Can you tell me what is Docker?") == SpeechIntent.TECHNICAL_QUESTION


def test_classify_nudge_pacing() -> None:
    # User's exact live interview case:
    assert classify_interview_speech("jldi bataiye ayush ji") == SpeechIntent.NUDGE_PACING
    assert classify_interview_speech("jaldi bataiye") == SpeechIntent.NUDGE_PACING
    assert classify_interview_speech("jaldi batao") == SpeechIntent.NUDGE_PACING
    assert classify_interview_speech("bataiye ayush ji") == SpeechIntent.NUDGE_PACING
    assert classify_interview_speech("take your time") == SpeechIntent.NUDGE_PACING
    assert classify_interview_speech("any thoughts on this?") == SpeechIntent.NUDGE_PACING
    assert classify_interview_speech("kuch idea hai aapko?") == SpeechIntent.NUDGE_PACING
    assert classify_interview_speech("are you there?") == SpeechIntent.NUDGE_PACING


def test_classify_audio_connection_checks() -> None:
    assert classify_interview_speech("can you hear me") == SpeechIntent.AUDIO_CHECK
    assert classify_interview_speech("am i audible") == SpeechIntent.AUDIO_CHECK
    assert classify_interview_speech("awaz aa rahi hai meri?") == SpeechIntent.AUDIO_CHECK
    assert classify_interview_speech("can you see my screen?") == SpeechIntent.AUDIO_CHECK


def test_classify_chitchat_and_admin() -> None:
    assert classify_interview_speech("good morning ayush") == SpeechIntent.CHITCHAT_ADMIN
    assert classify_interview_speech("how are you doing today") == SpeechIntent.CHITCHAT_ADMIN
    assert classify_interview_speech("ek second ruko") == SpeechIntent.CHITCHAT_ADMIN
    assert classify_interview_speech("give me a second") == SpeechIntent.CHITCHAT_ADMIN
    assert classify_interview_speech("let me check your resume") == SpeechIntent.CHITCHAT_ADMIN


def test_classify_fillers() -> None:
    assert classify_interview_speech("ok") == SpeechIntent.FILLER_ACKNOWLEDGEMENT
    assert classify_interview_speech("okay") == SpeechIntent.FILLER_ACKNOWLEDGEMENT
    assert classify_interview_speech("yeah") == SpeechIntent.FILLER_ACKNOWLEDGEMENT
    assert classify_interview_speech("got it") == SpeechIntent.FILLER_ACKNOWLEDGEMENT
    assert classify_interview_speech("theek hai") == SpeechIntent.FILLER_ACKNOWLEDGEMENT
