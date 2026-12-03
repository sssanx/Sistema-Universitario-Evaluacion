import os

from .groq_service import analizar_con_groq
from .ollama_service import analizar_con_ollama


def obtener_proveedor_ia():
    """Obtiene el proveedor configurado."""

    proveedor = os.getenv(
        "AI_PROVIDER", "ollama"
    ).strip().lower()

    if proveedor not in {"groq", "ollama"}:
        raise RuntimeError(
            f"Proveedor de IA no soportado: {proveedor}"
        )

    return proveedor


def permitir_procesamiento_externo():
    """Comprueba si se autorizó el procesamiento externo."""

    return (
        os.getenv("AI_ALLOW_EXTERNAL_EVALUATIONS", "false")
        .strip()
        .lower() == "true"
    )


def analizar_con_ia(
    texto,
    *,
    formato_json=False,
    datos_sinteticos=False,
):
    """Centraliza el procesamiento mediante Groq u Ollama."""

    if not isinstance(texto, str) or not texto.strip():
        raise ValueError(
            "El texto para analizar no puede estar vacío."
        )

    proveedor = obtener_proveedor_ia()

    if proveedor == "groq":

        if datos_sinteticos or permitir_procesamiento_externo():
            return analizar_con_groq(
                texto,
                formato_json=formato_json,
            )

    return analizar_con_ollama(
        texto,
        formato_json=formato_json,
    )