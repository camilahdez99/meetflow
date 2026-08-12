"""Local speech-to-text. Audio never leaves the host: faster-whisper runs in-process."""

from __future__ import annotations

import logging
import threading

from app.config import get_settings

logger = logging.getLogger(__name__)

# Cache de modelos por nombre: el de calidad ("small") para audio subido y el
# ligero ("base") para la transcripción en vivo conviven sin recargarse.
_models: dict[str, object] = {}
_model_lock = threading.Lock()


def _load_model(name: str):
    model = _models.get(name)
    if model is None:
        with _model_lock:
            model = _models.get(name)
            if model is None:
                from faster_whisper import WhisperModel

                settings = get_settings()
                logger.info("Cargando modelo Whisper local: %s", name)
                model = WhisperModel(
                    name,
                    device=settings.whisper_device,
                    compute_type=settings.whisper_compute_type,
                )
                _models[name] = model
    return model


def transcribe(audio_path: str) -> str:
    settings = get_settings()
    model = _load_model(settings.whisper_model)
    segments, _info = model.transcribe(
        audio_path,
        language=settings.whisper_language or None,
        vad_filter=True,
        beam_size=settings.whisper_beam_size,
    )
    return "\n".join(segment.text.strip() for segment in segments if segment.text.strip())


def transcribe_array(samples) -> str:
    """Transcribe audio ya decodificado (float32 mono a 16 kHz). Usado por el streaming.

    Usa el modelo ligero y desactiva `condition_on_previous_text` para minimizar la
    latencia por fragmento y evitar que el texto se arrastre entre ventanas. El VAD
    sigue activo para no alucinar frases durante los silencios.
    """
    settings = get_settings()
    model = _load_model(settings.whisper_live_model)
    segments, _info = model.transcribe(
        samples,
        language=settings.whisper_language or None,
        vad_filter=True,
        beam_size=1,
        condition_on_previous_text=False,
    )
    return " ".join(segment.text.strip() for segment in segments if segment.text.strip())


def warmup() -> None:
    """Precarga solo el modelo EN VIVO (ligero) para que la grabación arranque al instante.

    El modelo de calidad ("small"), más pesado, se carga de forma perezosa la primera vez
    que se sube un audio: en equipos con poca RAM no conviene tenerlo cargado siempre.
    """
    settings = get_settings()
    try:
        _load_model(settings.whisper_live_model)
    except Exception:  # noqa: BLE001 - un fallo de precarga no debe tumbar el arranque
        logger.exception("No se pudo precargar el modelo Whisper %s", settings.whisper_live_model)
