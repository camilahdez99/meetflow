"""Meeting processing pipeline: audio -> transcript -> summary -> tasks -> notifications."""

from __future__ import annotations

import logging
import unicodedata
from datetime import datetime, time, timezone

from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Meeting, MeetingStatus, Notification, Task, User, utcnow
from app.services import llm, transcription

logger = logging.getLogger(__name__)


def _normalize(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value.lower().strip())
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def match_participant(name: str | None, participants: list[User]) -> User | None:
    if not name:
        return None
    target = _normalize(name)
    if not target:
        return None
    for user in participants:
        if _normalize(user.full_name) == target or _normalize(user.email) == target:
            return user
    for user in participants:
        user_tokens = set(_normalize(user.full_name).split())
        target_tokens = set(target.split())
        if user_tokens & target_tokens:
            return user
    return None


def _parse_due_date(raw: object) -> datetime | None:
    if not isinstance(raw, str) or not raw.strip():
        return None
    try:
        parsed = datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = datetime.combine(parsed.date(), time(hour=23, minute=59), tzinfo=timezone.utc)
    return parsed


def apply_analysis(db: Session, meeting: Meeting, analysis: llm.MeetingAnalysis) -> list[Task]:
    meeting.summary = analysis.summary
    meeting.decisions = "\n".join(analysis.decisions)

    coverage_by_title = {_normalize(str(entry.get("title", ""))): entry for entry in analysis.agenda_coverage}
    for item in meeting.agenda_items:
        entry = coverage_by_title.get(_normalize(item.title))
        if entry is None:
            continue
        item.covered = bool(entry.get("covered"))
        notes = entry.get("notes")
        item.notes = str(notes) if notes else None

    participants = [participant.user for participant in meeting.participants]
    created: list[Task] = []
    for raw_task in analysis.tasks:
        title = str(raw_task.get("title") or "").strip()
        if not title:
            continue
        assignee = match_participant(raw_task.get("assignee"), participants)
        description = raw_task.get("description")
        task = Task(
            meeting_id=meeting.id,
            title=title[:500],
            description=str(description) if description else None,
            assignee_id=assignee.id if assignee else None,
            due_date=_parse_due_date(raw_task.get("due_date")),
            auto_generated=True,
        )
        db.add(task)
        db.flush()
        created.append(task)
        if assignee is not None:
            db.add(
                Notification(
                    user_id=assignee.id,
                    task_id=task.id,
                    meeting_id=meeting.id,
                    message=f"Nueva tarea de «{meeting.title}»: {task.title}",
                )
            )
    return created


def process_meeting(meeting_id: str) -> None:
    """Runs in a background task with its own DB session."""
    db = SessionLocal()
    try:
        meeting = db.get(Meeting, meeting_id)
        if meeting is None or not meeting.audio_path:
            logger.warning("Reunión %s sin audio; se omite el procesamiento", meeting_id)
            return

        meeting.status = MeetingStatus.PROCESSING
        meeting.processing_error = None
        db.commit()

        transcript = transcription.transcribe(meeting.audio_path)
        meeting.transcript = transcript
        db.commit()

        analysis = llm.analyze_meeting(
            transcript,
            agenda=[item.title for item in meeting.agenda_items],
            participants=[participant.user.full_name for participant in meeting.participants],
        )
        apply_analysis(db, meeting, analysis)
        meeting.status = MeetingStatus.COMPLETED
        meeting.processed_at = utcnow()
        db.commit()
    except Exception as exc:  # noqa: BLE001 - persist any failure for the UI
        logger.exception("Fallo procesando la reunión %s", meeting_id)
        db.rollback()
        meeting = db.get(Meeting, meeting_id)
        if meeting is not None:
            meeting.status = MeetingStatus.FAILED
            meeting.processing_error = str(exc)[:2000]
            db.commit()
    finally:
        db.close()
