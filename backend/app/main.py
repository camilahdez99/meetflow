import logging
import os
import threading

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select

from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app.models import Role, User
from app.routers import auth, dashboard, meetings, stream, tasks, users
from app.security import hash_password
from app.services import llm, transcription

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

settings = get_settings()

app = FastAPI(
    title="MeetFlow",
    description="Gestión interna de reuniones presenciales con transcripción y resúmenes locales.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for router in (auth.router, users.router, meetings.router, tasks.router, dashboard.router, stream.router):
    app.include_router(router)


def bootstrap() -> None:
    os.makedirs(settings.storage_dir, exist_ok=True)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if db.scalar(select(User).limit(1)) is None:
            db.add(
                User(
                    email=settings.bootstrap_admin_email.lower(),
                    full_name=settings.bootstrap_admin_name,
                    hashed_password=hash_password(settings.bootstrap_admin_password),
                    role=Role.ADMIN,
                )
            )
            db.commit()
            logger.info("Usuario administrador inicial creado: %s", settings.bootstrap_admin_email)


def _warmup() -> None:
    """Precarga modelos (Whisper y Ollama) fuera del hilo principal para no bloquear el arranque."""
    transcription.warmup()
    llm.warmup()


@app.on_event("startup")
def on_startup() -> None:
    bootstrap()
    threading.Thread(target=_warmup, name="warmup", daemon=True).start()


@app.get("/api/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/config", tags=["health"])
def public_config() -> dict[str, bool]:
    """Config pública para el frontend (p. ej. si el login está activo)."""
    return {"require_auth": settings.require_auth}
