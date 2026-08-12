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
    "Eres un analista que redacta actas ejecutivas de reuniones internas. No transcribes: "
    "ANALIZAS. Identificas de qué trató la reunión, qué es lo importante, qué se concluyó y "
    "por qué importa. Respondes SIEMPRE en español y ÚNICAMENTE con un JSON válido, sin texto "
    "adicional, sin markdown y sin comentarios. Te basas solo en lo que dice la transcripción: "
    "nunca inventas datos, nombres, cifras ni compromisos que no aparezcan."
)

USER_PROMPT = """\
Analiza esta transcripción de una reunión y redacta un acta ejecutiva de calidad.

Agenda planificada:
{agenda}

Participantes (usa EXACTAMENTE estos nombres, tal cual, al asignar tareas):
{participants}

Transcripción:
\"\"\"
{transcript}
\"\"\"

Instrucciones:
- "summary": un resumen ejecutivo ANALÍTICO de 4 a 6 frases, en prosa fluida y bien
  conectada (no una lista). Debe: (1) situar el propósito/contexto de la reunión;
  (2) destacar los puntos MÁS importantes y los datos concretos que se dijeron (cifras,
  resultados, problemas, plazos); (3) explicar las conclusiones y por qué importan.
  Aporta interpretación y jerarquía (qué pesa más), no repitas la conversación literal
  ni rellenes con frases vacías. Todo debe salir de la transcripción.
- "decisions": las decisiones concretas que se tomaron, cada una en una frase clara. Si
  no hubo decisiones, deja la lista vacía [].
- "agenda_coverage": para cada punto de la agenda, si se cubrió y una nota breve de qué se dijo.
- "tasks": extrae CADA compromiso o acción acordada, sin inventar ninguna. Para cada tarea:
    · "title": la acción sintetizada por ti, clara, breve y GENÉRICA, empezando con un verbo.
      NO copies un fragmento literal de la transcripción. Ej: "Enviar el reporte de ventas".
    · "description": UNA frase concisa con el detalle concreto y el contexto (qué hay que
      hacer y para qué), bien redactada.
    · "assignee": EXACTAMENTE uno de los participantes listados, y debe ser QUIEN EJECUTA la
      acción, NO quien la pide, la ordena o la propone.
      Ejemplos de razonamiento:
        - "Camila pide a Jose que envíe el reporte"  -> assignee: Jose (Jose lo hace).
        - "Yo me encargo del contrato, dijo Ana"      -> assignee: Ana.
        - "Habría que renegociar el proveedor" (nadie concreto) -> assignee: null.
      Si de verdad nadie quedó a cargo, usa null; no adivines.

Devuelve solo este JSON:
{{
  "summary": "resumen ejecutivo analítico de 4-6 frases con contexto e interpretación",
  "decisions": ["decisión concreta"],
  "agenda_coverage": [{{"title": "título del punto", "covered": true, "notes": "qué se dijo"}}],
  "tasks": [{{"title": "acción genérica que empieza con verbo",
              "description": "detalle específico y contexto en 1-2 frases",
              "assignee": "nombre exacto de quien ejecuta, o null"}}]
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
            "keep_alive": settings.ollama_keep_alive,
            "options": {
                "temperature": 0.2,
                "num_ctx": settings.ollama_num_ctx,
                "num_predict": settings.ollama_num_predict,
            },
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


def warmup() -> None:
    """Carga el modelo en memoria de Ollama para que el primer análisis no espere la carga."""
    settings = get_settings()
    try:
        httpx.post(
            f"{settings.ollama_url.rstrip('/')}/api/chat",
            json={
                "model": settings.ollama_model,
                "stream": False,
                "keep_alive": settings.ollama_keep_alive,
                "messages": [{"role": "user", "content": "ok"}],
                # Mismo num_ctx que las llamadas reales: si difiere, Ollama recarga el
                # modelo en la primera acta y la primera reunión tarda muchísimo.
                "options": {"num_predict": 1, "num_ctx": settings.ollama_num_ctx},
            },
            timeout=120,
        )
        logger.info("Modelo Ollama %s precargado en memoria", settings.ollama_model)
    except Exception:  # noqa: BLE001 - si Ollama no está listo, se carga en la primera petición real
        logger.warning("No se pudo precargar el modelo Ollama; se cargará al primer uso")
