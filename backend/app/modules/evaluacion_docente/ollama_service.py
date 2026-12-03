"""Servicio local de inteligencia artificial mediante Ollama."""

import json
import os

from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError


OLLAMA_URL = "http://127.0.0.1:11434/api/generate"


def analizar_con_ollama(
    texto,
    *,
    formato_json=False,
):
    """Procesa instrucciones mediante el modelo local."""

    modelo = os.getenv(
        "OLLAMA_MODEL",
        "qwen2.5:1.5b",
    ).strip()

    datos = {
        "model": modelo,
        "prompt": texto,
        "stream": False,
        "options": {
            "num_predict": 768 if formato_json else 260,
            "temperature": 0.1,
            "num_ctx": 2048,
        },
    }

    if formato_json:
        datos["format"] = "json"

    solicitud = Request(
        OLLAMA_URL,
        data=json.dumps(
            datos,
            ensure_ascii=False,
        ).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urlopen(
            solicitud,
            timeout=120,
        ) as respuesta:
            resultado = json.load(respuesta)

        if resultado.get("done_reason") == "length":
            raise RuntimeError(
                "La respuesta de Ollama quedó incompleta."
            )

        contenido = resultado["response"]

        if (
            not isinstance(contenido, str)
            or not contenido.strip()
        ):
            raise RuntimeError(
                "Ollama devolvió una respuesta vacía."
            )

        return contenido.strip()

    except (HTTPError, URLError, TimeoutError) as error:
        raise RuntimeError(
            "No se pudo conectar con Ollama. "
            "Comprueba que esté funcionando."
        ) from error

    except (KeyError, TypeError, ValueError) as error:
        raise RuntimeError(
            "Ollama devolvió una respuesta inesperada."
        ) from error