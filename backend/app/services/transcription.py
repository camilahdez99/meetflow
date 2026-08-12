"""Local speech-to-text. Audio never leaves the host: faster-whisper runs in-process."""

from __future__ import annotations

import logging
import threading

from app.config import get_settings

logger = logging.getLogger(__name__)

_model = None
_model_lock = threading.Lock()


def _load_model():
    global _model
    if _model is None:
        with _model_lock:
            if _model is None:
                from faster_whisper import WhisperModel

                settings = get_settings()
                logger.info("Cargando modelo Whisper local: %s", settings.whisper_model)
                _model = WhisperModel(
                    settings.whisper_model,
                    device=settings.whisper_device,
                    compute_type=settings.whisper_compute_type,
                )
    return _model


def transcribe(audio_path: str) -> str:
    settings = get_settings()
    model = _load_model()
    segments, _info = model.transcribe(
        audio_path,
        language=settings.whisper_language or None,
        vad_filter=True,
        beam_size=settings.whisper_beam_size,
    )
    return "\n".join(segment.text.strip() for segment in segments if segment.text.strip())


def transcribe_array(samples) -> str:
    """Transcribe audio ya decodificado (float32 mono a 16 kHz). Usado por el streaming."""
    settings = get_settings()
    model = _load_model()
    segments, _info = model.transcribe(
        samples,
        language=settings.whisper_language or None,
        vad_filter=True,
        beam_size=settings.whisper_beam_size,
    )
    return " ".join(segment.text.strip() for segment in segments if segment.text.strip())
