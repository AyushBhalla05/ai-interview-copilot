"""In-memory streaming voice activity detection and local GPU Speech-to-Text (faster-whisper)."""

import asyncio
import glob
import io
import os
import struct
import threading
import time
import wave

import numpy as np
import speech_recognition as sr

from src.app.logging.logger import get_logger

logger = get_logger("audio.speech_processor")

# Register Windows pip-installed NVIDIA CUDA/cuDNN DLL folders automatically
if os.name == "nt":
    try:
        import site
        for sp in list(site.getsitepackages()) + [site.getusersitepackages()]:
            for bin_dir in glob.glob(os.path.join(sp, "nvidia", "*", "bin")):
                if os.path.isdir(bin_dir):
                    os.add_dll_directory(bin_dir)
                    os.environ["PATH"] = bin_dir + os.pathsep + os.environ.get("PATH", "")
    except Exception:
        pass

_WHISPER_LOCK = threading.Lock()
_WHISPER_MODEL = None
_WHISPER_DEVICE = None
_WHISPER_FAILED = False

TECH_PROMPT = (
    "Technical software engineering interview. Terms: Python, FastAPI, Django, Go, Java, "
    "JavaScript, TypeScript, React, Node.js, Redis, Kafka, PostgreSQL, MySQL, MongoDB, "
    "Docker, Kubernetes, AWS, GCP, REST API, GraphQL, gRPC, microservices, concurrency, "
    "idempotency, caching, indexing, sharding, ACID, CAP theorem, TCP, UDP, TLS, OAuth, JWT."
)


def _get_whisper_model():
    """Lazy-load singleton faster-whisper model (RTX 3050 CUDA first, CPU int8 fallback)."""
    global _WHISPER_MODEL, _WHISPER_DEVICE, _WHISPER_FAILED
    if _WHISPER_MODEL is not None:
        return _WHISPER_MODEL
    if _WHISPER_FAILED:
        return None

    with _WHISPER_LOCK:
        if _WHISPER_MODEL is not None:
            return _WHISPER_MODEL
        if _WHISPER_FAILED:
            return None
        try:
            from faster_whisper import WhisperModel

            model_size = os.environ.get("WHISPER_MODEL_SIZE", "base.en")
            # Try RTX 3050 GPU (CUDA float16 / int8_float16) first
            for dev, compute in [("cuda", "int8_float16"), ("cuda", "float16"), ("cpu", "int8")]:
                try:
                    t0 = time.perf_counter()
                    m = WhisperModel(model_size, device=dev, compute_type=compute)
                    # Quick 0.1s warmup to verify CUDA kernels actually work
                    list(m.transcribe(np.zeros(1600, dtype=np.float32), language="en", beam_size=1)[0])
                    _WHISPER_MODEL = m
                    _WHISPER_DEVICE = f"{dev}/{compute}"
                    logger.info(
                        "Loaded faster-whisper '%s' on %s in %.2fs",
                        model_size,
                        _WHISPER_DEVICE,
                        time.perf_counter() - t0,
                    )
                    return _WHISPER_MODEL
                except Exception as load_err:
                    logger.warning("faster-whisper %s/%s unavailable: %s", dev, compute, load_err)
            _WHISPER_FAILED = True
            return None
        except Exception as exc:
            logger.warning("faster-whisper import/init failed (%s); falling back to Google STT", exc)
            _WHISPER_FAILED = True
            return None


class LiveSessionSpeechRecognizer:
    """Detects voice activity, accumulates speech buffer, and transcribes locally on GPU."""

    def __init__(
        self,
        sample_rate: int = 16000,
        speech_energy_threshold: float = 150.0,
    ) -> None:
        self.sample_rate = sample_rate
        self.speech_energy_threshold = speech_energy_threshold
        self.ambient_rms = 80.0
        self.recognizer = sr.Recognizer()
        self.recognizer.energy_threshold = speech_energy_threshold
        self.recognizer.dynamic_energy_threshold = False
        self.buffer = bytearray()
        self.has_speech = False
        self.last_speech_time = 0.0
        self.speech_start_time = 0.0
        self.is_transcribing = False
        # Pre-warm GPU model in background so first interview question has 0ms load lag
        threading.Thread(target=_get_whisper_model, daemon=True, name="whisper-warmup").start()

    def push_audio_chunk(self, audio_bytes: bytes) -> tuple[bool, bool]:
        """Push incoming 16kHz 16-bit Mono PCM bytes. Returns (is_speaking, is_turn_complete)."""
        if len(audio_bytes) < 4:
            return False, False

        self.buffer.extend(audio_bytes)

        sample_count = len(audio_bytes) // 2
        try:
            samples = struct.unpack(f"{sample_count}h", audio_bytes)
            sum_sq = sum(s * s for s in samples)
            rms = (sum_sq / sample_count) ** 0.5
        except Exception:
            rms = 0.0

        now = time.time()
        effective_threshold = max(50.0, min(self.speech_energy_threshold, self.ambient_rms * 2.0))
        is_speech_now = rms >= effective_threshold

        if is_speech_now:
            if not self.has_speech:
                self.has_speech = True
                self.speech_start_time = now
            self.last_speech_time = now
        else:
            if not self.has_speech:
                self.ambient_rms = 0.95 * self.ambient_rms + 0.05 * rms

        is_turn_complete = False
        min_speech_bytes = int(self.sample_rate * 2 * 0.35)
        max_speech_bytes = int(self.sample_rate * 2 * 30.0)

        # Snappy 0.55s pause detection for fast natural conversation flow
        if self.has_speech and len(self.buffer) >= min_speech_bytes:
            if (now - self.last_speech_time >= 0.55) or (len(self.buffer) >= max_speech_bytes):
                is_turn_complete = True

        max_idle_bytes = int(self.sample_rate * 2 * 4.0)
        if not self.has_speech and len(self.buffer) > max_idle_bytes:
            keep_bytes = int(self.sample_rate * 2 * 0.25)
            self.buffer = self.buffer[-keep_bytes:]

        return is_speech_now, is_turn_complete

    def extract_audio_for_transcription(self) -> bytes:
        """Extract accumulated speech audio and reset voice detector."""
        data = bytes(self.buffer)
        self.buffer.clear()
        self.has_speech = False
        self.last_speech_time = 0.0
        self.speech_start_time = 0.0
        return data

    def transcribe_sync(self, pcm_bytes: bytes, language: str = "en-IN") -> str:
        """Transcribe PCM bytes directly in-memory using local GPU faster-whisper (with Google fallback)."""
        min_bytes = int(self.sample_rate * 2 * 0.35)
        if len(pcm_bytes) < min_bytes:
            return ""

        model = _get_whisper_model()
        if model is not None:
            try:
                t0 = time.perf_counter()
                audio_f32 = np.frombuffer(pcm_bytes, dtype=np.int16).astype(np.float32) / 32768.0
                lang_code = "hi" if (language or "").lower().startswith("hi") else "en"
                segments, _ = model.transcribe(
                    audio_f32,
                    language=lang_code,
                    beam_size=1,
                    best_of=1,
                    temperature=0.0,
                    vad_filter=True,
                    vad_parameters={"min_silence_duration_ms": 250},
                    initial_prompt=TECH_PROMPT if lang_code == "en" else None,
                    condition_on_previous_text=False,
                )
                text = " ".join(seg.text.strip() for seg in segments if seg.text.strip()).strip()
                dt_ms = (time.perf_counter() - t0) * 1000
                logger.info("Whisper (%s) STT in %.0fms: %r", _WHISPER_DEVICE, dt_ms, text)
                return text
            except Exception as exc:
                logger.warning("faster-whisper transcribe error (%s); trying Google fallback", exc)

        # Fallback: Google Web Speech API
        try:
            wav_io = io.BytesIO()
            with wave.open(wav_io, "wb") as wav_f:
                wav_f.setnchannels(1)
                wav_f.setsampwidth(2)
                wav_f.setframerate(self.sample_rate)
                wav_f.writeframes(pcm_bytes)
            wav_io.seek(0)

            with sr.AudioFile(wav_io) as source:
                audio_data = self.recognizer.record(source)

            primary_lang = language or "en-IN"
            fallback_lang = "en-US" if "en-IN" in primary_lang else "en-IN"
            for lang in (primary_lang, fallback_lang):
                try:
                    text = self.recognizer.recognize_google(audio_data, language=lang)
                    if text and text.strip():
                        return text.strip()
                except sr.UnknownValueError:
                    pass
            return ""
        except Exception as exc:
            logger.warning("Speech recognition exception: %s", exc)
            return ""

    async def transcribe_async(self, pcm_bytes: bytes, language: str = "en-IN") -> str:
        """Asynchronously transcribe in background thread pool."""
        return await asyncio.to_thread(self.transcribe_sync, pcm_bytes, language)
