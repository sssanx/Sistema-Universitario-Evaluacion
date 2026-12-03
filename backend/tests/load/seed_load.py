
"""
Generación de datos ficticios para pruebas de rendimiento.

Base exclusiva: uto_load_test
Estudiantes: 1200
Docentes: 40
Grupos: 40
Asignaciones: 1200
"""

import json
from datetime import timedelta

from sqlalchemy import func, select, text

from app.core.database import engine, SessionLocal
from app.core.models import User, now
from app.core.security import hash_password

from app.modules.evaluacion_docente.models import (
    Questionnaire,
    Period,
    Assignment,
    AcademicGroup,
    GroupEnrollment,
    GroupSubject,
)


TOTAL_STUDENTS = 1200
TOTAL_TEACHERS = 40
TOTAL_GROUPS = 40
STUDENTS_PER_GROUP = 30

PASSWORD = "Carga-UTO-2026!"


def verify_database():

    if engine.url.get_backend_name() != "postgresql":
        raise RuntimeError(
            "Las pruebas requieren PostgreSQL."
        )

    if engine.url.database != "uto_load_test":
        raise RuntimeError(
            "OPERACIÓN CANCELADA: base incorrecta."
        )

    with engine.connect() as conn:
        database = conn.scalar(
            text("SELECT current_database()")
        )

        if database != "uto_load_test":
            raise RuntimeError(
                "OPERACIÓN CANCELADA: conexión incorrecta."
            )

    print("Base de rendimiento verificada.")


def seed_load():

    verify_database()

    with SessionLocal() as db:

        existing = db.scalar(
            select(func.count()).select_from(User)
        )

        if existing:
            raise RuntimeError(
                "La base ya contiene usuarios. "
                "No se crearán registros duplicados."
            )

        try:

            print("Preparando contraseña de pruebas...")

            password_hash = hash_password(PASSWORD)

            print("Creando administrador...")

            admin = User(
                name="Administrador de rendimiento",
                email="admin.load@test.local",
                role="administrador",
                password=password_hash,
            )

            db.add(admin)

            print("Creando 40 docentes ficticios...")

            teachers = [
                User(
                    name=f"Docente ficticio {i:03d}",
                    email=f"docente{i:03d}@test.local",
                    role="docente",
                    password=password_hash,
                )
                for i in range(1, TOTAL_TEACHERS + 1)
            ]

            db.add_all(teachers)

            print("Creando 1200 estudiantes ficticios...")

            students = [
                User(
                    name=f"Estudiante ficticio {i:04d}",
                    email=f"alumno{i:04d}@test.local",
                    role="estudiante",
                    password=password_hash,
                )
                for i in range(1, TOTAL_STUDENTS + 1)
            ]

            db.add_all(students)
            db.flush()

            print("Creando 40 grupos académicos...")

            groups = [
                AcademicGroup(
                    name=f"CARGA-{i:02d}",
                    career="Tecnologías de la Información",
                    academic_term="Periodo de rendimiento",
                    active=True,
                )
                for i in range(1, TOTAL_GROUPS + 1)
            ]

            db.add_all(groups)
            db.flush()

            print("Creando cuestionario de rendimiento...")

            definition = {
                "options": [
                    {
                        "value": 1,
                        "label": "Insuficiente",
                    },
                    {
                        "value": 2,
                        "label": "Satisfactorio",
                    },
                    {
                        "value": 3,
                        "label": "Excelente",
                    },
                ],
                "questions": [
                    {
                        "id": "q1",
                        "section": "Planeación",
                        "text": "El docente prepara sus clases.",
                        "weight": 2,
                    },
                    {
                        "id": "q2",
                        "section": "Enseñanza",
                        "text": "El docente explica claramente.",
                        "weight": 1,
                    },
                    {
                        "id": "q3",
                        "section": "Evaluación",
                        "text": "El docente evalúa correctamente.",
                        "weight": 1,
                    },
                ],
            }

            questionnaire = Questionnaire(
                title="Cuestionario de rendimiento",
                version=1,
                definition=json.dumps(
                    definition,
                    ensure_ascii=False,
                ),
            )

            db.add(questionnaire)
            db.flush()

            print("Creando periodo de evaluación...")

            ranges = [
                {
                    "label": "Área de oportunidad",
                    "minimum": 1.0,
                    "color": "#DC2626",
                    "category": "oportunidad",
                },
                {
                    "label": "Satisfactorio",
                    "minimum": 2.0,
                    "color": "#D97706",
                    "category": "satisfactorio",
                },
                {
                    "label": "Fortaleza",
                    "minimum": 2.5,
                    "color": "#16A34A",
                    "category": "fortaleza",
                },
            ]

            period = Period(
                title="Evaluación de rendimiento UTO",
                questionnaire_id=questionnaire.id,
                start_date=now() - timedelta(days=1),
                end_date=now() + timedelta(days=30),
                status="abierto",
                minimum_responses=5,
                performance_ranges=json.dumps(
                    ranges,
                    ensure_ascii=False,
                ),
                version=1,
            )

            db.add(period)
            db.flush()

            print("Relacionando grupos y docentes...")

            for index, group in enumerate(groups):

                teacher = teachers[index]

                db.add(
                    GroupSubject(
                        group_id=group.id,
                        teacher_id=teacher.id,
                        subject="Asignatura de rendimiento",
                    )
                )

            print("Inscribiendo estudiantes y creando evaluaciones...")

            for index, student in enumerate(students):

                group_index = index // STUDENTS_PER_GROUP

                group = groups[group_index]
                teacher = teachers[group_index]

                db.add(
                    GroupEnrollment(
                        group_id=group.id,
                        student_id=student.id,
                        active=True,
                    )
                )

                db.add(
                    Assignment(
                        period_id=period.id,
                        student_id=student.id,
                        teacher_id=teacher.id,
                        subject="Asignatura de rendimiento",
                        group_name=group.name,
                        group_id=group.id,
                    )
                )

            db.commit()

            print("")
            print("=" * 55)
            print("DATOS DE RENDIMIENTO CREADOS CORRECTAMENTE")
            print("=" * 55)
            print(f"Estudiantes: {TOTAL_STUDENTS}")
            print(f"Docentes: {TOTAL_TEACHERS}")
            print(f"Grupos: {TOTAL_GROUPS}")
            print(f"Inscripciones: {TOTAL_STUDENTS}")
            print(f"Asignaciones: {TOTAL_STUDENTS}")
            print("Administradores: 1")
            print(f"Periodo ID: {period.id}")
            print("Base: uto_load_test")
            print("=" * 55)

        except Exception:

            db.rollback()

            print(
                "Error durante la generación. "
                "Se cancelaron las inserciones no confirmadas."
            )

            raise


if __name__ == "__main__":
    seed_load()
