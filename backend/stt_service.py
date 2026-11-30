"""Hybrid Speech-to-Text service (OpenAI Whisper API + local faster-whisper).

When ``OPENAI_API_KEY`` is configured (and ``STT_ENGINE`` is ``auto`` or ``openai``),
audio is transcribed via the OpenAI Whisper API for top-tier Hindi, Marathi,
and Hinglish accuracy, with automatic fallback to local ``faster-whisper``.
When no API key is set, transcription runs 100% locally via ``faster-whisper``
(default ``medium`` / ``cpu`` / ``int8``) with tuned Devanagari parameters.
"""

from __future__ import annotations

import io
import logging
import os
import tempfile
import threading
from pathlib import Path
from typing import Any, BinaryIO

from backend.config import Settings, SupportedLanguage
from backend.schemas import TranscribeResponse

logger = logging.getLogger("dastavez.stt")

_WHISPER_PROMPTS: dict[str, str] = {
    "en": (
        "Madhya Pradesh legal document dictation: Bhopal, Indore, Jabalpur, Gwalior, "
        "landlord, makan malik, tenant, kirayedar, monthly rent, bhaada, kiraya, "
        "security deposit, amanat, seller, vikreta, buyer, kreta, Khasra number, "
        "Tehsil, Rakba, sale consideration, vikray mulya, bayana, e-Stamp, witnesses."
    ),
    "hi": (
        "मध्य प्रदेश कानूनी दस्तावेज़ डिक्टेशन: मकान मालिक, किरायेदार, मासिक किराया, भाड़ा, "
        "अमानत, जमानत, विक्रेता, क्रेता, खसरा नंबर, रकबा, तहसील, जिला भोपाल, इंदौर, जबलपुर, "
        "बयाना, विक्रय मूल्य, मूल्य, गवाह, स्टाम्प ड्यूटी, पंजीयन शुल्क, उत्तर, दक्षिण, पूर्व, पश्चिम।"
    ),
    "mr": (
        "मध्य प्रदेश कायदेशीर दस्तऐवज: घरमालक, भाडेकरू, मासिक भाडे, अनामत, विक्रेता, "
        "खरेदीदार, खसरा क्रमांक, क्षेत्रफळ, रकबा, तहसील, तालुका, जिल्हा इंदौर, भोपाळ, "
        "बयाणा, विक्री किंमत, मूल्य, साक्षीदार, मुद्रांक शुल्क."
    ),
}

_MODEL_LOCK = threading.Lock()
_MODEL_CACHE: dict[tuple[str, str, str], Any] = {}


def get_whisper_model(settings: Settings) -> Any:
    """Lazy-load and cache a local faster_whisper.WhisperModel instance."""
    cache_key = (
        settings.whisper_model_size,
        settings.whisper_device,
        settings.whisper_compute_type,
    )
    with _MODEL_LOCK:
        if cache_key in _MODEL_CACHE:
            return _MODEL_CACHE[cache_key]

        from faster_whisper import WhisperModel

        logger.info(
            "Loading local WhisperModel size=%s device=%s compute_type=%s",
            settings.whisper_model_size,
            settings.whisper_device,
            settings.whisper_compute_type,
        )
        model = WhisperModel(
            settings.whisper_model_size,
            device=settings.whisper_device,
            compute_type=settings.whisper_compute_type,
        )
        _MODEL_CACHE[cache_key] = model
        return model


def _decode_browser_audio(audio_path: str) -> Any:
    """Decode audio file to 16kHz float32 mono waveform using PyAV when available."""
    try:
        from faster_whisper import decode_audio
    except ImportError:
        return audio_path

    audio_array = decode_audio(audio_path, sampling_rate=16000)
    if getattr(audio_array, "size", 0) == 0:
        raise ValueError("Decoded audio contains zero samples (empty or silent recording).")
    return audio_array


def _collect_segment_text(segments: Any) -> str:
    """Join non-empty Whisper segment strings cleanly."""
    return " ".join(
        seg.text.strip() for seg in segments if getattr(seg, "text", "").strip()
    ).strip()


def _transcribe_with_openai(
    *,
    audio_bytes: bytes,
    filename: str,
    language: SupportedLanguage,
    settings: Settings,
) -> TranscribeResponse:
    """Transcribe audio via OpenAI Whisper API."""
    from openai import OpenAI

    client = OpenAI(api_key=settings.openai_api_key)
    buffer: BinaryIO = io.BytesIO(audio_bytes)
    buffer.name = filename or "dictation.webm"  # type: ignore[attr-defined]
    prompt = _WHISPER_PROMPTS.get(language, _WHISPER_PROMPTS["en"])

    result = client.audio.transcriptions.create(
        model=settings.openai_whisper_model,
        file=buffer,
        language=language,
        prompt=prompt,
        temperature=0.0,
    )
    transcript_text = (getattr(result, "text", "") or "").strip()
    return TranscribeResponse(
        status="ok",
        language=language,
        transcript=transcript_text,
        message=f"Transcription completed via OpenAI ({settings.openai_whisper_model}).",
        provider="openai-whisper",
    )


def _transcribe_with_local_whisper(
    *,
    audio_bytes: bytes,
    filename: str,
    language: SupportedLanguage,
    settings: Settings,
) -> TranscribeResponse:
    """Transcribe audio locally using faster-whisper with tuned Hindi/Marathi accuracy."""
    suffix = Path(filename or "dictation.webm").suffix or ".webm"
    temp_path: str | None = None

    try:
        model = get_whisper_model(settings)

        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp.write(audio_bytes)
            temp_path = tmp.name

        audio_input: Any = temp_path
        if type(model).__module__.startswith("faster_whisper"):
            audio_input = _decode_browser_audio(temp_path)

        prompt = _WHISPER_PROMPTS.get(language, _WHISPER_PROMPTS["en"])
        segments, _info = model.transcribe(
            audio_input,
            task="transcribe",
            language=language,
            initial_prompt=prompt,
            temperature=0.0,
            beam_size=5,
            best_of=5,
            no_speech_threshold=0.45,
            condition_on_previous_text=False,
            vad_filter=True,
            vad_parameters={
                "min_silence_duration_ms": 700,
                "speech_pad_ms": 400,
                "threshold": 0.35,
            },
        )
        transcript_text = _collect_segment_text(segments)

        # Retry once without VAD for short commands or quiet microphones
        if not transcript_text:
            logger.info("VAD pass returned empty text; retrying without vad_filter.")
            segments_retry, _ = model.transcribe(
                audio_input,
                task="transcribe",
                language=language,
                initial_prompt=prompt,
                temperature=0.0,
                beam_size=5,
                best_of=5,
                condition_on_previous_text=False,
                vad_filter=False,
            )
            transcript_text = _collect_segment_text(segments_retry)

        return TranscribeResponse(
            status="ok",
            language=language,
            transcript=transcript_text,
            message=(
                f"Transcription completed locally via faster-whisper "
                f"({settings.whisper_model_size}/{settings.whisper_compute_type})."
            ),
            provider="faster-whisper-local",
        )
    finally:
        if temp_path and os.path.exists(temp_path):
            try:
                os.unlink(temp_path)
            except OSError:
                pass


def transcribe_audio(
    *,
    audio_bytes: bytes,
    filename: str,
    language: SupportedLanguage,
    settings: Settings,
) -> TranscribeResponse:
    """Transcribe an uploaded audio clip using the configured Whisper backend.

    Uses OpenAI Whisper API when ``OPENAI_API_KEY`` is configured (unless
    ``STT_ENGINE=local``), falling back to local ``faster-whisper`` seamlessly.
    """
    if not audio_bytes:
        return TranscribeResponse(
            status="error",
            language=language,
            transcript="",
            message="Uploaded audio file is empty.",
        )

    if len(audio_bytes) > settings.max_audio_bytes:
        return TranscribeResponse(
            status="error",
            language=language,
            transcript="",
            message="Audio file exceeds the 25 MB upload limit.",
        )

    use_openai = settings.stt_engine == "openai" or (
        settings.stt_engine == "auto" and settings.has_openai_key
    )

    if use_openai:
        if not settings.has_openai_key:
            return TranscribeResponse(
                status="error",
                language=language,
                transcript="",
                message="STT_ENGINE is set to 'openai' but OPENAI_API_KEY is not configured.",
                provider="openai-whisper",
            )
        try:
            return _transcribe_with_openai(
                audio_bytes=audio_bytes,
                filename=filename,
                language=language,
                settings=settings,
            )
        except Exception as exc:
            logger.warning("OpenAI Whisper call failed (%s); falling back to local faster-whisper.", exc)
            if settings.stt_engine == "openai":
                return TranscribeResponse(
                    status="error",
                    language=language,
                    transcript="",
                    message=f"OpenAI Whisper transcription failed: {exc}",
                    provider="openai-whisper",
                )

    try:
        return _transcribe_with_local_whisper(
            audio_bytes=audio_bytes,
            filename=filename,
            language=language,
            settings=settings,
        )
    except ImportError as exc:
        logger.exception("faster-whisper dependency missing: %s", exc)
        return TranscribeResponse(
            status="error",
            language=language,
            transcript="",
            message="The 'faster-whisper' package is not installed in this environment.",
            provider="faster-whisper-local",
        )
    except Exception as exc:
        logger.exception("Local Whisper transcription failed for %s: %s", filename, exc)
        return TranscribeResponse(
            status="error",
            language=language,
            transcript="",
            message=f"Local Whisper transcription failed: {exc}",
            provider="faster-whisper-local",
        )
