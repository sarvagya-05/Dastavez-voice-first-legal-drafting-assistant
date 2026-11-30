"""Application configuration loaded safely from environment variables.

The application boots cleanly with zero API keys or .env files.
Speech-to-text supports hybrid execution:
- ``STT_ENGINE=auto`` (default): uses OpenAI Whisper API when ``OPENAI_API_KEY``
  is configured (with automatic fallback to local ``faster-whisper``), or runs
  100% locally on CPU via ``faster-whisper`` (default model ``medium``, ``int8``)
  for strong Hindi, Marathi, and English accuracy without API keys.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

SupportedLanguage = Literal["en", "hi", "mr"]
SupportedDocumentType = Literal["rental_agreement_mp", "sale_deed_mp"]
SttEngineMode = Literal["auto", "local", "openai"]

BASE_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BACKEND_DIR / "templates"
FRONTEND_DIR = BASE_DIR / "frontend"

SUPPORTED_LANGUAGES: dict[str, dict[str, str]] = {
    "en": {"code": "en", "label": "English", "native_label": "English"},
    "hi": {"code": "hi", "label": "Hindi", "native_label": "हिन्दी"},
    "mr": {"code": "mr", "label": "Marathi", "native_label": "मराठी"},
}

SUPPORTED_DOCUMENT_TYPES: dict[str, dict[str, Any]] = {
    "rental_agreement_mp": {
        "id": "rental_agreement_mp",
        "title": "11-Month Residential Rental Agreement (MP)",
        "subtitle": "Madhya Pradesh Leave & License / Kirayanama Format",
        "template_file": "rental_agreement_mp.html.j2",
        "templates": {
            "en": "rental_agreement_mp.html.j2",
            "hi": "rental_agreement_mp_hi.html.j2",
            "mr": "rental_agreement_mp_mr.html.j2",
        },
    },
    "sale_deed_mp": {
        "id": "sale_deed_mp",
        "title": "Property Registry Sale Deed (MP)",
        "subtitle": "Madhya Pradesh Vikray Patra / Sampada Format",
        "template_file": "sale_deed_mp.html.j2",
        "templates": {
            "en": "sale_deed_mp.html.j2",
            "hi": "sale_deed_mp_hi.html.j2",
            "mr": "sale_deed_mp_mr.html.j2",
        },
    },
}


def _load_dotenv_if_present() -> None:
    """Optionally load .env if python-dotenv is installed and .env exists."""
    env_path = BASE_DIR / ".env"
    if not env_path.is_file():
        return
    try:
        from dotenv import load_dotenv

        load_dotenv(env_path)
    except ImportError:
        pass


@dataclass(frozen=True)
class Settings:
    """Runtime settings for Dastavez."""

    app_name: str
    port: int
    stt_engine: SttEngineMode
    whisper_model_size: str
    whisper_device: str
    whisper_compute_type: str
    openai_api_key: str | None
    openai_whisper_model: str
    extraction_model: str
    max_audio_bytes: int

    @property
    def has_openai_key(self) -> bool:
        """Return True if an optional OpenAI API key is configured."""
        if not self.openai_api_key:
            return False
        key = self.openai_api_key.strip()
        if not key or key.startswith("your_") or key == "sk-your-openai-api-key-here":
            return False
        return True

    @property
    def active_stt_provider(self) -> str:
        """Return the effective STT backend identifier."""
        if self.stt_engine == "openai" or (self.stt_engine == "auto" and self.has_openai_key):
            return "openai-whisper"
        return "faster-whisper-local"


def get_settings() -> Settings:
    """Read current environment settings safely without requiring secrets."""
    _load_dotenv_if_present()
    port_raw = os.getenv("PORT", "3000")
    try:
        port = int(port_raw)
    except ValueError:
        port = 3000

    engine_raw = os.getenv("STT_ENGINE", "auto").strip().lower()
    stt_engine: SttEngineMode = (
        engine_raw if engine_raw in ("auto", "local", "openai") else "auto"  # type: ignore[assignment]
    )

    return Settings(
        app_name="Dastavez",
        port=port,
        stt_engine=stt_engine,
        whisper_model_size=os.getenv("WHISPER_MODEL_SIZE", "medium"),
        whisper_device=os.getenv("WHISPER_DEVICE", "cpu"),
        whisper_compute_type=os.getenv("WHISPER_COMPUTE_TYPE", "int8"),
        openai_api_key=os.getenv("OPENAI_API_KEY"),
        openai_whisper_model=os.getenv("OPENAI_WHISPER_MODEL", "whisper-1"),
        extraction_model=os.getenv("OPENAI_EXTRACTION_MODEL", "gpt-4o-mini"),
        max_audio_bytes=25 * 1024 * 1024,
    )
