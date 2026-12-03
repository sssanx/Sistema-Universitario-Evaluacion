
"""Pruebas de seguridad y seguimiento de planes de mejora."""

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.database import SessionLocal
from app.core.models import User, now
from app.core.security import hash_password, attempts
from app.main import app
from app.modules.evaluacion_docente.models import ImprovementPlan

from test_integration_modules import setup_evaluation

EVD = "/api/v1/evaluacion-docente"


@pytest.fixture
def plan_data(clients):
    period, teacher, ids = setup_evaluation(clients)

    admin = clients["administrador"]

    answers = {
        "q1": 3,
        "q2": 3,
        "q3": 3,
    }

    for role, assignment_id in zip(
        ("estudiante", "otro"), ids
    ):
        response = clients[role].post(
            f"{EVD}/asignaciones/{assignment_id}/respuesta",
            json={"answers": answers},
        )

        assert response.status_code == 201, response.text

    response = admin.post(
        f"{EVD}/periodos/{period}/estado",
        json={"status": "cerrado", "version": 3},
    )

    assert response.status_code == 200, response.text

    response = admin.post(
        f"{EVD}/periodos/{period}/estado",
        json={"status": "publicado", "version": 4},
    )

    assert response.status_code == 200, response.text

    return {
        "period_id": period,
        "teacher_id": teacher,
        "opportunity_area": "Actividades prácticas.",
        "action": "Implementar ejercicios prácticos adicionales.",
        "implementation_date": (
            now() + timedelta(days=5)
        ).isoformat(),
        "due_date": (
            now() + timedelta(days=20)
        ).isoformat(),
        "expected_evidence": "Reportes de prácticas realizadas.",
    }


@pytest.fixture
def registered_plan(clients, plan_data):
    response = clients["administrador"].post(
        f"{EVD}/planes",
        json=plan_data,
    )

    assert response.status_code == 201, response.text

    return response.json()["id"]


def test_plan_creation_requires_administrator(clients, plan_data):

    for role in ("estudiante", "docente"):
        response = clients[role].post(
            f"{EVD}/planes",
            json=plan_data,
        )

        assert response.status_code == 403, response.text

    with SessionLocal() as db:
        assert db.scalar(
            select(ImprovementPlan.id)
        ) is None


def test_duplicate_plan_rejected(
    clients, plan_data, registered_plan
):
    response = clients["administrador"].post(
        f"{EVD}/planes",
        json=plan_data,
    )

    assert response.status_code == 409, response.text

    with SessionLocal() as db:
        plans = list(
            db.scalars(select(ImprovementPlan))
        )

        assert len(plans) == 1


def test_plan_requires_valid_dates(clients, plan_data):

    invalid_data = {
        **plan_data,
        "due_date": (
            now() + timedelta(days=1)
        ).isoformat(),
    }

    response = clients["administrador"].post(
        f"{EVD}/planes",
        json=invalid_data,
    )

    assert response.status_code == 422, response.text


def test_student_cannot_access_plans(
    clients, registered_plan
):
    student = clients["estudiante"]

    assert student.get(
        f"{EVD}/planes"
    ).status_code == 403

    response = student.post(
        f"{EVD}/planes/{registered_plan}/avance",
        json={
            "evidence": "Avance no autorizado.",
            "status": "en_proceso",
            "version": 1,
        },
    )

    assert response.status_code == 403, response.text


def test_plan_privacy_between_teachers(
    clients, registered_plan
):

    password = "Prueba-segura-2026!"

    with SessionLocal() as db:
        teacher = User(
            name="Segundo docente ficticio",
            email="otro-docente@test.local",
            role="docente",
            password=hash_password(password),
        )

        db.add(teacher)
        db.commit()

    attempts.clear()

    with TestClient(app) as other_teacher:

        login = other_teacher.post(
            "/api/v1/auth/login",
            json={
                "email": "otro-docente@test.local",
                "password": password,
            },
        )

        assert login.status_code == 200, login.text

        other_teacher.headers["X-CSRF-Token"] = (
            login.json()["csrf"]
        )

        response = other_teacher.get(
            f"{EVD}/planes"
        )

        assert response.status_code == 200
        assert response.json() == []

        response = other_teacher.post(
            f"{EVD}/planes/{registered_plan}/avance",
            json={
                "evidence": "Modificación no autorizada.",
                "status": "en_proceso",
                "version": 1,
            },
        )

        assert response.status_code == 404, response.text

    response = clients["docente"].get(
        f"{EVD}/planes"
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["id"] == registered_plan


def test_teacher_cannot_approve_own_plan(
    clients, registered_plan
):
    teacher = clients["docente"]

    response = teacher.post(
        f"{EVD}/planes/{registered_plan}/avance",
        json={
            "evidence": "Evidencia ficticia.",
            "status": "concluido",
            "version": 1,
        },
    )

    assert response.status_code == 422, response.text

    response = teacher.post(
        f"{EVD}/planes/{registered_plan}/revision",
        json={
            "review_notes": "Aprobación no autorizada.",
            "status": "concluido",
            "version": 1,
        },
    )

    assert response.status_code == 403, response.text


def test_administrator_cannot_approve_pending_plan(
    clients, registered_plan
):
    response = clients["administrador"].post(
        f"{EVD}/planes/{registered_plan}/revision",
        json={
            "review_notes": "Aprobación anticipada.",
            "status": "concluido",
            "version": 1,
        },
    )

    assert response.status_code == 409, response.text


def test_stale_plan_version_rejected(
    clients, registered_plan
):
    teacher = clients["docente"]

    payload = {
        "evidence": "Primer avance ficticio.",
        "status": "en_proceso",
        "version": 1,
    }

    response = teacher.post(
        f"{EVD}/planes/{registered_plan}/avance",
        json=payload,
    )

    assert response.status_code == 200, response.text
    assert response.json()["version"] == 2

    response = teacher.post(
        f"{EVD}/planes/{registered_plan}/avance",
        json=payload,
    )

    assert response.status_code == 409, response.text


def test_plan_review_correction_and_completion(
    clients, registered_plan
):
    admin = clients["administrador"]
    teacher = clients["docente"]

    # Enviar evidencias a revisión.
    response = teacher.post(
        f"{EVD}/planes/{registered_plan}/avance",
        json={
            "evidence": "Primera evidencia documentada.",
            "status": "en_revision",
            "version": 1,
        },
    )

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "en_revision"

    version = response.json()["version"]

    # Impedir modificaciones durante la revisión.
    response = teacher.post(
        f"{EVD}/planes/{registered_plan}/avance",
        json={
            "evidence": "Intento de modificar la evidencia.",
            "status": "en_proceso",
            "version": version,
        },
    )

    assert response.status_code == 409, response.text

    # Devolver para correcciones.
    notes = "Complementar los reportes de actividades."

    response = admin.post(
        f"{EVD}/planes/{registered_plan}/revision",
        json={
            "review_notes": notes,
            "status": "en_proceso",
            "version": version,
        },
    )

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "en_proceso"

    version = response.json()["version"]

    # Comprobar que el docente recibe las observaciones.
    response = teacher.get(f"{EVD}/planes")

    assert response.status_code == 200

    plan = response.json()[0]

    assert plan["review_notes"] == notes
    assert plan["status"] == "en_proceso"

    # Corregir y reenviar las evidencias.
    evidence = "Evidencias corregidas y reportes completos."

    response = teacher.post(
        f"{EVD}/planes/{registered_plan}/avance",
        json={
            "evidence": evidence,
            "status": "en_revision",
            "version": version,
        },
    )

    assert response.status_code == 200, response.text

    version = response.json()["version"]

    # Aprobar definitivamente.
    final_notes = "Se valida el cumplimiento del plan."

    response = admin.post(
        f"{EVD}/planes/{registered_plan}/revision",
        json={
            "review_notes": final_notes,
            "status": "concluido",
            "version": version,
        },
    )

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "concluido"

    version = response.json()["version"]

    # Impedir que el docente modifique el plan concluido.
    response = teacher.post(
        f"{EVD}/planes/{registered_plan}/avance",
        json={
            "evidence": "Intento de modificación posterior.",
            "status": "en_proceso",
            "version": version,
        },
    )

    assert response.status_code == 409, response.text

    # Impedir que el administrador revise nuevamente.
    response = admin.post(
        f"{EVD}/planes/{registered_plan}/revision",
        json={
            "review_notes": "Intento de reabrir el plan.",
            "status": "en_proceso",
            "version": version,
        },
    )

    assert response.status_code == 409, response.text

    # Verificar la persistencia de los datos finales.
    with SessionLocal() as db:
        plan = db.get(
            ImprovementPlan,
            registered_plan,
        )

        assert plan.status == "concluido"
        assert plan.evidence == evidence
        assert plan.review_notes == final_notes
        assert plan.reviewed_at is not None
        assert plan.version == version


def test_unauthenticated_plan_access_rejected(
    registered_plan
):
    with TestClient(app) as anonymous:

        response = anonymous.get(
            f"{EVD}/planes"
        )

        assert response.status_code in (401, 403)

        response = anonymous.post(
            f"{EVD}/planes/{registered_plan}/avance",
            json={
                "evidence": "Acceso sin autenticación.",
                "status": "en_proceso",
                "version": 1,
            },
        )

        assert response.status_code in (401, 403)
