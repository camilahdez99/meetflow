# MeetFlow

Sistema interno para gestionar las reuniones presenciales del equipo: cronograma previo,
grabación y transcripción de la sesión, resumen automático, asignación de tareas a cada
integrante, historial de reuniones y dashboard de cumplimiento.

**Todo el procesamiento ocurre dentro de su red.** La transcripción usa `faster-whisper`
en el propio servidor y los resúmenes usan un modelo open-source servido por Ollama en la
misma red de Docker. No hay integraciones con servicios de terceros ni envío de correo:
las notificaciones de tareas son internas a la aplicación.

## Funcionalidades

| Módulo | Descripción |
| --- | --- |
| Cronograma | Puntos de agenda con duración y detalle; se marcan como cubiertos durante o después de la reunión. |
| Captura | Grabación desde el navegador (micrófono de la sala) o carga de un archivo de audio existente. |
| Transcripción | `faster-whisper` local, con detección de voz (VAD) y español por defecto. |
| Resumen | Modelo local vía Ollama: resumen ejecutivo, decisiones y cobertura de cada punto de agenda. |
| Tareas | Extracción automática de compromisos, emparejados por nombre con los participantes, con fecha límite. |
| Historial | Listado y búsqueda de reuniones anteriores con su acta, transcripción y tareas. |
| Cumplimiento | Dashboard con porcentaje de tareas completadas por integrante y por reunión, y tareas vencidas. |
| Seguridad | Autenticación JWT, roles (administrador/miembro), registro de auditoría y borrado de grabaciones bajo demanda. |

## Puesta en marcha (Docker)

```bash
cp .env.example .env
# Edite .env: JWT_SECRET (openssl rand -hex 32), contraseñas y FRONTEND_BIND
docker compose up -d --build
docker compose exec ollama ollama pull llama3.1:8b   # una sola vez
```

La aplicación queda en `http://<servidor>:8080`. Ingrese con `BOOTSTRAP_ADMIN_EMAIL` /
`BOOTSTRAP_ADMIN_PASSWORD` y cambie su contraseña desde *Mi cuenta*. Un administrador
también puede fijar o restablecer la contraseña de cualquier integrante desde *Equipo*.

> El primer procesamiento descarga el modelo de Whisper (~500 MB para `small`) desde
> Hugging Face. Si el servidor no tiene salida a Internet, copie el modelo previamente al
> volumen `whisper_models`.

## Desarrollo local

```bash
# Backend
cd backend
python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
DATABASE_URL=sqlite:///./dev.db .venv/bin/uvicorn app.main:app --reload

# Frontend (proxy a http://localhost:8000)
cd frontend && npm install && npm run dev
```

Verificaciones:

```bash
cd backend && .venv/bin/ruff check . && .venv/bin/pytest
cd frontend && npm run lint && npm run build
```

## Notas de seguridad

- Ningún dato de las reuniones sale de la red: la única llamada saliente del backend es a
  Ollama dentro de la red de Docker.
- Postgres y Ollama no publican puertos al host; solo el frontend (por defecto en
  `127.0.0.1:8080`). Cambie `FRONTEND_BIND` a la IP privada del servidor para exponerlo a
  la LAN, preferiblemente detrás de un proxy con TLS.
- Las contraseñas se almacenan con bcrypt y los tokens JWT expiran a las 12 horas.
- Las acciones sensibles (crear/editar usuarios y reuniones, subir o borrar audio) quedan
  en la tabla `audit_logs`.
- Retención: un administrador puede borrar la grabación de una reunión conservando el
  acta y las tareas (*Borrar grabación* en el detalle de la reunión).
