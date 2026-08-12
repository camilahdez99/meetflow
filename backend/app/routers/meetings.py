from __future__ import annotations

import os
import re
import uuid

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse, Response
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.config import get_settings
from app.deps import AdminUser, CurrentUser, DbSession, record_audit
from app.models import (
    AgendaItem,
    Meeting,
    MeetingStatus,
    Participant,
    Role,
    Task,
    User,
    utcnow,
)
from app.schemas import (
    AgendaItemCreate,
    AgendaItemOut,
    AgendaItemUpdate,
    MeetingCreate,
    MeetingOut,
    MeetingSummaryOut,
    MeetingUpdate,
    ProcessResult,
)
from app.services import llm, pdf, pipeline

router = APIRouter(prefix="/api/meetings", tags=["meetings"])

ALLOWED_AUDIO_SUFFIXES = {".wav", ".mp3", ".m4a", ".ogg", ".webm", ".flac", ".mp4"}


def _load_meeting(db: DbSession, meeting_id: str) -> Meeting:
    meeting = db.scalar(
        select(Meeting)
        .where(Meeting.id == meeting_id)
        .options(
            selectinload(Meeting.agenda_items),
            selectinload(Meeting.participants).selectinload(Participant.user),
            selectinload(Meeting.tasks).selectinload(Task.assignee),
        )
    )
    if meeting is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Reunión no encontrada")
    return meeting


def _to_out(meeting: Meeting) -> MeetingOut:
    out = MeetingOut.model_validate(meeting)
    out.has_audio = bool(meeting.audio_path)
    return out


def _set_participants(db: DbSession, meeting: Meeting, participant_ids: list[str]) -> None:
    unique_ids = list(dict.fromkeys(participant_ids))
    found: set[str] = set()
    if unique_ids:
        found = {user.id for user in db.scalars(select(User).where(User.id.in_(unique_ids)))}
    missing = sorted(set(unique_ids) - found)
    if missing:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, f"Usuarios inexistentes: {', '.join(missing)}"
        )
    meeting.participants = [Participant(user_id=user_id) for user_id in unique_ids]


@router.get("", response_model=list[MeetingSummaryOut])
def list_meetings(
    db: DbSession,
    _: CurrentUser,
    status_filter: MeetingStatus | None = Query(default=None, alias="status"),
    search: str | None = None,
    limit: int = Query(default=50, le=200),
    offset: int = 0,
) -> list[MeetingSummaryOut]:
    task_counts = (
        select(Task.meeting_id, func.count(Task.id).label("task_count")).group_by(Task.meeting_id).subquery()
    )
    query = (
        select(Meeting, func.coalesce(task_counts.c.task_count, 0))
        .outerjoin(task_counts, task_counts.c.meeting_id == Meeting.id)
        .order_by(Meeting.scheduled_at.desc())
    )
    if status_filter is not None:
        query = query.where(Meeting.status == status_filter)
    if search:
        query = query.where(Meeting.title.ilike(f"%{search}%"))
    rows = db.execute(query.limit(limit).offset(offset)).all()
    results = []
    for meeting, count in rows:
        summary = MeetingSummaryOut.model_validate(meeting)
        summary.task_count = count
        results.append(summary)
    return results


@router.post("", response_model=MeetingOut, status_code=status.HTTP_201_CREATED)
def create_meeting(payload: MeetingCreate, db: DbSession, user: CurrentUser) -> MeetingOut:
    meeting = Meeting(
        title=payload.title,
        description=payload.description,
        scheduled_at=payload.scheduled_at,
        location=payload.location,
        created_by_id=user.id,
    )
    meeting.agenda_items = [
        AgendaItem(
            title=item.title,
            details=item.details,
            duration_minutes=item.duration_minutes,
            position=index,
        )
        for index, item in enumerate(payload.agenda_items)
    ]
    db.add(meeting)
    _set_participants(db, meeting, payload.participant_ids)
    db.flush()
    record_audit(db, user, "create", "meeting", meeting.id)
    db.commit()
    return _to_out(_load_meeting(db, meeting.id))


@router.get("/{meeting_id}", response_model=MeetingOut)
def get_meeting(meeting_id: str, db: DbSession, _: CurrentUser) -> MeetingOut:
    return _to_out(_load_meeting(db, meeting_id))


@router.get("/{meeting_id}/pdf")
def download_pdf(meeting_id: str, db: DbSession, _: CurrentUser) -> Response:
    """Acta de la reunión (resumen, decisiones, tareas y transcripción) en PDF."""
    meeting = _load_meeting(db, meeting_id)
    data = pdf.build_meeting_pdf(meeting)
    slug = re.sub(r"[^a-z0-9]+", "-", meeting.title.lower()).strip("-")[:50] or "reunion"
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="acta-{slug}.pdf"'},
    )


@router.patch("/{meeting_id}", response_model=MeetingOut)
def update_meeting(meeting_id: str, payload: MeetingUpdate, db: DbSession, user: CurrentUser) -> MeetingOut:
    meeting = _load_meeting(db, meeting_id)
    for field in ("title", "description", "scheduled_at", "location", "status"):
        value = getattr(payload, field)
        if value is not None:
            setattr(meeting, field, value)
    if payload.participant_ids is not None:
        _set_participants(db, meeting, payload.participant_ids)
    record_audit(db, user, "update", "meeting", meeting.id)
    db.commit()
    return _to_out(_load_meeting(db, meeting_id))


@router.delete("/{meeting_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
def delete_meeting(meeting_id: str, db: DbSession, admin: AdminUser) -> None:
    meeting = _load_meeting(db, meeting_id)
    if meeting.audio_path and os.path.exists(meeting.audio_path):
        os.remove(meeting.audio_path)
    db.delete(meeting)
    record_audit(db, admin, "delete", "meeting", meeting_id)
    db.commit()


@router.post("/{meeting_id}/agenda", response_model=AgendaItemOut, status_code=status.HTTP_201_CREATED)
def add_agenda_item(meeting_id: str, payload: AgendaItemCreate, db: DbSession, _: CurrentUser) -> AgendaItem:
    meeting = _load_meeting(db, meeting_id)
    item = AgendaItem(
        meeting_id=meeting.id,
        title=payload.title,
        details=payload.details,
        duration_minutes=payload.duration_minutes,
        position=len(meeting.agenda_items),
    )
    db.add(item)
    db.commit()
    return item


@router.patch("/{meeting_id}/agenda/{item_id}", response_model=AgendaItemOut)
def update_agenda_item(
    meeting_id: str, item_id: str, payload: AgendaItemUpdate, db: DbSession, _: CurrentUser
) -> AgendaItem:
    item = db.get(AgendaItem, item_id)
    if item is None or item.meeting_id != meeting_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Punto de agenda no encontrado")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(item, field, value)
    db.commit()
    return item


@router.delete("/{meeting_id}/agenda/{item_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
def delete_agenda_item(meeting_id: str, item_id: str, db: DbSession, _: CurrentUser) -> None:
    item = db.get(AgendaItem, item_id)
    if item is None or item.meeting_id != meeting_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Punto de agenda no encontrado")
    db.delete(item)
    db.commit()


@router.post("/{meeting_id}/audio", response_model=ProcessResult)
async def upload_audio(
    meeting_id: str,
    db: DbSession,
    user: CurrentUser,
    background: BackgroundTasks,
    file: UploadFile = File(...),
) -> ProcessResult:
    settings = get_settings()
    meeting = _load_meeting(db, meeting_id)
    suffix = os.path.splitext(file.filename or "")[1].lower()
    if suffix not in ALLOWED_AUDIO_SUFFIXES:
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            f"Formato no permitido. Use: {', '.join(sorted(ALLOWED_AUDIO_SUFFIXES))}",
        )

    os.makedirs(settings.storage_dir, exist_ok=True)
    destination = os.path.join(settings.storage_dir, f"{meeting.id}-{uuid.uuid4().hex}{suffix}")
    max_bytes = settings.max_upload_mb * 1024 * 1024
    written = 0
    with open(destination, "wb") as buffer:
        while chunk := await file.read(1024 * 1024):
            written += len(chunk)
            if written > max_bytes:
                buffer.close()
                os.remove(destination)
                raise HTTPException(
                    status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    f"El audio supera el límite de {settings.max_upload_mb} MB",
                )
            buffer.write(chunk)

    if meeting.audio_path and os.path.exists(meeting.audio_path):
        os.remove(meeting.audio_path)
    meeting.audio_path = destination
    meeting.status = MeetingStatus.PROCESSING
    record_audit(db, user, "upload_audio", "meeting", meeting.id)
    db.commit()

    background.add_task(pipeline.process_meeting, meeting.id)
    return ProcessResult(
        meeting_id=meeting.id,
        status=MeetingStatus.PROCESSING,
        detail="Audio recibido. Transcripción y resumen en proceso de forma local.",
    )


@router.get("/{meeting_id}/audio")
def download_audio(meeting_id: str, db: DbSession, user: CurrentUser) -> FileResponse:
    meeting = _load_meeting(db, meeting_id)
    if user.role != Role.ADMIN and all(p.user_id != user.id for p in meeting.participants):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Sin acceso al audio de esta reunión")
    if not meeting.audio_path or not os.path.exists(meeting.audio_path):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "La reunión no tiene audio almacenado")
    return FileResponse(meeting.audio_path, filename=os.path.basename(meeting.audio_path))


@router.delete("/{meeting_id}/audio", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
def delete_audio(meeting_id: str, db: DbSession, admin: AdminUser) -> None:
    """Retention control: drop the raw recording once the minutes are approved."""
    meeting = _load_meeting(db, meeting_id)
    if meeting.audio_path and os.path.exists(meeting.audio_path):
        os.remove(meeting.audio_path)
    meeting.audio_path = None
    record_audit(db, admin, "delete_audio", "meeting", meeting.id)
    db.commit()


@router.post("/{meeting_id}/transcript", response_model=MeetingOut)
def set_transcript(meeting_id: str, payload: dict, db: DbSession, user: CurrentUser) -> MeetingOut:
    """Manual transcript entry for meetings recorded outside the system."""
    transcript = str(payload.get("transcript") or "").strip()
    if not transcript:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "La transcripción está vacía")
    meeting = _load_meeting(db, meeting_id)
    meeting.transcript = transcript
    record_audit(db, user, "set_transcript", "meeting", meeting.id)
    db.commit()
    return _to_out(_load_meeting(db, meeting_id))


@router.post("/{meeting_id}/analyze", response_model=MeetingOut)
def analyze(meeting_id: str, db: DbSession, user: CurrentUser) -> MeetingOut:
    """Re-run summary + task extraction over the stored transcript (synchronous)."""
    meeting = _load_meeting(db, meeting_id)
    if not meeting.transcript:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "La reunión no tiene transcripción")
    try:
        analysis = llm.analyze_meeting(
            meeting.transcript,
            agenda=[item.title for item in meeting.agenda_items],
            participants=[participant.user.full_name for participant in meeting.participants],
        )
    except Exception as exc:  # noqa: BLE001 - surface local model errors to the UI
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"Error del modelo local: {exc}") from exc

    pipeline.apply_analysis(db, meeting, analysis)
    meeting.status = MeetingStatus.COMPLETED
    meeting.processed_at = utcnow()
    meeting.processing_error = None
    record_audit(db, user, "analyze", "meeting", meeting.id)
    db.commit()
    return _to_out(_load_meeting(db, meeting_id))


@router.post("/{meeting_id}/reprocess", response_model=ProcessResult)
def reprocess(meeting_id: str, db: DbSession, admin: AdminUser, background: BackgroundTasks) -> ProcessResult:
    meeting = _load_meeting(db, meeting_id)
    if not meeting.audio_path:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "La reunión no tiene audio almacenado")
    meeting.status = MeetingStatus.PROCESSING
    db.commit()
    background.add_task(pipeline.process_meeting, meeting.id)
    return ProcessResult(meeting_id=meeting.id, status=MeetingStatus.PROCESSING, detail="Reprocesando")
