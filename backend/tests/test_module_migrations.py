
import os
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import make_url

from app.core.database import SessionLocal
from app.core.models import User

from app.modules.becas.models import (
    ScholarshipPaymentOrder,
    ScholarshipApplication,
    ScholarshipDocument,
)

from app.modules.becas.domain import DOCUMENTOS

from app.modules.evaluacion_docente.models import (
    Assignment,
    Submission,
)


def test_migrations_register_all_modules_without_importing_main(tmp_path):
    """Un proceso de Alembic nuevo no depende de que Uvicorn importe los modelos."""

    root = Path(__file__).resolve().parents[2]
    test_url = os.getenv("TEST_DATABASE_URL")

    if test_url:
        url = make_url(test_url)

        assert url.database and url.database.endswith("_test"), (
            "Se requiere una base desechable de pruebas."
        )

        assert url.get_backend_name() == "postgresql", (
            "Esta ruta requiere PostgreSQL."
        )

        # Base independiente para verificar las migraciones desde cero.
        temporary_name = f"uto_migrations_{uuid4().hex}_test"

        maintenance = create_engine(
            url.set(database="postgres"),
            isolation_level="AUTOCOMMIT",
        )

        created = False

        try:
            with maintenance.connect() as conn:
                conn.execute(
                    text(f'CREATE DATABASE "{temporary_name}"')
                )

            created = True

            temporary_url = url.set(
                database=temporary_name
            ).render_as_string(hide_password=False)

            run_migration_check(
                root,
                tmp_path,
                temporary_url,
            )

        finally:
            try:
                # Eliminar exclusivamente la base creada por esta prueba.
                if created:
                    with maintenance.connect() as conn:
                        conn.execute(
                            text(f'DROP DATABASE "{temporary_name}"')
                        )
            finally:
                maintenance.dispose()

    else:
        # Conservar la alternativa original para SQLite.
        run_migration_check(
            root,
            tmp_path,
            "sqlite:///" + (tmp_path / "schema.sqlite").as_posix(),
        )


def run_migration_check(root, tmp_path, database_url):
    """Ejecuta las migraciones en un proceso independiente."""

    env = dict(
        os.environ,
        DATABASE_URL=database_url,
        DATA_DIR=str(tmp_path / "files"),
        APP_ENV="test",
        GOOGLE_CLIENT_ID="",
        GOOGLE_CLIENT_SECRET="",
        SMTP_HOST="",
        SMTP_PASSWORD="",
    )

    env.pop("TEST_DATABASE_URL", None)

    source = (
        "from alembic import command; "
        "from alembic.config import Config; "
        "c=Config('backend/alembic.ini'); "
        "command.upgrade(c,'head'); "
        "command.check(c)"
    )

    result = subprocess.run(
        [sys.executable, "-c", source],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, (
        result.stdout + result.stderr
    )


def test_development_seed_is_idempotent_and_has_no_fake_bank_reference():

    import manage

    manage.seed()

    with SessionLocal() as db:
        first = [
            db.scalar(select(func.count()).select_from(table))
            for table in (User, Assignment, Submission)
        ]

        assert db.scalar(
            select(User).where(User.role == "docente")
        )

    manage.seed()

    with SessionLocal() as db:
        assert first == [
            db.scalar(select(func.count()).select_from(table))
            for table in (User, Assignment, Submission)
        ]

        assert all(
            not order.reference
            for order in db.scalars(
                select(ScholarshipPaymentOrder)
            )
        )

        approved = db.scalar(
            select(ScholarshipApplication).where(
                ScholarshipApplication.status == "aprobada"
            )
        )

        validated = set(
            db.scalars(
                select(ScholarshipDocument.kind).where(
                    ScholarshipDocument.application_id == approved.id,
                    ScholarshipDocument.status == "validado",
                )
            )
        )

        assert {
            d["id"]
            for d in DOCUMENTOS
            if d["required"]
        } <= validated
