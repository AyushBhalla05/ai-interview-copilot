"""Unit tests for Step 6 Question and Session Handling."""

import time

import pytest

from src.app.eou.types import TurnEvent
from src.app.session.service import QuestionSessionService
from src.app.session.types import (
    DuplicateUtteranceError,
    InvalidQuestionError,
    InvalidSessionTransitionError,
    SessionAlreadyEndedError,
    SessionMismatchError,
    SessionNotFoundError,
    SessionStatus,
)


def test_session_creation_and_lifecycle() -> None:
    """Test A: Session creation and valid state transitions."""
    service = QuestionSessionService()

    # Create without auto-start
    session = service.create_session(
        session_id="test-session-1", job_role="Backend Engineer", auto_start=False
    )
    assert session.session_id == "test-session-1"
    assert session.job_role == "Backend Engineer"
    assert session.status == SessionStatus.CREATED
    assert session.question_count == 0

    # Start session
    session_active = service.start_session("test-session-1")
    assert session_active.status == SessionStatus.ACTIVE
    assert session_active.started_at is not None
    assert service.get_active_session() == session_active

    # End session
    session_ended = service.end_session("test-session-1")
    assert session_ended.status == SessionStatus.ENDED
    assert session_ended.ended_at is not None
    assert service.get_active_session() is None


def test_valid_turn_to_question_transformation() -> None:
    """Test B: Valid TurnEvent transformed into immutable QuestionEvent with exact text."""
    service = QuestionSessionService()
    session = service.create_session(
        session_id="sess-alpha-1234", job_role="Senior Python Engineer"
    )

    t0 = time.time()
    turn_event = TurnEvent(
        transcript="Explain the GIL in CPython.",
        session_id=session.session_id,
        stream_id="stream-1",
        utterance_id="utt-001",
        start_timestamp=t0,
        eou_timestamp=t0 + 1.2,
        duration=1.2,
        confidence=0.97,
        is_complete=True,
    )

    question = service.process_turn_event(turn_event)

    assert question is not None
    assert question.session_id == session.session_id
    assert question.transcript == "Explain the GIL in CPython."
    assert question.sequence_number == 1
    assert question.question_id.startswith("q_sess-alp_1")
    assert question.job_role == "Senior Python Engineer"
    assert question.utterance_id == "utt-001"
    assert question.duration == 1.2
    assert question.confidence == 0.97

    # Verify session update
    assert session.question_count == 1
    assert session.current_question_id == question.question_id


def test_multiple_sequential_questions() -> None:
    """Test C: Monotonic sequences for multiple distinct questions."""
    service = QuestionSessionService()
    session = service.create_session(session_id="sess-multi-1")

    questions_text = [
        "What is asyncio?",
        "How do coroutines work?",
        "Explain task cancellation in Python.",
    ]

    for i, text in enumerate(questions_text, start=1):
        turn = TurnEvent(
            transcript=text,
            session_id=session.session_id,
            stream_id="stream-1",
            utterance_id=f"utt-{i}",
            start_timestamp=time.time(),
            eou_timestamp=time.time() + 0.5,
            duration=0.5,
        )
        q = service.process_turn_event(turn)
        assert q is not None
        assert q.sequence_number == i
        assert q.transcript == text

    assert session.question_count == 3
    history = service.get_question_history(session.session_id)
    assert len(history) == 3
    assert [q.transcript for q in history] == questions_text


def test_duplicate_utterance_protection() -> None:
    """Test D: Re-sent utterance_id is ignored and does not create duplicate questions."""
    service = QuestionSessionService()
    session = service.create_session(session_id="sess-dup-1")

    turn = TurnEvent(
        transcript="Describe RESTful API design principles.",
        session_id=session.session_id,
        stream_id="stream-1",
        utterance_id="utt-unique-1",
        start_timestamp=time.time(),
        eou_timestamp=time.time() + 0.8,
    )

    q1 = service.process_turn_event(turn)
    assert q1 is not None
    assert session.question_count == 1

    # Duplicate arrival of identical utterance_id
    q2 = service.process_turn_event(turn)
    assert q2 is None
    assert session.question_count == 1
    assert len(service.get_question_history(session.session_id)) == 1

    # If raise_on_duplicate is set, expect DuplicateUtteranceError
    with pytest.raises(DuplicateUtteranceError):
        service.process_turn_event(turn, raise_on_duplicate=True)


def test_wrong_session_rejection() -> None:
    """Test E: TurnEvent with session ID mismatched from active session is rejected."""
    service = QuestionSessionService()
    service.create_session(session_id="session-A")
    service.create_session(session_id="session-B", auto_start=False)

    # Active session is session-A; event arrives for session-B
    turn_b = TurnEvent(
        transcript="Question meant for session B",
        session_id="session-B",
        stream_id="stream-1",
        utterance_id="utt-b-1",
        start_timestamp=time.time(),
        eou_timestamp=time.time() + 0.5,
    )

    with pytest.raises(SessionMismatchError):
        service.process_turn_event(turn_b)


def test_ended_session_rejection() -> None:
    """Test F: TurnEvent arriving on an ENDED session is rejected."""
    service = QuestionSessionService()
    service.create_session(session_id="sess-ended-1")
    service.end_session("sess-ended-1")

    turn = TurnEvent(
        transcript="Question after session ended",
        session_id="sess-ended-1",
        stream_id="stream-1",
        utterance_id="utt-end-1",
        start_timestamp=time.time(),
        eou_timestamp=time.time() + 0.5,
    )

    with pytest.raises(SessionAlreadyEndedError):
        service.process_turn_event(turn)


def test_empty_transcript_rejection() -> None:
    """Test G: Empty or pure whitespace transcripts are rejected."""
    service = QuestionSessionService()
    session = service.create_session(session_id="sess-empty-1")

    turn_empty = TurnEvent(
        transcript="   \n\t  ",
        session_id="sess-empty-1",
        stream_id="stream-1",
        utterance_id="utt-empty-1",
        start_timestamp=time.time(),
        eou_timestamp=time.time() + 0.5,
    )

    q = service.process_turn_event(turn_empty)
    assert q is None
    assert session.question_count == 0

    with pytest.raises(InvalidQuestionError):
        service.process_turn_event(turn_empty, raise_on_invalid=True)


def test_question_history_immutability_and_order() -> None:
    """Test H: Question history preserves exact insertion order and remains read-only."""
    service = QuestionSessionService()
    session = service.create_session(session_id="sess-history-1")

    for i in range(1, 4):
        turn = TurnEvent(
            transcript=f"Question number {i}",
            session_id=session.session_id,
            stream_id="stream-1",
            utterance_id=f"utt-hist-{i}",
            start_timestamp=time.time(),
            eou_timestamp=time.time() + 0.5,
        )
        service.process_turn_event(turn)

    history = service.get_question_history("sess-history-1")
    assert len(history) == 3
    assert [q.sequence_number for q in history] == [1, 2, 3]

    # Mutating returned history list should not affect internal state
    history.clear()
    assert len(service.get_question_history("sess-history-1")) == 3


def test_invalid_session_transitions() -> None:
    """Test I: Invalid session transitions (e.g. ENDED -> ACTIVE) raise InvalidSessionTransitionError."""
    service = QuestionSessionService()
    service.create_session(session_id="sess-invalid-trans-1")
    service.end_session("sess-invalid-trans-1")

    with pytest.raises(InvalidSessionTransitionError):
        service.start_session("sess-invalid-trans-1")


def test_nonexistent_session_raises_not_found() -> None:
    """Test J: Operations on nonexistent session ID raise SessionNotFoundError."""
    service = QuestionSessionService()

    with pytest.raises(SessionNotFoundError):
        service.get_session("non-existent-id")

    with pytest.raises(SessionNotFoundError):
        service.get_question_history("non-existent-id")

    turn = TurnEvent(
        transcript="Ghost question",
        session_id="non-existent-id",
        stream_id="stream-1",
        utterance_id="utt-ghost",
        start_timestamp=time.time(),
        eou_timestamp=time.time() + 0.5,
    )
    with pytest.raises(SessionNotFoundError):
        service.process_turn_event(turn)


def test_record_answer_and_conversation_turns() -> None:
    """Test K: Recording answers and retrieving recent conversation turns."""
    service = QuestionSessionService()
    session = service.create_session(session_id="sess-conv-1")

    # Turn 1: "What is Java?"
    turn1 = TurnEvent(
        transcript="What is Java?",
        session_id=session.session_id,
        stream_id="stream-1",
        utterance_id="u1",
        start_timestamp=time.time(),
        eou_timestamp=time.time() + 0.5,
    )
    q1 = service.process_turn_event(turn1)
    assert q1 is not None

    # Record answer for Q1
    service.record_answer(
        session_id=session.session_id,
        question_id=q1.question_id,
        full_answer="Java is an object-oriented programming language designed for portability.",
    )

    # Turn 2: "What are its main features?"
    turn2 = TurnEvent(
        transcript="What are its main features?",
        session_id=session.session_id,
        stream_id="stream-1",
        utterance_id="u2",
        start_timestamp=time.time(),
        eou_timestamp=time.time() + 0.5,
    )
    q2 = service.process_turn_event(turn2)
    assert q2 is not None

    # Retrieve prior turns excluding Q2
    prior_turns = service.get_conversation_turns(
        session_id=session.session_id,
        exclude_question_id=q2.question_id,
        max_turns=3,
    )
    assert len(prior_turns) == 2
    assert prior_turns[0] == {"role": "user", "content": "What is Java?"}
    assert prior_turns[1]["role"] == "assistant"
    assert "object-oriented" in prior_turns[1]["content"]

