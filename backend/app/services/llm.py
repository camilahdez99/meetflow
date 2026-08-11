"""Summarisation and action-item extraction through a local Ollama server.

The only outbound call made by MeetFlow is to `settings.ollama_url`, which is expected
to run inside the same private network, so meeting content never reaches a third party.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "Eres un asistente de actas de reunión para un equipo interno. "
    "Respondes siempre en español y únicamente con JSON válido, sin texto adicional."
)

USER_PROMPT = """\
Analiza la siguiente transcripción de una reunión presencial.

Agenda planificada:
{agenda}

Participantes (usa exactamente estos nombres al asignar tareas):
{participants}

Transcripción:
\"\"\"
{transcript}
\"\"\"

Devuelve un JSON con esta forma exacta:
{{
  "summary": "resumen ejecutivo en 5-10 frases",
  "decisions": ["decisión 1", "decisión 2"],
  "agenda_coverage": [{{"title": "titulo del punto de agenda", "covered": true, "notes": "que se dijo"}}],
  "tasks": [{{"title": "acción concreta", "description": "contexto",
              "assignee": "nombre del participante o null", "due_date": "YYYY-MM-DD o null"}}]
}}
"""


@dataclass
class MeetingAnalysis:
    summary: str = ""
    decisions: list[str] = field(default_factory=list)
    agenda_coverage: list[dict] = field(default_factory=list)
    tasks: list[dict] = field(default_factory=list)


def _extract_json(raw: str) -> dict:
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if not match:
        raise ValueError("El modelo no devolvió JSON analizable")
    return json.loads(match.group(0))


def analyze_meeting(transcript: str, agenda: list[str], participants: list[str]) -> MeetingAnalysis:
    settings = get_settings()
    prompt = USER_PROMPT.format(
        agenda="\n".join(f"- {item}" for item in agenda) or "- (sin agenda registrada)",
        participants="\n".join(f"- {name}" for name in participants) or "- (sin participantes)",
        transcript=transcript.strip(),
    )
    response = httpx.post(
        f"{settings.ollama_url.rstrip('/')}/api/chat",
        json={
            "model": settings.ollama_model,
            "stream": False,
            "format": "json",
            "options": {"temperature": 0.2},
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
        },
        timeout=settings.ollama_timeout_seconds,
    )
    response.raise_for_status()
    content = response.json()["message"]["content"]
    data = _extract_json(content)
    return MeetingAnalysis(
        summary=str(data.get("summary") or "").strip(),
        decisions=[str(item) for item in data.get("decisions") or []],
        agenda_coverage=[item for item in data.get("agenda_coverage") or [] if isinstance(item, dict)],
        tasks=[item for item in data.get("tasks") or [] if isinstance(item, dict)],
    )
