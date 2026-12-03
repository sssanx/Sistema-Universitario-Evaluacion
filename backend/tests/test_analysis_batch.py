# ruff: noqa: F811
"""Procesamiento masivo: plan, permisos, recuperación y fallos aislados."""
from urllib.parse import parse_qs, urlsplit

from sqlalchemy import select

from app.core.database import SessionLocal
from app.core.models import User
from app.modules.evaluacion_docente.models import Assignment, Submission, EvaluationAIAnalysis, Period
from test_analysis_cache import publicado  # noqa: F401, F811 - fixture compartida


def datos_lote(publicado):
    admin, url, llamadas, ids, modulo = publicado
    params = parse_qs(urlsplit(url).query)
    periodo = int(params['period_id'][0])
    docente = params['teacher_id'][0]
    base = f'/api/v1/evaluacion-docente/analisis-ia/lote?period_id={periodo}'
    return admin, base, periodo, docente, llamadas, ids, modulo


def agregar_docente(periodo, ids, password_hash, nombre, cantidad):
    # Datos ficticios de una base desechable; simula un periodo ya publicado.
    with SessionLocal() as db:
        docente = User(email=f'{nombre}@test.local', name=nombre, role='docente', password=password_hash)
        db.add(docente)
        db.flush()
        teacher_id = docente.id
        for original in ids[:cantidad]:
            asignacion = db.get(Assignment, original)
            nueva = Assignment(period_id=periodo, student_id=asignacion.student_id,
                               teacher_id=teacher_id, subject=asignacion.subject, group_name=asignacion.group_name)
            db.add(nueva)
            db.flush()
            db.add(Submission(assignment_id=nueva.id, answers='{"q1":3,"q2":2,"q3":3}',
                              comment='Explica claramente.', public_comment='Explica claramente.', comment_reviewed=True))
        db.commit()
    return teacher_id


def test_batch_plan_and_reuse(publicado, password_hash):
    admin, base, periodo, docente, llamadas, ids, _ = datos_lote(publicado)
    segundo = agregar_docente(periodo, ids, password_hash, 'segundo', 2)
    insuficiente = agregar_docente(periodo, ids, password_hash, 'insuficiente', 1)
    r = admin.get(base)
    assert r.status_code == 200, r.text
    estados = {d['teacher_id']: d['estado'] for d in r.json()['docentes']}
    assert estados == {docente: 'pendiente', segundo: 'pendiente', insuficiente: 'no_disponible'}
    assert not llamadas
    assert admin.post(base + f'&teacher_id={insuficiente}').status_code == 409
    assert not llamadas
    for teacher in (docente, segundo):
        r = admin.post(base + f'&teacher_id={teacher}')
        assert r.status_code == 200, r.text
        assert r.json()['resultado']['guardado'] is True
    assert len(llamadas) == 2
    r = admin.get(base)
    assert r.status_code == 200, r.text
    estados = {d['teacher_id']: d['estado'] for d in r.json()['docentes']}
    assert estados == {docente: 'guardado', segundo: 'guardado', insuficiente: 'no_disponible'}
    assert admin.post(base + f'&teacher_id={docente}').status_code == 200
    assert len(llamadas) == 2
    with SessionLocal() as db:
        assert len(db.scalars(select(EvaluationAIAnalysis.id)).all()) == 2


def test_batch_admin_only(publicado, clients):
    _, base, _, docente, llamadas, _, _ = datos_lote(publicado)
    for role in ('docente', 'estudiante', 'escolares'):
        assert clients[role].get(base).status_code == 403
        assert clients[role].post(base + f'&teacher_id={docente}').status_code == 403
    assert not llamadas


def test_batch_requires_published_period(publicado):
    admin, base, periodo, docente, llamadas, _, _ = datos_lote(publicado)
    with SessionLocal() as db:
        db.get(Period, periodo).status = 'cerrado'
        db.commit()
    assert admin.get(base).status_code == 409
    assert admin.post(base + f'&teacher_id={docente}').status_code == 409
    assert not llamadas


def test_batch_requires_structured_engine(publicado, monkeypatch):
    admin, base, _, docente, llamadas, _, _ = datos_lote(publicado)
    monkeypatch.setenv('AI_COMMENT_ENGINE', 'legacy')
    assert admin.get(base).status_code == 409
    assert admin.post(base + f'&teacher_id={docente}').status_code == 409
    assert not llamadas


def test_batch_failure_does_not_erase_completed(publicado, password_hash, monkeypatch):
    admin, base, periodo, docente, llamadas, ids, modulo = datos_lote(publicado)
    segundo = agregar_docente(periodo, ids, password_hash, 'segundo', 2)
    assert admin.post(base + f'&teacher_id={docente}').status_code == 200
    original = modulo.analizar_comentarios
    def fallar(*args, **kwargs):
        raise RuntimeError('Fallo ficticio del proveedor')
    monkeypatch.setattr(modulo, 'analizar_comentarios', fallar)
    assert admin.post(base + f'&teacher_id={segundo}').status_code == 503
    r = admin.get(base)
    assert r.status_code == 200, r.text
    estados = {d['teacher_id']: d['estado'] for d in r.json()['docentes']}
    assert estados == {docente: 'guardado', segundo: 'pendiente'}
    monkeypatch.setattr(modulo, 'analizar_comentarios', original)
    assert admin.post(base + f'&teacher_id={segundo}').status_code == 200
    assert len(llamadas) == 2
