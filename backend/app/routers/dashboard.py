from datetime import datetime, timezone

from fastapi import APIRouter
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.deps import CurrentUser, DbSession
from app.models import Meeting, Task, TaskStatus, User
from app.schemas import DashboardOut, MeetingCompliance, MemberCompliance

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])

OPEN_STATUSES = {TaskStatus.PENDING, TaskStatus.IN_PROGRESS, TaskStatus.BLOCKED}


def _rate(done: int, total: int) -> float:
    return round(done / total * 100, 1) if total else 0.0


def _is_overdue(task: Task, now: datetime) -> bool:
    if task.due_date is None or task.status not in OPEN_STATUSES:
        return False
    due = task.due_date if task.due_date.tzinfo else task.due_date.replace(tzinfo=timezone.utc)
    return due < now


@router.get("", response_model=DashboardOut)
def compliance(db: DbSession, _: CurrentUser) -> DashboardOut:
    now = datetime.now(timezone.utc)
    tasks = list(db.scalars(select(Task).options(selectinload(Task.assignee))))
    meetings = list(db.scalars(select(Meeting).order_by(Meeting.scheduled_at.desc())))
    users = list(db.scalars(select(User).where(User.is_active.is_(True)).order_by(User.full_name)))

    counted = [task for task in tasks if task.status != TaskStatus.CANCELLED]
    done_total = sum(1 for task in counted if task.status == TaskStatus.DONE)
    overdue_total = sum(1 for task in counted if _is_overdue(task, now))

    by_member = []
    for user in users:
        user_tasks = [task for task in counted if task.assignee_id == user.id]
        done = sum(1 for task in user_tasks if task.status == TaskStatus.DONE)
        overdue = sum(1 for task in user_tasks if _is_overdue(task, now))
        by_member.append(
            MemberCompliance(
                user_id=user.id,
                full_name=user.full_name,
                total=len(user_tasks),
                done=done,
                overdue=overdue,
                pending=len(user_tasks) - done,
                completion_rate=_rate(done, len(user_tasks)),
            )
        )

    by_meeting = []
    for meeting in meetings[:20]:
        meeting_tasks = [task for task in counted if task.meeting_id == meeting.id]
        done = sum(1 for task in meeting_tasks if task.status == TaskStatus.DONE)
        by_meeting.append(
            MeetingCompliance(
                meeting_id=meeting.id,
                title=meeting.title,
                scheduled_at=meeting.scheduled_at,
                total=len(meeting_tasks),
                done=done,
                completion_rate=_rate(done, len(meeting_tasks)),
            )
        )

    return DashboardOut(
        total_meetings=len(meetings),
        total_tasks=len(counted),
        done_tasks=done_total,
        overdue_tasks=overdue_total,
        completion_rate=_rate(done_total, len(counted)),
        by_member=by_member,
        by_meeting=by_meeting,
    )
