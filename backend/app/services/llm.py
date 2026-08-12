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
    "Eres un asistente que redacta actas de reuniones internas. "
    "Respondes SIEMPRE en español y ÚNICAMENTE con un JSON válido, sin texto adicional, "
    "sin markdown y sin comentarios. Te basas solo en lo que dice la transcripción: "
    "nunca inventas datos, nombres, cifras ni compromisos que no aparezcan."
)

USER_PROMPT = """\
Analiza esta transcripción de una reunión presencial y extrae un acta.

Agenda planificada:
{agenda}

Participantes (usa EXACTAMENTE estos nombres, tal cual, al asignar tareas):
{participants}

Transcripción:
\"\"\"
{transcript}
\"\"\"

Instrucciones:
- "summary": resumen ejecutivo BREVE y CONCRETO, de 3 a 5 frases. Menciona los temas
  tratados y los resultados reales (cifras, acuerdos). Nada de relleno ni frases genéricas.
- "decisions": lista de decisiones concretas tomadas. Si no hubo, deja la lista vacía [].
- "agenda_coverage": para cada punto de la agenda indica si se cubrió y una nota corta.
- "tasks": TODO compromiso o acción acordada. Para cada tarea:
    · "title": un título de acción claro, breve y GENÉRICO, redactado por ti. NO copies
      un fragmento literal de la transcripción; sintetiza la acción en pocas palabras,
      empezando con un verbo. Ej: "Enviar el reporte de ventas de agosto".
    · "description": el detalle específico de qué hay que hacer y su contexto, en 1 o 2
      frases claras y bien redactadas (no un pedazo de la conversación).
    · "assignee": EXACTAMENTE uno de los participantes listados; si nadie quedó
      claramente a cargo, usa null.
  No inventes tareas que no se acordaron.

Devuelve solo este JSON:
{{
  "summary": "resumen de 3-5 frases",
  "decisions": ["decisión concreta"],
  "agenda_coverage": [{{"title": "título del punto", "covered": true, "notes": "qué se dijo"}}],
  "tasks": [{{"title": "acción concreta y genérica que empieza con verbo",
              "description": "detalle específico y bien redactado de la tarea",
              "assignee": "nombre exacto del participante o null"}}]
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
