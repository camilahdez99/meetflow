from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.services import llm, pipeline


def _create_member(client: TestClient, headers: dict[str, str], email: str, name: str) -> dict:
    response = client.post(
        "/api/users",
        headers=headers,
        json={"email": email, "full_name": name, "password": "secreta123"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_login_required(client: TestClient) -> None:
    assert client.get("/api/meetings").status_code == 401


def test_health(client: TestClient) -> None:
    assert client.get("/api/health").json() == {"status": "ok"}


def test_meeting_lifecycle_and_dashboard(client: TestClient, admin_headers: dict[str, str]) -> None:
    member = _create_member(client, admin_headers, "ana@meetflow.corp", "Ana Torres")

    scheduled = datetime.now(timezone.utc) + timedelta(days=1)
    response = client.post(
        "/api/meetings",
        headers=admin_headers,
        json={
            "title": "Comité semanal",
            "scheduled_at": scheduled.isoformat(),
            "location": "Sala 2",
            "participant_ids": [member["id"]],
            "agenda_items": [{"title": "Avance de ventas", "duration_minutes": 15}],
        },
    )
    assert response.status_code == 201, response.text
    meeting = response.json()
    assert len(meeting["agenda_items"]) == 1
    assert meeting["participants"][0]["user"]["full_name"] == "Ana Torres"

    task = client.post(
        "/api/tasks",
        headers=admin_headers,
        json={
            "title": "Enviar reporte",
            "assignee_id": member["id"],
            "meeting_id": meeting["id"],
            "due_date": (datetime.now(timezone.utc) - timedelta(days=2)).isoformat(),
        },
    ).json()

    dashboard = client.get("/api/dashboard", headers=admin_headers).json()
    assert dashboard["total_tasks"] == 1
    assert dashboard["overdue_tasks"] == 1

    updated = client.patch(f"/api/tasks/{task['id']}", headers=admin_headers, json={"status": "done"})
    assert updated.status_code == 200
    assert updated.json()["completed_at"] is not None

    dashboard = client.get("/api/dashboard", headers=admin_headers).json()
    assert dashboard["completion_rate"] == 100.0
    assert dashboard["overdue_tasks"] == 0

    member_login = client.post(
        "/api/auth/login", json={"email": "ana@meetflow.corp", "password": "secreta123"}
    ).json()
    member_headers = {"Authorization": f"Bearer {member_login['access_token']}"}
    notifications = client.get("/api/notifications", headers=member_headers).json()
    assert any("Enviar reporte" in item["message"] for item in notifications)


def test_member_cannot_create_users(client: TestClient, admin_headers: dict[str, str]) -> None:
    _create_member(client, admin_headers, "luis@meetflow.corp", "Luis Gómez")
    token = client.post(
        "/api/auth/login", json={"email": "luis@meetflow.corp", "password": "secreta123"}
    ).json()["access_token"]
    response = client.post(
        "/api/users",
        headers={"Authorization": f"Bearer {token}"},
        json={"email": "x@meetflow.corp", "full_name": "X", "password": "secreta123"},
    )
    assert response.status_code == 403


def test_change_own_password(client: TestClient, admin_headers: dict[str, str]) -> None:
    _create_member(client, admin_headers, "diego@meetflow.corp", "Diego Núñez")
    token = client.post(
        "/api/auth/login", json={"email": "diego@meetflow.corp", "password": "secreta123"}
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Wrong current password is rejected.
    wrong = client.post(
        "/api/auth/change-password",
        headers=headers,
        json={"current_password": "incorrecta", "new_password": "nuevaclave123"},
    )
    assert wrong.status_code == 400

    # Correct current password changes it.
    ok = client.post(
        "/api/auth/change-password",
        headers=headers,
        json={"current_password": "secreta123", "new_password": "nuevaclave123"},
    )
    assert ok.status_code == 204

    # Old password no longer works; the new one does.
    def _login_status(password: str) -> int:
        return client.post(
            "/api/auth/login",
            json={"email": "diego@meetflow.corp", "password": password},
        ).status_code

    assert _login_status("secreta123") == 401
    assert _login_status("nuevaclave123") == 200


def test_apply_analysis_assigns_tasks(client: TestClient, admin_headers: dict[str, str], db_session) -> None:
    from app.models import Meeting

    member = _create_member(client, admin_headers, "sofia@meetflow.corp", "Sofía Ramírez")
    meeting_id = client.post(
        "/api/meetings",
        headers=admin_headers,
        json={
            "title": "Planeación",
            "scheduled_at": datetime.now(timezone.utc).isoformat(),
            "participant_ids": [member["id"]],
            "agenda_items": [{"title": "Presupuesto"}],
        },
    ).json()["id"]

    meeting = db_session.get(Meeting, meeting_id)
    analysis = llm.MeetingAnalysis(
        summary="Se revisó el presupuesto.",
        decisions=["Aprobar el presupuesto"],
        agenda_coverage=[{"title": "presupuesto", "covered": True, "notes": "Revisado"}],
        tasks=[{"title": "Actualizar el presupuesto", "assignee": "sofia ramirez", "due_date": "2030-01-15"}],
    )
    created = pipeline.apply_analysis(db_session, meeting, analysis)
    db_session.commit()

    assert len(created) == 1
    assert created[0].assignee_id == member["id"]
    assert created[0].auto_generated is True

    detail = client.get(f"/api/meetings/{meeting_id}", headers=admin_headers).json()
    assert detail["summary"] == "Se revisó el presupuesto."
    assert detail["agenda_items"][0]["covered"] is True
