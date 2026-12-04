from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models import MeetingStatus, Role, TaskStatus


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8)


class UserCreate(BaseModel):
    full_name: str
    # Sin login: el correo y la contraseña son opcionales. Si no se envían, el
    # servidor genera valores internos (no se usan para autenticarse).
    email: EmailStr | None = None
    password: str | None = Field(default=None, min_length=8)
    role: Role = Role.MEMBER


class UserUpdate(BaseModel):
    full_name: str | None = None
    role: Role | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=8)


class UserOut(ORMModel):
    id: str
    email: EmailStr
    full_name: str
    role: Role
    is_active: bool


class AgendaItemCreate(BaseModel):
    title: str
    details: str | None = None
    duration_minutes: int = 10


class AgendaItemUpdate(BaseModel):
    title: str | None = None
    details: str | None = None
    duration_minutes: int | None = None
    position: int | None = None
    covered: bool | None = None
    notes: str | None = None


class AgendaItemOut(ORMModel):
    id: str
    title: str
    details: str | None
    duration_minutes: int
    position: int
    covered: bool
    notes: str | None


class ParticipantOut(ORMModel):
    id: str
    user_id: str
    attended: bool
    summary: str | None = None
    user: UserOut


class TaskCreate(BaseModel):
    title: str
    description: str | None = None
    assignee_id: str | None = None
    meeting_id: str | None = None


class TaskUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    assignee_id: str | None = None
    status: TaskStatus | None = None


class TaskOut(ORMModel):
    id: str
    meeting_id: str | None
    title: str
    description: str | None
    assignee_id: str | None
    assignee: UserOut | None
    status: TaskStatus
    auto_generated: bool
    created_at: datetime
    completed_at: datetime | None


class MeetingCreate(BaseModel):
    title: str
    description: str | None = None
    scheduled_at: datetime
    location: str | None = None
    participant_ids: list[str] = []
    agenda_items: list[AgendaItemCreate] = []


class MeetingUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    scheduled_at: datetime | None = None
    location: str | None = None
    status: MeetingStatus | None = None
    participant_ids: list[str] | None = None


class MeetingSummaryOut(ORMModel):
    id: str
    title: str
    scheduled_at: datetime
    location: str | None
    status: MeetingStatus
    task_count: int = 0


class MeetingOut(ORMModel):
    id: str
    title: str
    description: str | None
    scheduled_at: datetime
    location: str | None
    status: MeetingStatus
    created_at: datetime
    processed_at: datetime | None
    processing_error: str | None
    transcript: str | None
    summary: str | None
    decisions: str | None
    has_audio: bool = False
    agenda_items: list[AgendaItemOut] = []
    participants: list[ParticipantOut] = []
    tasks: list[TaskOut] = []


class NotificationOut(ORMModel):
    id: str
    message: str
    task_id: str | None
    meeting_id: str | None
    read: bool
    created_at: datetime


class MemberCompliance(BaseModel):
    user_id: str
    full_name: str
    total: int
    done: int
    pending: int
    completion_rate: float


class MeetingCompliance(BaseModel):
    meeting_id: str
    title: str
    scheduled_at: datetime
    total: int
    done: int
    completion_rate: float


class DashboardOut(BaseModel):
    total_meetings: int
    total_tasks: int
    done_tasks: int
    completion_rate: float
    by_member: list[MemberCompliance]
    by_meeting: list[MeetingCompliance]


class ProcessResult(BaseModel):
    meeting_id: str
    status: MeetingStatus
    detail: str
