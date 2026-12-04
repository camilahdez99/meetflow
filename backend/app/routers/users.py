import re
import unicodedata
import uuid

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.deps import AdminUser, CurrentUser, DbSession, record_audit
from app.models import User
from app.schemas import UserCreate, UserOut, UserUpdate
from app.security import hash_password

router = APIRouter(prefix="/api/users", tags=["users"])


def _slugify(name: str) -> str:
    normalized = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", ".", normalized.lower()).strip(".")[:40]


@router.get("", response_model=list[UserOut])
def list_users(db: DbSession, _: CurrentUser) -> list[User]:
    return list(db.scalars(select(User).order_by(User.full_name)))


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(payload: UserCreate, db: DbSession, admin: AdminUser) -> User:
    if payload.email:
        email = payload.email.lower()
    else:
        # Correo interno único; no se usa para iniciar sesión.
        email = f"{_slugify(payload.full_name) or 'miembro'}-{uuid.uuid4().hex[:6]}@equipo.meetflow.corp"
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Ya existe un usuario con ese correo")
    # Contraseña aleatoria cuando no se define (sin login no se utiliza).
    password = payload.password or uuid.uuid4().hex
    user = User(
        email=email,
        full_name=payload.full_name,
        hashed_password=hash_password(password),
        role=payload.role,
    )
    db.add(user)
    db.flush()
    record_audit(db, admin, "create", "user", user.id)
    db.commit()
    return user


@router.patch("/{user_id}", response_model=UserOut)
def update_user(user_id: str, payload: UserUpdate, db: DbSession, admin: AdminUser) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Usuario no encontrado")
    if payload.full_name is not None:
        user.full_name = payload.full_name
    if payload.role is not None:
        user.role = payload.role
    if payload.is_active is not None:
        user.is_active = payload.is_active
    if payload.password:
        user.hashed_password = hash_password(payload.password)
    record_audit(db, admin, "update", "user", user.id)
    db.commit()
    return user
