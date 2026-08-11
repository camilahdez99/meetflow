from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.deps import CurrentUser, DbSession, record_audit
from app.models import Notification, Task, TaskStatus, utcnow
from app.schemas import NotificationOut, TaskCreate, TaskOut, TaskUpdate

router = APIRouter(prefix="/api", tags=["tasks"])


@router.get("/tasks", response_model=list[TaskOut])
def list_tasks(
    db: DbSession,
    _: CurrentUser,
    assignee_id: str | None = None,
    meeting_id: str | None = None,
    status_filter: TaskStatus | None = Query(default=None, alias="status"),
) -> list[Task]:
    query = select(Task).options(selectinload(Task.assignee)).order_by(Task.created_at.desc())
    if assignee_id:
        query = query.where(Task.assignee_id == assignee_id)
    if meeting_id:
        query = query.where(Task.meeting_id == meeting_id)
    if status_filter is not None:
        query = query.where(Task.status == status_filter)
    return list(db.scalars(query))


@router.get("/tasks/mine", response_model=list[TaskOut])
def my_tasks(db: DbSession, user: CurrentUser) -> list[Task]:
    return list(
        db.scalars(
            select(Task)
            .options(selectinload(Task.assignee))
            .where(Task.assignee_id == user.id)
            .order_by(Task.status, Task.due_date.nulls_last())
        )
    )


@router.post("/tasks", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
def create_task(payload: TaskCreate, db: DbSession, user: CurrentUser) -> Task:
    task = Task(
        meeting_id=payload.meeting_id,
        title=payload.title,
        description=payload.description,
        assignee_id=payload.assignee_id,
        due_date=payload.due_date,
    )
    db.add(task)
    db.flush()
    if task.assignee_id:
        db.add(
            Notification(
                user_id=task.assignee_id,
                task_id=task.id,
                meeting_id=task.meeting_id,
                message=f"Nueva tarea asignada: {task.title}",
            )
        )
    record_audit(db, user, "create", "task", task.id)
    db.commit()
    return task


@router.patch("/tasks/{task_id}", response_model=TaskOut)
def update_task(task_id: str, payload: TaskUpdate, db: DbSession, user: CurrentUser) -> Task:
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tarea no encontrada")
    previous_assignee = task.assignee_id
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(task, field, value)
    if payload.status is not None:
        task.completed_at = utcnow() if payload.status == TaskStatus.DONE else None
    if payload.assignee_id and payload.assignee_id != previous_assignee:
        db.add(
            Notification(
                user_id=payload.assignee_id,
                task_id=task.id,
                meeting_id=task.meeting_id,
                message=f"Se te reasignó la tarea: {task.title}",
            )
        )
    record_audit(db, user, "update", "task", task.id)
    db.commit()
    return task


@router.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(task_id: str, db: DbSession, user: CurrentUser) -> None:
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tarea no encontrada")
    db.delete(task)
    record_audit(db, user, "delete", "task", task_id)
    db.commit()


@router.get("/notifications", response_model=list[NotificationOut])
def list_notifications(db: DbSession, user: CurrentUser, unread_only: bool = False) -> list[Notification]:
    query = select(Notification).where(Notification.user_id == user.id)
    if unread_only:
        query = query.where(Notification.read.is_(False))
    return list(db.scalars(query.order_by(Notification.created_at.desc()).limit(100)))


@router.post("/notifications/{notification_id}/read", response_model=NotificationOut)
def mark_read(notification_id: str, db: DbSession, user: CurrentUser) -> Notification:
    notification = db.get(Notification, notification_id)
    if notification is None or notification.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Notificación no encontrada")
    notification.read = True
    db.commit()
    return notification
