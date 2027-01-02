"""Realtime Pipeline Adapter bridging backend domain pipeline to frontend WebSocket events."""

from __future__ import annotations

import asyncio
import re
import time
import uuid
from typing import Any

from src.app.audio.intent import SpeechIntent, classify_interview_speech
from src.app.audio.speech_processor import LiveSessionSpeechRecognizer
from src.app.audio.websocket_source import WebSocketAudioSource
from src.app.eou.types import TurnEvent
from src.app.logging.logger import get_logger
from src.app.search.orchestrator import SearchAugmentedPipeline
from src.app.session.service import QuestionSessionService
from src.app.session.types import (
    DuplicateUtteranceError,
    InvalidQuestionError,
    SessionAlreadyEndedError,
    SessionError,
    SessionNotFoundError,
    SessionStatus,
)
from src.app.streaming.manager import ConnectionManager
from src.app.streaming.types import (
    ClientAction,
    create_answer_chunk_event,
    create_answer_completed_event,
    create_answer_started_event,
    create_error_event,
    create_listening_started_event,
    create_listening_stopped_event,
    create_question_final_event,
    create_question_partial_event,
    create_session_connected_event,
    create_session_ended_event,
    create_session_started_event,
)

logger = get_logger("streaming.adapter")

def _load_instant_answers() -> list[tuple[re.Pattern[str], str]]:
    """Load fixed instant Q&A regex patterns from local candidate_profile.json (if present)."""
    import json as _json
    from pathlib import Path as _Path

    prof = _Path(__file__).resolve().parents[3] / "data" / "candidate_profile.json"
    if not prof.exists():
        logger.warning("candidate_profile.json not found at %s", prof)
        return []
    try:
        raw = _json.loads(prof.read_text(encoding="utf-8-sig"))
        out: list[tuple[re.Pattern[str], str]] = []
        for item in raw.get("instant_answers", []):
            pat, ans = item.get("pattern", ""), item.get("answer", "")
            if pat and ans:
                out.append((re.compile(pat, re.IGNORECASE), ans))
        logger.info("Loaded %d instant answers from data/candidate_profile.json", len(out))
        return out
    except Exception as exc:
        logger.warning("Failed to load candidate_profile.json: %s", exc)
        return []


_INSTANT_ANSWERS = _load_instant_answers()


class RealtimePipelineAdapter:
    """Orchestrates incoming client WebSocket actions and routes domain pipeline events."""

    def __init__(
        self,
        session_service: QuestionSessionService,
        pipeline: SearchAugmentedPipeline,
        connection_manager: ConnectionManager | None = None,
    ) -> None:
        self.session_service = session_service
        self.pipeline = pipeline
        self.manager = connection_manager or ConnectionManager()
        # Track active question tasks per session for cancellation
        self._active_question_tasks: dict[str, asyncio.Task[None]] = {}
        # Track audio sources for incoming browser PCM streams
        self._session_audio_sources: dict[str, WebSocketAudioSource] = {}
        # Track live session speech recognizers per session
        self._session_speech_recognizers: dict[str, LiveSessionSpeechRecognizer] = {}
        # Track session language preferences
        self._session_languages: dict[str, str] = {}
        # Track last processed transcript and time to prevent duplicate turns
        self._last_processed_transcripts: dict[str, str] = {}
        self._last_processed_times: dict[str, float] = {}
        # Track WASAPI loopback audio sources per session
        self._session_loopback_sources: dict[str, Any] = {}
        self._loop: asyncio.AbstractEventLoop | None = None


    def get_or_create_audio_source(self, session_id: str) -> WebSocketAudioSource:
        """Retrieve or create a WebSocketAudioSource for a session."""
        if session_id not in self._session_audio_sources:
            source = WebSocketAudioSource()
            self._session_audio_sources[session_id] = source
        return self._session_audio_sources[session_id]

    def get_or_create_speech_recognizer(self, session_id: str) -> LiveSessionSpeechRecognizer:
        """Retrieve or create a LiveSessionSpeechRecognizer for a session."""
        if session_id not in self._session_speech_recognizers:
            self._session_speech_recognizers[session_id] = LiveSessionSpeechRecognizer()
        return self._session_speech_recognizers[session_id]

    async def handle_binary_audio(
        self,
        client_id: str,
        audio_bytes: bytes,
    ) -> None:
        """Process incoming binary PCM frame from browser microphone."""
        session_id = self.manager.get_client_session(client_id)
        if not session_id:
            return

        # Do not process audio frames if session is already ended or not active
        try:
            session = self.session_service.get_session(session_id)
            if session.status != SessionStatus.ACTIVE:
                return
        except Exception:
            return

        # If WASAPI system audio loopback is actively capturing the interviewer's stream for this session,
        # ignore incoming browser microphone frames to guarantee 0% candidate voice collision!
        loopback = self._session_loopback_sources.get(session_id)
        if loopback and loopback.is_running:
            return

        source = self.get_or_create_audio_source(session_id)
        if not source.is_running:
            await source.start()
        source.push_raw_bytes(audio_bytes)

        # Feed incoming raw audio into live speech recognizer
        recognizer = self.get_or_create_speech_recognizer(session_id)
        is_speech_now, is_turn_complete = recognizer.push_audio_chunk(audio_bytes)

        if is_turn_complete:
            pcm_bytes = recognizer.extract_audio_for_transcription()
            if pcm_bytes:
                logger.info("Audio turn complete (%d bytes) -> running STT...", len(pcm_bytes))
                asyncio.create_task(
                    self._process_audio_turn(
                        session_id=session_id,
                        client_id=client_id,
                        recognizer=recognizer,
                        pcm_bytes=pcm_bytes,
                    )
                )

    async def _process_audio_turn(
        self,
        session_id: str,
        client_id: str,
        recognizer: LiveSessionSpeechRecognizer,
        pcm_bytes: bytes,
    ) -> None:
        """Transcribe completed speech audio turn and trigger question-answer pipeline."""
        # Verify session is still active before running STT and queueing turn
        try:
            session = self.session_service.get_session(session_id)
            if session.status != SessionStatus.ACTIVE:
                return
        except Exception:
            return

        lang = self._session_languages.get(session_id, "en-IN")
        try:
            transcript = await recognizer.transcribe_async(pcm_bytes, language=lang)
            clean_text = transcript.strip()
            if not clean_text or len(clean_text) < 3:
                logger.info("STT returned empty/short transcript ('%s') for %d bytes", clean_text, len(pcm_bytes))
                return

            now = time.time()
            active_task = self._active_question_tasks.get(session_id)
            has_active_question = bool(active_task and not active_task.done())

            intent = classify_interview_speech(clean_text, has_active_question=has_active_question)

            # Answer ALL interview speech (audio checks, greetings, behavioral, easy & hard technical).
            # Only preserve an in-flight answer when the interviewer says a pure pacing nudge ("jaldi batao").
            if intent == SpeechIntent.NUDGE_PACING and has_active_question:
                logger.info(
                    "Interviewer nudge/pacing detected ('%s') | Preserving in-flight answer",
                    clean_text,
                )
                return

            # Deduplicate if exact same transcript was processed within 2.5 seconds
            last_text = self._last_processed_transcripts.get(session_id, "")
            last_time = self._last_processed_times.get(session_id, 0.0)
            if clean_text.lower() == last_text.lower() and (now - last_time < 2.5):
                logger.info("Ignoring duplicate speech turn: '%s'", clean_text)
                return

            self._last_processed_transcripts[session_id] = clean_text
            self._last_processed_times[session_id] = now
            logger.info("Live speech recognized for session=%s: '%s'", session_id, clean_text)

            # 0ms Instant Fast-Path (loaded from fixed data/candidate_profile.json)
            _instant_reply = None
            for _pat, _ans in _INSTANT_ANSWERS:
                if _pat.search(clean_text):
                    _instant_reply = _ans
                    break

            if _instant_reply:
                self.cancel_session(session_id)
                _turn = TurnEvent(
                    session_id=session_id,
                    stream_id=f"ws_audio_{client_id}",
                    utterance_id=f"utt_{uuid.uuid4().hex[:8]}",
                    transcript=clean_text,
                    start_timestamp=now,
                    eou_timestamp=now,
                    duration=len(pcm_bytes) / (recognizer.sample_rate * 2),
                    confidence=0.99,
                    is_complete=True,
                )
                _q = self.session_service.process_turn_event(_turn)
                if _q:
                    await self.manager.broadcast_to_session(session_id, create_question_final_event(session_id=session_id, question_id=_q.question_id, transcript=_q.transcript, sequence_number=_q.sequence_number, timestamp=_q.timestamp, confidence=0.99))
                    await self.manager.broadcast_to_session(session_id, create_answer_started_event(session_id=session_id, question_id=_q.question_id, timestamp=now))
                    await self.manager.broadcast_to_session(session_id, create_answer_chunk_event(session_id=session_id, question_id=_q.question_id, chunk=_instant_reply, sequence_number=1, is_final=True, timestamp=now))
                    await self.manager.broadcast_to_session(session_id, create_answer_completed_event(session_id=session_id, question_id=_q.question_id, full_answer=_instant_reply, finish_reason="stop", ttft_ms=1.0, total_latency_ms=1.0, timestamp=now, sources=[]))
                    self.session_service.record_answer(session_id, _q.question_id, _instant_reply)
                    logger.info("Instant fast-path replied in <2ms for: '%s'", clean_text)
                return

            # 1. Immediately emit QUESTION_PARTIAL so user sees live text right away
            await self.manager.broadcast_to_session(
                session_id,
                create_question_partial_event(
                    session_id=session_id,
                    transcript=clean_text,
                    timestamp=now,
                ),
            )

            # 2. Build TurnEvent and trigger pipeline
            turn_event = TurnEvent(
                session_id=session_id,
                stream_id=f"ws_audio_{client_id}",
                utterance_id=f"utt_{uuid.uuid4().hex[:8]}",
                transcript=clean_text,
                start_timestamp=now,
                eou_timestamp=now,
                duration=len(pcm_bytes) / (recognizer.sample_rate * 2),
                confidence=0.98,
                is_complete=True,
            )

            # Cancel any previous in-flight question task and execute new question
            self.cancel_session(session_id)
            task = asyncio.create_task(self.process_turn_event(turn_event, client_id=client_id))
            self._active_question_tasks[session_id] = task

        except Exception as e:
            logger.error("Error processing audio turn for session=%s: %s", session_id, e, exc_info=True)

    def _on_loopback_pcm_chunk(self, session_id: str, client_id: str, pcm_bytes: bytes) -> None:
        """Process incoming loopback PCM chunk from Windows speaker output."""
        try:
            session = self.session_service.get_session(session_id)
            if session.status != SessionStatus.ACTIVE:
                return
        except Exception:
            return

        recognizer = self.get_or_create_speech_recognizer(session_id)
        is_speech_now, is_turn_complete = recognizer.push_audio_chunk(pcm_bytes)

        if is_turn_complete:
            audio_for_stt = recognizer.extract_audio_for_transcription()
            if audio_for_stt and self._loop and self._loop.is_running():
                logger.info("Loopback turn complete (%d bytes) -> running STT...", len(audio_for_stt))
                asyncio.run_coroutine_threadsafe(
                    self._process_audio_turn(
                        session_id=session_id,
                        client_id=client_id,
                        recognizer=recognizer,
                        pcm_bytes=audio_for_stt,
                    ),
                    self._loop,
                )

    async def start_loopback_for_session(self, session_id: str, client_id: str) -> bool:
        """Start Windows WASAPI Loopback capture for the session (interviewer voice)."""
        try:
            from src.app.audio.loopback import WasapiLoopbackAudioSource

            await self.stop_loopback_for_session(session_id)
            loopback = WasapiLoopbackAudioSource(
                on_chunk_callback=lambda chunk: self._on_loopback_pcm_chunk(session_id, client_id, chunk)
            )
            await loopback.start()
            self._session_loopback_sources[session_id] = loopback
            logger.info("WASAPI system audio loopback active for session %s (pure interviewer stream)", session_id)
            return True
        except Exception as exc:
            logger.warning("Could not start WASAPI loopback for session %s: %s", session_id, exc)
            return False

    async def stop_loopback_for_session(self, session_id: str) -> None:
        """Stop WASAPI Loopback capture for the session."""
        loopback = self._session_loopback_sources.pop(session_id, None)
        if loopback:
            try:
                await loopback.stop()
                logger.info("Stopped WASAPI loopback for session %s", session_id)
            except Exception as exc:
                logger.warning("Error stopping WASAPI loopback for session %s: %s", session_id, exc)

    async def handle_disconnect(self, client_id: str, session_id: str | None = None) -> None:
        """Clean up resources when client disconnects."""
        sid = session_id or self.manager.get_client_session(client_id)
        if sid and not self.manager.has_other_session_clients(sid, client_id):
            await self.stop_loopback_for_session(sid)

    async def handle_connect(
        self,
        client_id: str,
        initial_session_id: str | None = None,
    ) -> None:
        """Send connection acknowledgment event to newly connected client."""
        if self._loop is None:
            try:
                self._loop = asyncio.get_running_loop()
            except RuntimeError:
                pass
        now = time.time()
        if initial_session_id:
            await self.manager.bind_session(client_id, initial_session_id)
        event = create_session_connected_event(
            session_id=initial_session_id or "",
            timestamp=now,
            client_id=client_id,
        )
        await self.manager.send_event(client_id, event)


    async def handle_client_message(
        self,
        client_id: str,
        message: dict[str, Any],
    ) -> None:
        """Dispatch incoming parsed JSON action from client."""
        action = message.get("action")
        session_id = message.get("session_id")
        now = time.time()

        if not action:
            await self.manager.send_event(
                client_id,
                create_error_event(
                    error_code="INVALID_ACTION",
                    message="Missing 'action' field in message",
                    timestamp=now,
                    session_id=session_id,
                ),
            )
            return

        try:
            if action == ClientAction.PING:
                await self.manager.send_event(
                    client_id,
                    create_error_event(
                        error_code="PONG",
                        message="pong",
                        timestamp=now,
                        session_id=session_id,
                    ),
                )

            elif action == ClientAction.START_SESSION:
                if self._loop is None:
                    try:
                        self._loop = asyncio.get_running_loop()
                    except RuntimeError:
                        pass
                job_role = message.get("job_role", "Software Engineer")
                language = message.get("language", "en-IN")
                audio_mode = message.get("audio_mode", "system_loopback")
                requested_sid = message.get("session_id")
                session = self.session_service.create_session(
                    session_id=requested_sid,
                    job_role=job_role,
                )
                self.session_service.start_session(session.session_id)
                self._session_languages[session.session_id] = language
                await self.manager.bind_session(client_id, session.session_id)

                # If audio mode is system_loopback (default), start WASAPI speaker capture
                if audio_mode != "mic":
                    await self.start_loopback_for_session(session.session_id, client_id)

                await self.manager.broadcast_to_session(
                    session.session_id,
                    create_session_started_event(
                        session_id=session.session_id,
                        job_role=job_role,
                        timestamp=now,
                    ),
                )
                # Auto-emit listening started
                await self.manager.broadcast_to_session(
                    session.session_id,
                    create_listening_started_event(
                        session_id=session.session_id,
                        timestamp=now,
                    ),
                )

            elif action == ClientAction.END_SESSION:
                if not session_id:
                    raise SessionError("session_id is required to end a session")

                # Cancel any ongoing question task and stop loopback
                self.cancel_session(session_id)
                await self.stop_loopback_for_session(session_id)
                self.session_service.end_session(session_id)
                self._session_speech_recognizers.pop(session_id, None)
                self._session_audio_sources.pop(session_id, None)
                self._session_languages.pop(session_id, None)
                self._last_processed_transcripts.pop(session_id, None)
                self._last_processed_times.pop(session_id, None)
                await self.manager.broadcast_to_session(
                    session_id,
                    create_session_ended_event(session_id=session_id, timestamp=now),
                )

            elif action == ClientAction.START_LISTENING:
                if session_id:
                    await self.manager.broadcast_to_session(
                        session_id,
                        create_listening_started_event(
                            session_id=session_id,
                            timestamp=now,
                        ),
                    )

            elif action == ClientAction.STOP_LISTENING:
                if session_id:
                    await self.manager.broadcast_to_session(
                        session_id,
                        create_listening_stopped_event(
                            session_id=session_id,
                            timestamp=now,
                        ),
                    )

            elif action == ClientAction.SUBMIT_QUESTION:
                transcript = message.get("transcript", "").strip()
                if not session_id:
                    raise SessionError("session_id is required to submit a question")
                if not transcript:
                    raise InvalidQuestionError("Question transcript cannot be empty")

                # Manual SUBMIT_QUESTION bypasses voice intent filtering

                # Track deduplication for manual question
                self._last_processed_transcripts[session_id] = transcript
                self._last_processed_times[session_id] = now

                # Ensure client is bound to session
                await self.manager.bind_session(client_id, session_id)

                # Create synthetic TurnEvent to feed authoritative domain session service
                turn_event = TurnEvent(
                    session_id=session_id,
                    stream_id=f"ws_{client_id}",
                    utterance_id=f"utt_{uuid.uuid4().hex[:8]}",
                    transcript=transcript,
                    start_timestamp=now,
                    eou_timestamp=now,
                    duration=0.5,
                    confidence=1.0,
                    is_complete=True,
                )
                # Cancel any previous in-flight question task and execute new question concurrently
                self.cancel_session(session_id)
                task = asyncio.create_task(self.process_turn_event(turn_event, client_id=client_id))
                self._active_question_tasks[session_id] = task

            else:
                await self.manager.send_event(
                    client_id,
                    create_error_event(
                        error_code="UNKNOWN_ACTION",
                        message=f"Action '{action}' is not supported",
                        timestamp=now,
                        session_id=session_id,
                    ),
                )

        except (SessionNotFoundError, SessionError, InvalidQuestionError) as e:
            logger.warning("Session/Question error for client_id=%s: %s", client_id, e)
            await self.manager.send_event(
                client_id,
                create_error_event(
                    error_code="SESSION_ERROR",
                    message=str(e),
                    timestamp=time.time(),
                    session_id=session_id,
                ),
            )
        except Exception as e:
            logger.error("Unexpected error handling client action: %s", e, exc_info=True)
            await self.manager.send_event(
                client_id,
                create_error_event(
                    error_code="INTERNAL_ERROR",
                    message="An unexpected server error occurred",
                    timestamp=time.time(),
                    session_id=session_id,
                ),
            )

    async def process_turn_event(
        self,
        turn_event: TurnEvent,
        client_id: str | None = None,
    ) -> None:
        """Process validated TurnEvent from ASR/EOU or WebSocket client through pipeline."""
        session_id = turn_event.session_id

        try:
            # 1. Transform to authoritative QuestionEvent via Step 6 QuestionSessionService
            question_event = self.session_service.process_turn_event(turn_event)
            if not question_event:
                logger.info("TurnEvent did not produce a QuestionEvent (ignored or duplicate)")
                return

            # 2. Emit QUESTION_FINAL to frontend
            await self.manager.broadcast_to_session(
                session_id,
                create_question_final_event(
                    session_id=session_id,
                    question_id=question_event.question_id,
                    transcript=question_event.transcript,
                    sequence_number=question_event.sequence_number,
                    timestamp=question_event.timestamp,
                    confidence=question_event.confidence,
                ),
            )

            # 3. Stream answer chunks via Step 8 SearchAugmentedPipeline
            full_answer_pieces: list[str] = []
            ttft_ms: float = 0.0
            total_latency_ms: float = 0.0
            finish_reason: str = "stop"
            collected_sources: list[dict[str, Any]] = []
            answer_started_emitted = False

            # Retrieve prior conversation turns and question history for coreference resolution
            prior_conversation = self.session_service.get_conversation_turns(
                session_id,
                exclude_question_id=question_event.question_id,
                max_turns=3,
            )
            question_history = self.session_service.get_question_history(session_id)

            async for chunk in self.pipeline.execute_stream(
                question_event=question_event,
                question_history=question_history,
                conversation_history=prior_conversation,
            ):
                if not answer_started_emitted:
                    # Emit ANSWER_STARTED before first chunk
                    await self.manager.broadcast_to_session(
                        session_id,
                        create_answer_started_event(
                            session_id=session_id,
                            question_id=question_event.question_id,
                            timestamp=time.time(),
                        ),
                    )
                    answer_started_emitted = True

                if chunk.delta:
                    full_answer_pieces.append(chunk.delta)

                if chunk.time_to_first_token_ms is not None and ttft_ms == 0.0:
                    ttft_ms = chunk.time_to_first_token_ms

                if chunk.raw_metadata and "search_results" in chunk.raw_metadata:
                    collected_sources = chunk.raw_metadata["search_results"]

                # Emit ANSWER_CHUNK
                await self.manager.broadcast_to_session(
                    session_id,
                    create_answer_chunk_event(
                        session_id=session_id,
                        question_id=question_event.question_id,
                        chunk=chunk.delta,
                        sequence_number=chunk.sequence_number,
                        is_final=chunk.is_final,
                        timestamp=chunk.timestamp,
                        source_metadata=chunk.raw_metadata,
                    ),
                )

                if chunk.is_final:
                    if chunk.finish_reason:
                        finish_reason = chunk.finish_reason
                    if chunk.total_generation_time_ms is not None:
                        total_latency_ms = chunk.total_generation_time_ms

            # 4. Record completed answer in session memory and emit ANSWER_COMPLETED
            final_answer_text = "".join(full_answer_pieces)
            if final_answer_text.strip():
                self.session_service.record_answer(
                    session_id=session_id,
                    question_id=question_event.question_id,
                    full_answer=final_answer_text,
                )

            await self.manager.broadcast_to_session(
                session_id,
                create_answer_completed_event(
                    session_id=session_id,
                    question_id=question_event.question_id,
                    full_answer=final_answer_text,
                    finish_reason=finish_reason,
                    ttft_ms=ttft_ms,
                    total_latency_ms=total_latency_ms,
                    timestamp=time.time(),
                    sources=collected_sources,
                ),
            )

        except asyncio.CancelledError:
            logger.info("Question task gracefully cancelled for session=%s (interrupted)", session_id)
        except DuplicateUtteranceError:
            logger.info("Ignoring duplicate utterance: %s", turn_event.utterance_id)
        except SessionAlreadyEndedError:
            logger.info("Session %s already ended, ignoring audio turn", session_id)
            return
        except Exception as e:
            logger.error(
                "Error during question processing for session=%s: %s",
                session_id,
                e,
                exc_info=True,
            )
            await self.manager.broadcast_to_session(
                session_id,
                create_error_event(
                    error_code="PIPELINE_ERROR",
                    message="Failed to generate answer for question",
                    timestamp=time.time(),
                    session_id=session_id,
                ),
            )

    def cancel_session(self, session_id: str) -> None:
        """Cancel ongoing question processing task and search/LLM for a session."""
        task = self._active_question_tasks.pop(session_id, None)
        if task and not task.done():
            task.cancel()
        self.pipeline.cancel(session_id=session_id)
