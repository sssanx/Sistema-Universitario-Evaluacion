# ruff: noqa: F811
"""Concurrencia de análisis docente sobre PostgreSQL de pruebas, sin IA real."""
from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest
from sqlalchemy import select, func

from app.core.database import SessionLocal
from app.modules.evaluacion_docente.models import EvaluationAIAnalysis
from test_analysis_cache import publicado  # noqa: F401, F811 - fixture compartida


def cantidad_guardados():
    with SessionLocal() as db:
        return db.scalar(select(func.count()).select_from(EvaluationAIAnalysis))


@pytest.mark.parametrize("modo", ["individual", "lote"])
def test_concurrent_analysis_reuses_after_conflict(publicado, clients, monkeypatch, modo):
    admin, url, llamadas, _, modulo = publicado
    docente = clients["docente"]
    url_primera = url if modo == "individual" else url.replace("/analisis-ia?", "/analisis-ia/lote?")
    original = modulo.analizar_comentarios
    iniciado = Event()
    liberar = Event()

    def simular_lento(comentarios, **kwargs):
        resultado = original(comentarios, **kwargs)
        iniciado.set()
        if not liberar.wait(timeout=30):
            raise RuntimeError("Tiempo de espera de sincronización agotado")
        return resultado

    monkeypatch.setattr(modulo, "analizar_comentarios", simular_lento)
    with ThreadPoolExecutor(max_workers=2) as pool:
        primera = pool.submit(admin.post, url_primera)
        try:
            assert iniciado.wait(timeout=15), "La primera solicitud no llegó a la IA simulada"
            segunda = pool.submit(docente.post, url)
            conflicto = segunda.result(timeout=15)
            assert conflicto.status_code == 409, conflicto.text
            assert "generando" in conflicto.json()["detail"].lower()
            assert len(llamadas) == 1
            lectura = docente.get(url)
            assert lectura.status_code == 200, lectura.text
            assert lectura.json()["resultados"] == []
        finally:
            liberar.set()
        respuesta = primera.result(timeout=20)
    assert respuesta.status_code == 200, respuesta.text
    resultado = (respuesta.json()["resultados"][0] if modo == "individual"
                 else respuesta.json()["resultado"])
    assert resultado["guardado"] is True
    assert cantidad_guardados() == 1
    reintento = docente.post(url)
    assert reintento.status_code == 200, reintento.text
    assert reintento.json()["resultados"] == [resultado]
    assert len(llamadas) == 1
    assert cantidad_guardados() == 1


def test_failed_regeneration_preserves_cache_and_releases_lock(publicado, monkeypatch):
    admin, url, llamadas, _, modulo = publicado
    primera = admin.post(url)
    assert primera.status_code == 200, primera.text
    anterior = primera.json()["resultados"]
    original = modulo.analizar_comentarios

    def fallar(*args, **kwargs):
        raise RuntimeError("Fallo simulado durante regeneración")

    monkeypatch.setattr(modulo, "analizar_comentarios", fallar)
    fallo = admin.post(url + "&regenerar=true")
    assert fallo.status_code == 503, fallo.text
    assert admin.get(url).json()["resultados"] == anterior
    assert cantidad_guardados() == 1
    monkeypatch.setattr(modulo, "analizar_comentarios", original)
    reintento = admin.post(url + "&regenerar=true")
    assert reintento.status_code == 200, reintento.text
    assert reintento.json()["resultados"][0]["guardado"] is True
    assert len(llamadas) == 2
    assert cantidad_guardados() == 1
