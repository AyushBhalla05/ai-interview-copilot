"""Question and Session handling service implementing TurnEvent -> QuestionEvent transformation."""

import time
import uuid
from collections.abc import AsyncIterator

from src.app.eou.types import TurnEvent
from src.app.logging.logger import get_logger
from src.app.question.types import QuestionEvent
from src.app.session.types import (
    DuplicateUtteranceError,
    InvalidQuestionError,
    InvalidSessionTransitionError,
    Session,
    SessionAlreadyEndedError,
    SessionMismatchError,
    SessionNotActiveError,
    SessionNotFoundError,
    SessionStatus,
)

logger = get_logger("session.service")


class QuestionSessionService:
    """Manages interview sessions, question history, and TurnEvent -> QuestionEvent transformation."""

    def __init__(self) -> None:
        self._sessions: dict[str, Session] = {}
        self._question_history: dict[str, list[QuestionEvent]] = {}
        self._answer_history: dict[str, dict[str, str]] = {}
        self._seen_utterances: dict[str, set[str]] = {}
        self._active_session_id: str | None = None


    def create_session(
        self,
        session_id: str | None = None,
        job_role: str | None = None,
        auto_start: bool = True,
    ) -> Session:
        """Create a new interview preparation session."""
        sid = session_id or str(uuid.uuid4())
        if sid in self._sessions:
            logger.warning(f"Session {sid} already exists, returning existing session")
            return self._sessions[sid]

        session = Session(
            session_id=sid,
            created_at=time.time(),
            status=SessionStatus.CREATED,
            job_role=job_role,
            question_count=0,
            current_question_id=None,
        )
        self._sessions[sid] = session
        self._question_history[sid] = []
        self._answer_history[sid] = {}
        self._seen_utterances[sid] = set()

        logger.info(f"Created session {sid} (job_role={job_role})")

        if auto_start:
            return self.start_session(sid)
        return session

    def start_session(self, session_id: str) -> Session:
        """Transition a session from CREATED to ACTIVE."""
        session = self.get_session(session_id)
        if session.status == SessionStatus.ACTIVE:
            logger.debug(f"Session {session_id} is already ACTIVE")
            self._active_session_id = session_id
            return session

        if session.status == SessionStatus.ENDED:
            raise InvalidSessionTransitionError(
                f"Cannot start session {session_id} because it is already ENDED"
            )

        session.status = SessionStatus.ACTIVE
        session.started_at = time.time()
        self._active_session_id = session_id
        logger.info(f"Started session {session_id} (status=ACTIVE)")
        return session

    def end_session(self, session_id: str) -> Session:
        """Transition a session to ENDED status."""
        session = self.get_session(session_id)
        if session.status == SessionStatus.ENDED:
            logger.debug(f"Session {session_id} is already ENDED")
            return session

        session.status = SessionStatus.ENDED
        session.ended_at = time.time()
        if self._active_session_id == session_id:
            self._active_session_id = None

        logger.info(f"Ended session {session_id} (total_questions={session.question_count})")
        return session

    def get_session(self, session_id: str) -> Session:
        """Retrieve a session by its ID."""
        if session_id not in self._sessions:
            raise SessionNotFoundError(f"Session {session_id} not found")
        return self._sessions[session_id]

    def get_active_session(self) -> Session | None:
        """Return the currently active session, if any."""
        if self._active_session_id and self._active_session_id in self._sessions:
            sess = self._sessions[self._active_session_id]
            if sess.status == SessionStatus.ACTIVE:
                return sess
        return None

    def get_question_history(self, session_id: str) -> list[QuestionEvent]:
        """Return the ordered question history for a session (read-only copy)."""
        if session_id not in self._question_history:
            raise SessionNotFoundError(f"Session {session_id} not found")
        return list(self._question_history[session_id])

    def record_answer(self, session_id: str, question_id: str, full_answer: str) -> None:
        """Record completed answer text for a question in a session."""
        if session_id not in self._answer_history:
            self._answer_history[session_id] = {}
        self._answer_history[session_id][question_id] = full_answer
        logger.debug(
            f"Recorded answer for question {question_id} in session {session_id} ({len(full_answer)} chars)"
        )

    def get_conversation_turns(
        self,
        session_id: str,
        exclude_question_id: str | None = None,
        max_turns: int = 3,
    ) -> list[dict[str, str]]:
        """Return recent alternating user/assistant turns for conversational continuity.
        
        Formats the last `max_turns` question/answer pairs as native OpenAI-compatible messages.
        Long answers are concisely truncated to preserve prompt space and low TTFT.
        """
        turns: list[dict[str, str]] = []
        if session_id not in self._question_history:
            return turns

        questions = [
            q
            for q in self._question_history[session_id]
            if not exclude_question_id or q.question_id != exclude_question_id
        ]
        answers = self._answer_history.get(session_id, {})

        recent_questions = questions[-max_turns:]
        for q in recent_questions:
            if not q.transcript or not q.transcript.strip():
                continue
            turns.append({"role": "user", "content": q.transcript.strip()})
            ans = answers.get(q.question_id)
            if ans and ans.strip():
                clean_ans = ans.strip()
                # Keep prompt compact and avoid token bloat (max 600 chars per turn)
                if len(clean_ans) > 600:
                    clean_ans = clean_ans[:600] + "..."
                turns.append({"role": "assistant", "content": clean_ans})

        return turns


    def process_turn_event(
        self,
        turn_event: TurnEvent,
        raise_on_duplicate: bool = False,
        raise_on_invalid: bool = False,
    ) -> QuestionEvent | None:
        """Transform a completed TurnEvent into an immutable QuestionEvent.

        Applies session validation, duplicate utterance protection, empty transcript rejection,
        and monotonic sequence assignment.
        """
        session_id = turn_event.session_id

        # 1. Validate Session Exists
        if session_id not in self._sessions:
            raise SessionNotFoundError(f"Session {session_id} not found for TurnEvent")

        session = self._sessions[session_id]

        # 2. Validate Session Status & Mismatch
        if session.status == SessionStatus.ENDED:
            raise SessionAlreadyEndedError(
                f"Cannot process TurnEvent for ENDED session {session_id}"
            )
        if session.status != SessionStatus.ACTIVE:
            if self._active_session_id and self._active_session_id != session_id:
                raise SessionMismatchError(
                    f"TurnEvent session_id '{session_id}' does not match active session '{self._active_session_id}'"
                )
            raise SessionNotActiveError(
                f"Session {session_id} is in state {session.status}, must be ACTIVE"
            )

        # 4. Duplicate Utterance Protection
        if turn_event.utterance_id in self._seen_utterances[session_id]:
            logger.debug(
                f"Duplicate utterance {turn_event.utterance_id} ignored for session {session_id}"
            )
            if raise_on_duplicate:
                raise DuplicateUtteranceError(
                    f"Duplicate utterance {turn_event.utterance_id} in session {session_id}"
                )
            return None

        # 5. Empty / Whitespace Transcript Validation
        clean_text = turn_event.transcript.strip()
        if not clean_text:
            logger.debug(f"Empty transcript rejected for utterance {turn_event.utterance_id}")
            if raise_on_invalid:
                raise InvalidQuestionError(
                    f"Empty transcript for utterance {turn_event.utterance_id}"
                )
            return None

        # 6. Monotonic Sequence and Unique Question ID
        seq = session.question_count + 1
        sid_prefix = session_id[:8] if len(session_id) >= 8 else session_id
        question_id = f"q_{sid_prefix}_{seq}"

        # 7. Create Immutable QuestionEvent (exact transcript preserved)
        question_event = QuestionEvent(
            session_id=session_id,
            question_id=question_id,
            utterance_id=turn_event.utterance_id,
            stream_id=turn_event.stream_id,
            transcript=clean_text,
            timestamp=turn_event.eou_timestamp or time.time(),
            sequence_number=seq,
            duration=turn_event.duration,
            confidence=turn_event.confidence,
            job_role=session.job_role,
            raw_metadata={
                "start_timestamp": turn_event.start_timestamp,
                "eou_timestamp": turn_event.eou_timestamp,
                "final_timestamp": turn_event.final_timestamp,
                "latency_to_eou_ms": turn_event.latency_to_eou_ms,
                "source": turn_event.source,
            },
        )

        # 8. Mutate Session State & Question History
        session.question_count = seq
        session.current_question_id = question_id
        self._seen_utterances[session_id].add(turn_event.utterance_id)
        self._question_history[session_id].append(question_event)

        logger.info(
            f"Created QuestionEvent [{question_id}] seq={seq} session={session_id}: '{clean_text}'"
        )
        return question_event

    async def stream_questions(
        self, turn_stream: AsyncIterator[TurnEvent]
    ) -> AsyncIterator[QuestionEvent]:
        """Asynchronously consume TurnEvents and yield validated QuestionEvents."""
        async for turn in turn_stream:
            question = self.process_turn_event(turn)
            if question is not None:
                yield question
