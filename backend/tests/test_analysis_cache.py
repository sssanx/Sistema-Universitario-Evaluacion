"""Regresiones de persistencia del endpoint de análisis docente."""
import importlib

import pytest
from sqlalchemy import select, func

from app.core.database import SessionLocal, engine
from app.modules.evaluacion_docente.models import EvaluationAIAnalysis, Submission
from test_integration_modules import EVD, setup_evaluation


@pytest.fixture
def publicado(clients, monkeypatch):
    if engine.dialect.name != "postgresql":
        pytest.skip("La persistencia requiere PostgreSQL.")
    monkeypatch.setenv("AI_COMMENT_ENGINE", "structured")
    monkeypatch.setenv("AI_PROVIDER", "groq")
    monkeypatch.setenv("AI_ALLOW_EXTERNAL_EVALUATIONS", "false")
    monkeypatch.setenv("OLLAMA_MODEL", "qwen2.5:1.5b")
    period, teacher, ids = setup_evaluation(clients)
    admin = clients["administrador"]
    for role, assignment in zip(("estudiante", "otro"), ids):
        response = clients[role].post(f"{EVD}/asignaciones/{assignment}/respuesta", json={
            "answers": {"q1": 3, "q2": 2, "q3": 3},
            "comment": "Explica claramente.",
        })
        assert response.status_code == 201, response.text
    response = admin.post(f"{EVD}/periodos/{period}/estado", json={"status": "cerrado", "version": 3})
    assert response.status_code == 200, response.text
    for item in admin.get(f"{EVD}/comentarios?period_id={period}").json():
        response = admin.post(f"{EVD}/comentarios/{item['id']}/revision", json={"public_comment": "Explica claramente."})
        assert response.status_code == 200, response.text
    response = admin.post(f"{EVD}/periodos/{period}/estado", json={"status": "publicado", "version": 4})
    assert response.status_code == 200, response.text
    modulo = importlib.import_module("app.modules.evaluacion_docente.router")
    llamadas = []

    def simular(comentarios, **kwargs):
        assert kwargs["datos_sinteticos"] is False
        llamadas.append(list(comentarios))
        return [{"fortalezas": [{"tema": "Claridad", "evidencia": "Explica claramente."}],
                 "mejoras": []} if "Explica claramente." in c else {"fortalezas": [], "mejoras": []}
                for c in comentarios]

    monkeypatch.setattr(modulo, "analizar_comentarios", simular)
    return admin, f"{EVD}/analisis-ia?period_id={period}&teacher_id={teacher}", llamadas, ids, modulo


def test_cache_reads_without_ai_and_reuses(publicado):
    admin, url, llamadas, _, _ = publicado
    r = admin.get(url)
    assert r.status_code == 200, r.text
    assert r.json()["resultados"] == []
    assert not llamadas
    r = admin.post(url)
    assert r.status_code == 200, r.text
    item = r.json()["resultados"][0]
    assert item["guardado"] is True and item["provider"] == "ollama"
    assert len(llamadas) == 1
    assert admin.get(url).json()["resultados"] == [item]
    assert admin.post(url).json()["resultados"] == [item]
    assert len(llamadas) == 1


def test_cache_regeneration_and_permissions(publicado, clients):
    admin, url, llamadas, _, _ = publicado
    assert admin.post(url).status_code == 200
    assert clients["estudiante"].get(url).status_code == 403
    assert clients["estudiante"].post(url).status_code == 403
    assert clients["docente"].get(url).status_code == 200
    assert clients["docente"].post(url + "&regenerar=true").status_code == 403
    assert len(llamadas) == 1
    assert admin.post(url + "&regenerar=true").status_code == 200
    assert len(llamadas) == 2
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(EvaluationAIAnalysis)) == 1


def test_cache_invalidates_changed_input(publicado):
    admin, url, llamadas, ids, _ = publicado
    assert admin.post(url).status_code == 200
    # Simula una modificación administrativa de datos en la BD desechable.
    with SessionLocal() as db:
        row = db.scalar(select(Submission).where(Submission.assignment_id == ids[0]))
        row.public_comment = "Explica claramente. Nuevo comentario revisado."
        db.commit()
    assert admin.get(url).json()["resultados"] == []
    assert len(llamadas) == 1
    assert admin.post(url).status_code == 200
    assert len(llamadas) == 2


def test_cache_failed_generation_not_saved(publicado, monkeypatch):
    admin, url, _, _, modulo = publicado
    def fallar(*args, **kwargs):
        raise RuntimeError("Fallo simulado")
    monkeypatch.setattr(modulo, "analizar_comentarios", fallar)
    assert admin.post(url).status_code == 503
    assert admin.get(url).json()["resultados"] == []
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(EvaluationAIAnalysis)) == 0
