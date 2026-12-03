"""Pruebas de persistencia de análisis de evaluación docente."""

from datetime import timedelta

import pytest

from sqlalchemy import select, func

from app.core.database import SessionLocal, engine
from app.core.models import User, now

from app.modules.evaluacion_docente.models import (
    Questionnaire,
    Period,
    EvaluationAIAnalysis,
)

from app.modules.evaluacion_docente.analysis_storage_service import (
    generar_input_hash,
    obtener_configuracion_analisis,
    buscar_analisis_guardado,
    recuperar_resultado,
    guardar_analisis,
)


# ===== DATOS DE PRUEBA =====

@pytest.fixture
def contexto_analisis(password_hash):

    if engine.dialect.name != "postgresql":
        pytest.skip("Esta prueba requiere PostgreSQL.")

    with SessionLocal() as db:

        docente = User(
            email="docente-ia@test.local",
            name="Docente de prueba IA",
            role="docente",
            password=password_hash,
        )

        cuestionario = Questionnaire(
            title="Cuestionario de prueba IA",
            version=1,
            definition='{"options": [], "questions": []}',
        )

        db.add_all([docente, cuestionario])
        db.flush()

        periodo = Period(
            title="Periodo de prueba IA",
            questionnaire_id=cuestionario.id,
            start_date=now() - timedelta(days=10),
            end_date=now() - timedelta(days=1),
            status="publicado",
            minimum_responses=2,
        )

        db.add(periodo)
        db.flush()

        contexto = {
            "period_id": periodo.id,
            "teacher_id": docente.id,
            "provider": "groq",
            "model": "openai/gpt-oss-120b",
            "analysis_version": "structured-v1",
            "input_hash": generar_input_hash({
                "comentarios": [
                    "Explica claramente.",
                    "Necesitamos mas ejercicios.",
                ],
                "promedio": 4.5,
            }),
        }

        db.commit()

    return contexto


def resultado_prueba(teacher_id):

    return {
        "teacher_id": teacher_id,
        "analisis": "Resultado de prueba.",
        "resumen_ejecutivo": "Resumen de prueba.",
        "comentarios_representativos": [
            "Explica claramente.",
            "Necesitamos mas ejercicios.",
        ],
        "total_comentarios_analizados": 2,
        "respuestas_validas": 2,
        "analisis_completo": True,
    }


# ===== HUELLA DIGITAL =====

def test_analysis_hash_is_deterministic():

    datos1 = {
        "comentarios": ["Explica claramente."],
        "promedio": 4.5,
    }

    datos2 = {
        "promedio": 4.5,
        "comentarios": ["Explica claramente."],
    }

    assert generar_input_hash(datos1) == generar_input_hash(datos2)
    assert len(generar_input_hash(datos1)) == 64


def test_analysis_hash_detects_changes():

    original = {
        "comentarios": ["Explica claramente."],
        "promedio": 4.5,
    }

    modificado = {
        "comentarios": ["Necesitamos mas ejercicios."],
        "promedio": 4.5,
    }

    assert generar_input_hash(original) != generar_input_hash(modificado)


# ===== CONFIGURACIÓN Y PRIVACIDAD =====

def test_analysis_external_processing_disabled(monkeypatch):

    monkeypatch.setenv("AI_PROVIDER", "groq")
    monkeypatch.setenv("AI_ALLOW_EXTERNAL_EVALUATIONS", "false")
    monkeypatch.setenv("OLLAMA_MODEL", "qwen2.5:1.5b")

    configuracion = obtener_configuracion_analisis()

    assert configuracion["provider"] == "ollama"
    assert configuracion["model"] == "qwen2.5:1.5b"


def test_analysis_external_processing_enabled(monkeypatch):

    monkeypatch.setenv("AI_PROVIDER", "groq")
    monkeypatch.setenv("AI_ALLOW_EXTERNAL_EVALUATIONS", "true")
    monkeypatch.setenv("GROQ_MODEL", "openai/gpt-oss-120b")

    configuracion = obtener_configuracion_analisis()

    assert configuracion["provider"] == "groq"
    assert configuracion["model"] == "openai/gpt-oss-120b"


# ===== ALMACENAMIENTO Y RECUPERACIÓN =====

def test_analysis_storage_saves_and_recovers(contexto_analisis):

    resultado = resultado_prueba(
        contexto_analisis["teacher_id"]
    )

    with SessionLocal() as db:

        identificador = guardar_analisis(
            db,
            **contexto_analisis,
            resultado=resultado,
            comment_count=2,
        )

        db.commit()

    with SessionLocal() as db:

        registro = buscar_analisis_guardado(
            db,
            **contexto_analisis,
        )

        assert registro is not None
        assert registro.id == identificador
        assert recuperar_resultado(registro) == resultado


# ===== PROTECCIÓN CONTRA DUPLICIDADES =====

def test_analysis_storage_prevents_duplicates(contexto_analisis):

    resultado = resultado_prueba(
        contexto_analisis["teacher_id"]
    )

    with SessionLocal() as db:

        primer_id = guardar_analisis(
            db,
            **contexto_analisis,
            resultado=resultado,
            comment_count=2,
        )

        db.commit()

        resultado["resumen_ejecutivo"] = "Resumen actualizado."

        segundo_id = guardar_analisis(
            db,
            **contexto_analisis,
            resultado=resultado,
            comment_count=2,
        )

        db.commit()

        cantidad = db.scalar(
            select(func.count()).select_from(
                EvaluationAIAnalysis
            )
        )

        registro = buscar_analisis_guardado(
            db,
            **contexto_analisis,
        )

        assert primer_id == segundo_id
        assert cantidad == 1

        assert recuperar_resultado(registro)[
            "resumen_ejecutivo"
        ] == "Resumen actualizado."


# ===== INVALIDACIÓN DE ANÁLISIS =====

@pytest.mark.parametrize(
    "campo,valor",
    [
        ("input_hash", "a" * 64),
        ("provider", "ollama"),
        ("model", "otro-modelo"),
        ("analysis_version", "structured-v2"),
        ("teacher_id", "docente-inexistente"),
        ("period_id", -1),
    ],
)
def test_analysis_storage_does_not_reuse_stale_results(
    contexto_analisis,
    campo,
    valor,
):

    resultado = resultado_prueba(
        contexto_analisis["teacher_id"]
    )

    with SessionLocal() as db:

        guardar_analisis(
            db,
            **contexto_analisis,
            resultado=resultado,
            comment_count=2,
        )

        db.commit()

        nueva_configuracion = {
            **contexto_analisis,
            campo: valor,
        }

        registro = buscar_analisis_guardado(
            db,
            **nueva_configuracion,
        )

        assert registro is None


# ===== RECHAZAR RESULTADOS INVÁLIDOS =====

@pytest.mark.parametrize(
    "campo,valor",
    [
        ("analisis_completo", False),
        ("respuestas_validas", 1),
        ("total_comentarios_analizados", 3),
        ("teacher_id", "otro-docente"),
        ("analisis", None),
        ("resumen_ejecutivo", None),
    ],
)
def test_analysis_storage_rejects_invalid_results(
    contexto_analisis,
    campo,
    valor,
):

    resultado = resultado_prueba(
        contexto_analisis["teacher_id"]
    )

    resultado[campo] = valor

    with SessionLocal() as db:

        with pytest.raises(ValueError):

            guardar_analisis(
                db,
                **contexto_analisis,
                resultado=resultado,
                comment_count=2,
            )

        cantidad = db.scalar(
            select(func.count()).select_from(
                EvaluationAIAnalysis
            )
        )

        assert cantidad == 0