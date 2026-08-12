"""Transcripción en vivo por WebSocket.

El navegador envía audio PCM (16 kHz, mono, int16) en tiempo real; el servidor lo
transcribe por ventanas con Whisper local y devuelve el texto acumulado. El audio nunca
sale de la red: todo el procesamiento ocurre aquí.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import uuid
import wave

import numpy as np
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.config import get_settings
from app.database import SessionLocal
from app.models import Meeting, MeetingStatus
from app.services import transcription

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/meetings", tags=["stream"])

SAMPLE_RATE = 16000


def _save_wav(meeting_id: str, pcm: bytes) -> str:
    settings = get_settings()
    os.makedirs(settings.storage_dir, exist_ok=True)
    dest = os.path.join(settings.storage_dir, f"{meeting_id}-{uuid.uuid4().hex}.wav")
    with wave.open(dest, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(pcm)
    return dest


@router.websocket("/{meeting_id}/stream")
async def stream_transcription(websocket: WebSocket, meeting_id: str) -> None:
    await websocket.accept()
    db = SessionLocal()
    loop = asyncio.get_event_loop()
    window_samples = int(SAMPLE_RATE * get_settings().whisper_live_window_seconds)
    pcm = bytearray()
    committed: list[str] = []
    processed = 0  # muestras ya transcritas
    transcribing = False  # evita solapar transcripciones del mismo stream

    async def flush(force: bool) -> None:
        nonlocal processed, transcribing
        if transcribing and not force:
            return
        total = len(pcm) // 2
        new = total - processed
        if new <= 0 or (not force and new < window_samples):
            return
        transcribing = True
        window = bytes(pcm[processed * 2 :])
        processed = total
        arr = np.frombuffer(window, dtype=np.int16).astype(np.float32) / 32768.0
        try:
            text = await loop.run_in_executor(None, transcription.transcribe_array, arr)
        except Exception:  # noqa: BLE001 - un fragmento fallido no debe cortar la sesión
            logger.exception("Fallo transcribiendo un fragmento en vivo")
            return
        finally:
            transcribing = False
        if text.strip():
            committed.append(text.strip())
            try:
                await websocket.send_json({"type": "partial", "text": " ".join(committed)})
            except Exception:  # noqa: BLE001 - el cliente pudo cerrar
                pass

    def _persist() -> None:
        meeting = db.get(Meeting, meeting_id)
        if meeting is None:
            return
        meeting.transcript = " ".join(committed).strip()
        if pcm:
            if meeting.audio_path and os.path.exists(meeting.audio_path):
                os.remove(meeting.audio_path)
            meeting.audio_path = _save_wav(meeting_id, bytes(pcm))
        db.commit()

    try:
        meeting = db.get(Meeting, meeting_id)
        if meeting is None:
            await websocket.send_json({"type": "error", "message": "Reunión no encontrada"})
            return
        meeting.status = MeetingStatus.IN_PROGRESS
        db.commit()

        while True:
            message = await websocket.receive()
            if message["type"] == "websocket.disconnect":
                break
            chunk = message.get("bytes")
            if chunk:
                pcm.extend(chunk)
                await flush(force=False)
                continue
            text = message.get("text")
            if text:
                try:
                    action = json.loads(text).get("action")
                except json.JSONDecodeError:
                    action = None
                if action == "stop":
                    break

        await flush(force=True)
        _persist()
        try:
            await websocket.send_json({"type": "final", "text": " ".join(committed).strip()})
        except Exception:  # noqa: BLE001
            pass
    except WebSocketDisconnect:
        await flush(force=True)
        _persist()
    finally:
        db.close()
        try:
            await websocket.close()
        except Exception:  # noqa: BLE001
            pass
