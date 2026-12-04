from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import AuditLog, Role, User
from app.security import decode_access_token

bearer_scheme = HTTPBearer(auto_error=False)


def _default_user(db: Session) -> User:
    """Identidad usada cuando la app corre sin credenciales (uso interno en un PC)."""
    settings = get_settings()
    # 1) un administrador activo
    user = db.scalar(
        select(User)
        .where(User.role == Role.ADMIN, User.is_active.is_(True))
        .order_by(User.created_at)
    )
    # 2) el administrador inicial por su correo, aunque esté inactivo
    if user is None:
        user = db.scalar(select(User).where(User.email == settings.bootstrap_admin_email.lower()))
    # 3) cualquier administrador
    if user is None:
        user = db.scalar(select(User).where(User.role == Role.ADMIN).order_by(User.created_at))
    # 4) cualquier usuario
    if user is None:
        user = db.scalar(select(User).order_by(User.created_at))
    if user is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "No hay usuarios configurados")
    return user


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    require_auth = get_settings().require_auth

    if credentials is not None:
        try:
            payload = decode_access_token(credentials.credentials)
        except jwt.PyJWTError as exc:
            if not require_auth:
                return _default_user(db)
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Token inválido o expirado") from exc
        user = db.get(User, payload.get("sub"))
        if user is not None and user.is_active:
            return user
        if not require_auth:
            return _default_user(db)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Usuario no válido")

    # Sin credenciales: en modo interno devolvemos el admin por defecto.
    if not require_auth:
        return _default_user(db)
    raise HTTPException(status.HTTP_401_UNAUTHORIZED, "No autenticado")


CurrentUser = Annotated[User, Depends(get_current_user)]
DbSession = Annotated[Session, Depends(get_db)]


def require_admin(user: CurrentUser) -> User:
    # Sin login (uso interno en un PC) el operador tiene acceso completo.
    if not get_settings().require_auth:
        return user
    if user.role != Role.ADMIN:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Se requiere rol de administrador")
    return user


AdminUser = Annotated[User, Depends(require_admin)]


def record_audit(db: Session, user: User | None, action: str, entity: str, entity_id: str | None) -> None:
    db.add(
        AuditLog(
            user_id=user.id if user else None,
            action=action,
            entity=entity,
            entity_id=entity_id,
        )
    )
