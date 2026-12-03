"""Persistencia y recuperación de análisis de evaluación docente."""

import hashlib
import json
import os

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ...core.models import now

from .models import EvaluationAIAnalysis

from .ai_service import (
    obtener_proveedor_ia,
    permitir_procesamiento_externo,
)


# ===== CONFIGURACIÓN =====

ANALYSIS_VERSION = "structured-v1"


# ===== IDENTIFICACIÓN DEL PROVEEDOR =====

def obtener_configuracion_analisis():
    """Identifica el proveedor efectivo y el modelo utilizado."""

    proveedor = obtener_proveedor_ia()

    if proveedor == "groq" and not permitir_procesamiento_externo():
        proveedor = "ollama"

    if proveedor == "groq":

        modelo = os.getenv(
            "GROQ_MODEL",
            "openai/gpt-oss-120b",
        ).strip()

    else:

        modelo = os.getenv(
            "OLLAMA_MODEL",
            "qwen2.5:1.5b",
        ).strip()

    if not modelo:
        raise ValueError("El modelo de IA no está configurado.")

    return {
        "provider": proveedor,
        "model": modelo,
        "analysis_version": ANALYSIS_VERSION,
    }


# ===== HUELLA DIGITAL DEL ANÁLISIS =====

def generar_input_hash(datos):
    """Genera una huella determinista de los datos analizados."""

    contenido = json.dumps(
        datos,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )

    return hashlib.sha256(
        contenido.encode("utf-8")
    ).hexdigest()


# ===== BUSCAR ANÁLISIS GUARDADO =====

def buscar_analisis_guardado(
    db: Session,
    *,
    period_id: int,
    teacher_id: str,
    provider: str,
    model: str,
    analysis_version: str,
    input_hash: str,
):
    """Recupera un análisis que coincide con los datos vigentes."""

    consulta = select(EvaluationAIAnalysis).where(
        EvaluationAIAnalysis.period_id == period_id,
        EvaluationAIAnalysis.teacher_id == teacher_id,
        EvaluationAIAnalysis.provider == provider,
        EvaluationAIAnalysis.model == model,
        EvaluationAIAnalysis.analysis_version == analysis_version,
        EvaluationAIAnalysis.input_hash == input_hash,
    )

    return db.scalar(consulta)


# ===== RECUPERAR RESULTADO =====

def recuperar_resultado(registro):
    """Interpreta y comprueba el resultado JSON almacenado."""

    if registro is None:
        return None

    try:

        resultado = json.loads(registro.result)

    except (json.JSONDecodeError, TypeError):

        return None

    if not isinstance(resultado, dict):
        return None

    if resultado.get("analisis_completo") is not True:
        return None

    if resultado.get("teacher_id") != registro.teacher_id:
        return None

    if (
        resultado.get("total_comentarios_analizados")
        != registro.comment_count
    ):
        return None

    if resultado.get("respuestas_validas") != registro.comment_count:
        return None

    if not isinstance(resultado.get("analisis"), str):
        return None

    if not isinstance(resultado.get("resumen_ejecutivo"), str):
        return None

    return resultado


# ===== GUARDAR O ACTUALIZAR ANÁLISIS =====

def guardar_analisis(
    db: Session,
    *,
    period_id: int,
    teacher_id: str,
    provider: str,
    model: str,
    analysis_version: str,
    input_hash: str,
    resultado: dict,
    comment_count: int,
):
    """Guarda un análisis completo sin crear registros duplicados."""

    if not isinstance(resultado, dict):
        raise ValueError("El resultado debe ser un objeto.")

    if type(comment_count) is not int or comment_count < 0:
        raise ValueError("Cantidad de comentarios inválida.")

    if resultado.get("analisis_completo") is not True:
        raise ValueError(
            "No se pueden almacenar análisis incompletos."
        )

    if resultado.get("teacher_id") != teacher_id:
        raise ValueError(
            "El resultado pertenece a otro docente."
        )

    if resultado.get("total_comentarios_analizados") != comment_count:
        raise ValueError(
            "La cantidad de comentarios no coincide."
        )

    if resultado.get("respuestas_validas") != comment_count:
        raise ValueError(
            "No se interpretaron todos los comentarios."
        )

    if not isinstance(resultado.get("analisis"), str):
        raise ValueError("El análisis no contiene texto válido.")

    if not isinstance(resultado.get("resumen_ejecutivo"), str):
        raise ValueError("El resumen ejecutivo no es válido.")

    contenido = json.dumps(
        resultado,
        ensure_ascii=False,
        allow_nan=False,
    )

    fecha = now()

    sentencia = insert(EvaluationAIAnalysis).values(
        period_id=period_id,
        teacher_id=teacher_id,
        provider=provider,
        model=model,
        analysis_version=analysis_version,
        input_hash=input_hash,
        result=contenido,
        comment_count=comment_count,
        created_at=fecha,
        updated_at=fecha,
    )

    # PostgreSQL resuelve conflictos de unicidad de forma atómica.
    sentencia = sentencia.on_conflict_do_update(
        constraint="unique_evaluation_ai_analysis",
        set_={
            "result": contenido,
            "comment_count": comment_count,
            "updated_at": fecha,
        },
    ).returning(EvaluationAIAnalysis.id)

    identificador = db.execute(sentencia).scalar_one()

    db.flush()

    # El router será responsable de confirmar la transacción.
    return identificador