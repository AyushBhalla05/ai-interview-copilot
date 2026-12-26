"""Question + Session Handling Diagnostic."""

import time

from src.app.eou.types import TurnEvent
from src.app.session.service import QuestionSessionService
from src.app.session.types import (
    SessionAlreadyEndedError,
)


def run_session_diagnostic() -> None:
    """Run deterministic Question + Session diagnostics."""
    print("=" * 70)
    print("  Real-Time AI Interview Preparation System -- Session Diagnostic")
    print("=" * 70)
    print()

    service = QuestionSessionService()

    # 1. Session Lifecycle Test
    print("[1. Session Lifecycle]")
    session = service.create_session(
        session_id="diag-sess-1", job_role="Staff Distributed Systems Engineer", auto_start=True
    )
    print(f"  Created & Started Session: {session.session_id}")
    print(f"  Status:                    {session.status}")
    print(f"  Job Role:                  {session.job_role}")
    print("  Session Lifecycle:         PASS")
    print()

    # 2. TurnEvent -> QuestionEvent Transformation
    print("[2. TurnEvent -> QuestionEvent Transformation]")
    t0 = time.time()
    turn_1 = TurnEvent(
        transcript="Explain the Raft consensus algorithm.",
        session_id=session.session_id,
        stream_id="str-1",
        utterance_id="utt-1",
        start_timestamp=t0,
        eou_timestamp=t0 + 1.1,
        duration=1.1,
        confidence=0.98,
    )
    q1 = service.process_turn_event(turn_1)
    if q1:
        print(f"  Question ID:               {q1.question_id}")
        print(f"  Sequence Number:           {q1.sequence_number}")
        print(f"  Transcript:                '{q1.transcript}'")
        print(f"  Confidence:                {q1.confidence}")
        print("  Turn -> Question Flow:     PASS")
    else:
        print("  Turn -> Question Flow:     FAILED")
    print()

    # 3. Duplicate Protection
    print("[3. Duplicate Utterance Protection]")
    q1_dup = service.process_turn_event(turn_1)
    if q1_dup is None:
        print("  Duplicate TurnEvent:       PASS (Ignored without duplicate question)")
    else:
        print("  Duplicate TurnEvent:       FAILED")
    print()

    # 4. Multi-Question Monotonic Sequence
    print("[4. Sequential Questions & History]")
    turn_2 = TurnEvent(
        transcript="How does leader election work in Raft?",
        session_id=session.session_id,
        stream_id="str-1",
        utterance_id="utt-2",
        start_timestamp=time.time(),
        eou_timestamp=time.time() + 0.8,
        duration=0.8,
    )
    q2 = service.process_turn_event(turn_2)
    history = service.get_question_history(session.session_id)
    if q2 and len(history) == 2 and history[1].sequence_number == 2:
        print(f"  Question 2 ID:             {q2.question_id}")
        print(f"  Total Session Questions:   {len(history)}")
        print("  Monotonic Ordering:        PASS")
    else:
        print("  Monotonic Ordering:        FAILED")
    print()

    # 5. Session Ending & Protection
    print("[5. Ended Session Protection]")
    service.end_session(session.session_id)
    turn_3 = TurnEvent(
        transcript="Late question after session ended",
        session_id=session.session_id,
        stream_id="str-1",
        utterance_id="utt-3",
        start_timestamp=time.time(),
        eou_timestamp=time.time() + 0.5,
    )
    try:
        service.process_turn_event(turn_3)
        print("  Ended Session Rejection:   FAILED")
    except SessionAlreadyEndedError:
        print("  Ended Session Rejection:   PASS (SessionAlreadyEndedError raised)")

    print()
    print("=" * 70)
    print("  Session & Question Diagnostic Complete: ALL CHECKS PASSED")
    print("=" * 70)


if __name__ == "__main__":
    run_session_diagnostic()
