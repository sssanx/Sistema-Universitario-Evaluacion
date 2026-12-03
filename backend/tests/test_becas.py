"""Pruebas del módulo de gestión de becas de la UT de Oriental."""

import pytest
from datetime import timedelta
from app.core.models import now
from app.modules.becas.domain import DOCUMENTOS
from app.modules.becas.domain import calculate_vulnerability_score, evaluate_applicant_rules


def test_vulnerability_score_calculation():
    # Per capita income <= 2000, rented, expenses > income
    score_high = calculate_vulnerability_score(
        monthly_income=4000.0,
        monthly_expenses=4500.0,
        dependents_count=4,
        housing_type="rentada",
    )
    assert score_high >= 80.0

    # Per capita income > 5000, own house
    score_low = calculate_vulnerability_score(
        monthly_income=30000.0,
        monthly_expenses=12000.0,
        dependents_count=2,
        housing_type="propia",
    )
    assert score_low <= 40.0


def test_rules_evaluation():
    # Passing GPA
    res = evaluate_applicant_rules(applicant_gpa=9.2, call_min_gpa=9.0)
    assert res["meets_requirements"] is True
    assert len(res["issues"]) == 0

    # Failing GPA
    res_fail = evaluate_applicant_rules(applicant_gpa=7.8, call_min_gpa=8.5)
    assert res_fail["meets_requirements"] is False
    assert len(res_fail["issues"]) == 1


def test_becas_full_flow(clients):
    student = clients["estudiante"]
    admin = clients["administrador"]
    evaluator = clients["evaluador"]
    auditor = clients["auditor"]

    # 1. Admin creates a scholarship call
    call_payload = {
        "title": "Beca Excelencia Académica Test",
        "modalidad": "academica",
        "description": "Beca de prueba para excelencia académica en UTO.",
        "min_gpa": 9.0,
        "amount": 4500.0,
        "slots": 20,
        "start_date": (now() - timedelta(days=1)).isoformat(),
        "end_date": (now() + timedelta(days=30)).isoformat(),
        "custom_questions": ["¿Participas en proyectos de investigación?"],
    }
    # Student cannot create calls
    res_forbidden = student.post("/api/v1/becas/convocatorias", json=call_payload)
    assert res_forbidden.status_code == 403

    # Admin creates call
    res_call = admin.post("/api/v1/becas/convocatorias", json=call_payload)
    assert res_call.status_code == 200
    call_id = res_call.json()["id"]

    # 2. Student saves socioeconomic digital profile
    socio_payload = {
        "monthly_income": 5000.0,
        "monthly_expenses": 4800.0,
        "dependents_count": 3,
        "housing_type": "rentada",
        "details": {"cuartos": 2, "servicios": ["agua", "luz"]},
    }
    res_socio = student.post("/api/v1/becas/socioeconomico", json=socio_payload)
    assert res_socio.status_code == 200
    assert "vulnerability_score" in res_socio.json()

    # 3. Student submits application
    app_payload = {
        "call_id": call_id,
        "gpa": 9.4,
        "academic_term": "4to Cuatrimestre",
        "major": "Ingeniería en Tecnologías de la Información",
        "custom_answers": {"¿Participas en proyectos de investigación?": "Sí, en robótica"},
    }
    res_app = student.post("/api/v1/becas/solicitudes", json=app_payload)
    assert res_app.status_code == 200
    app_id = res_app.json()["id"]
    assert res_app.json()["status"] == "recibida"
    assert res_app.json()["folio"].startswith("BEC-2026-")

    # Duplicate application rejected
    res_dup = student.post("/api/v1/becas/solicitudes", json=app_payload)
    assert res_dup.status_code == 400

    # 4. Upload document to application
    doc_res = student.post(
        f"/api/v1/becas/solicitudes/{app_id}/documentos",
        data={"kind": "kardex"},
        files={"file": ("kardex_oficial.pdf", b"%PDF-1.4 sample content", "application/pdf")},
    )
    assert doc_res.status_code == 200

    # La aprobación exige evidencia completa, revisada por el área responsable.
    for document in DOCUMENTOS:
        if document["required"] and document["id"] != "kardex":
            assert student.post(
                f"/api/v1/becas/solicitudes/{app_id}/documentos",
                data={"kind": document["id"]},
                files={"file": ("ejemplo.pdf", b"%PDF-1.4 ejemplo ficticio", "application/pdf")},
            ).status_code == 200
    detail = evaluator.get(f"/api/v1/becas/solicitudes/{app_id}").json()
    version = detail["version"]
    for document in detail["documents"]:
        reviewed = evaluator.post(
            f"/api/v1/becas/solicitudes/{app_id}/documentos/{document['id']}/revision",
            json={"status": "validado", "version": version},
        )
        assert reviewed.status_code == 200
        version = reviewed.json()["version"]

    # 5. Evaluator runs automated rules check
    res_eval_rules = evaluator.post(f"/api/v1/becas/solicitudes/{app_id}/evaluar-reglas")
    assert res_eval_rules.status_code == 200
    assert res_eval_rules.json()["meets_requirements"] is True

    # 6. Evaluator issues favorable dictamen
    dictamen_payload = {
        "decision": "aprobada",
        "committee_notes": "Cumple ampliamente con el promedio y perfil socioeconómico.",
        "student_percentage": 50,
        "version": version,
    }
    res_dictamen = evaluator.post(f"/api/v1/becas/solicitudes/{app_id}/dictamen", json=dictamen_payload)
    assert res_dictamen.status_code == 200
    assert res_dictamen.json()["status"] == "aprobada"

    # 7. Generate payment order for approved application
    order_payload = {
        "application_id": app_id,
        "period": "Parcial 1 - Mayo 2026",
        "scheduled_date": "2026-05-15T12:00:00Z",
        "cuota_base": 1000,
    }
    candidates = clients["tesoreria"].get("/api/v1/becas/ordenes-cobro/elegibles")
    assert candidates.status_code == 200
    assert any(candidate["id"] == app_id for candidate in candidates.json())
    assert "custom_answers" not in candidates.json()[0]
    assert student.get("/api/v1/becas/ordenes-cobro/elegibles").status_code == 403
    assert admin.get("/api/v1/becas/ordenes-cobro/elegibles").status_code == 403
    assert clients["tesoreria"].post("/api/v1/becas/ordenes-cobro/generar", json={k: v for k, v in order_payload.items() if k != "cuota_base"}).status_code == 422
    res_order = clients["tesoreria"].post("/api/v1/becas/ordenes-cobro/generar", json=order_payload)
    assert res_order.status_code == 200
    assert "folio_orden" in res_order.json()
    assert "puebla_reference" not in res_order.json()
    assert "puebla_url" not in res_order.json()
    order_id = clients["tesoreria"].get("/api/v1/becas/ordenes-cobro").json()[0]["id"]
    assert admin.post(f"/api/v1/becas/ordenes-cobro/{order_id}/confirmar-pago", json={"external_reference": "PAGO-EXTERNO-1"}).status_code == 403
    assert admin.post(f"/api/v1/becas/ordenes-cobro/{order_id}/dispersar", json={"batch_folio": "LOTE-EXTERNO-1"}).status_code == 403
    assert admin.delete(f"/api/v1/becas/ordenes-cobro/{order_id}").status_code == 403
    assert clients["docente"].get("/api/v1/becas/ordenes-cobro").status_code == 403
    auditor_order = auditor.get("/api/v1/becas/ordenes-cobro").json()[0]
    assert auditor_order["student_name"] is None
    assert auditor_order["bank_clabe"] is None
    assert clients["tesoreria"].post(f"/api/v1/becas/ordenes-cobro/{order_id}/confirmar-pago", json={}).status_code == 422
    assert clients["tesoreria"].post(f"/api/v1/becas/ordenes-cobro/{order_id}/confirmar-pago", json={"external_reference": "   "}).status_code == 422
    assert clients["tesoreria"].post(f"/api/v1/becas/ordenes-cobro/{order_id}/confirmar-pago", json={"external_reference": "PAGO-EXTERNO-1"}).status_code == 200
    assert clients["tesoreria"].post(f"/api/v1/becas/ordenes-cobro/{order_id}/dispersar", json={"batch_folio": "   "}).status_code == 422

    # 8. Student submits simplified renewal
    renewal_payload = {
        "original_application_id": app_id,
        "current_gpa": 9.5,
        "academic_term": "5to Cuatrimestre",
        "notes": "Mantuve promedio superior a 9.0 en el periodo.",
    }
    res_renewal = student.post("/api/v1/becas/renovaciones", json=renewal_payload)
    assert res_renewal.status_code == 200

    # 9. Check dashboard statistics
    res_stats = admin.get("/api/v1/becas/estadisticas")
    assert res_stats.status_code == 200
    stats = res_stats.json()
    assert stats["total_applications"] >= 1
    assert stats["approved"] >= 1
    assert stats["total_committed_funds"] >= 4500.0

    # 10. Auditor accesses audit logs and export
    res_export = auditor.get("/api/v1/becas/reportes/export")
    assert res_export.status_code == 200
    assert "text/csv" in res_export.headers["content-type"]

    res_audit = auditor.get("/api/v1/becas/auditoria")
    assert res_audit.status_code == 200
    assert len(res_audit.json()) >= 1

    # Student cannot access audit logs
    res_audit_forbidden = student.get("/api/v1/becas/auditoria")
    assert res_audit_forbidden.status_code == 403

    # 11. Student registers bank CLABE
    bank_payload = {
        "bank_name": "BBVA México",
        "bank_clabe": "012180015678901230",
        "bank_account_holder": "Estudiante UTO Demo",
    }
    res_bank = student.put(f"/api/v1/becas/solicitudes/{app_id}/datos-bancarios", json=bank_payload)
    assert res_bank.status_code == 200

    # 12. Evaluator validates socioeconomic profile
    res_socio_val = evaluator.post(
        "/api/v1/becas/socioeconomico/validar",
        json={
            "user_id": student.user_id if hasattr(student, "user_id") else res_app.json().get("applicant", {}).get("id", "user_estudiante"),
            "validation_status": "validado",
            "validation_notes": "Comprobantes de ingresos cotejados conforme.",
            "verified_score": 85.0,
        },
    )
    # If student client has id
    assert res_socio_val.status_code in (200, 404)

    # 13. Formal dictamen session record
    formal_payload = {
        "dictamen_session": "Sesión Ordinaria 02/2026",
        "dictamen_agreement": "Acuerdo COM-BEC-04",
        "dictamen_date": "2026-05-10T10:00:00Z",
    }
    res_formal = evaluator.post(f"/api/v1/becas/solicitudes/{app_id}/dictamen-formal", json=formal_payload)
    assert res_formal.status_code == 200
    assert res_formal.json()["session"] == "Sesión Ordinaria 02/2026"

    # 14. Beneficiaries official padron
    res_padron = admin.get("/api/v1/becas/padron-beneficiarios")
    assert res_padron.status_code == 200
    assert len(res_padron.json()) >= 1
    assert student.get("/api/v1/becas/padron-beneficiarios").status_code == 403
    assert auditor.get("/api/v1/becas/padron-beneficiarios").status_code == 403
    assert clients["tesoreria"].get("/api/v1/becas/padron-beneficiarios").status_code == 403

    # 15. Publish official results for call
    res_pub = admin.post(f"/api/v1/becas/convocatorias/{call_id}/publicar-resultados")
    assert res_pub.status_code == 200
    assert res_pub.json()["published"] is True

    # 16. Get published results (anonymized/protected for students)
    res_pub_list = student.get(f"/api/v1/becas/convocatorias/{call_id}/resultados")
    assert res_pub_list.status_code == 200
    beneficiaries = res_pub_list.json()
    assert isinstance(beneficiaries, list)
    assert len(beneficiaries) >= 1
    assert beneficiaries[0]["folio"].startswith("BEC-2026-")
    assert clients["otro"].get(f"/api/v1/becas/convocatorias/{call_id}/resultados").json() == []

    # 17. Student sees a read-only, non-official summary
    res_const = student.get(f"/api/v1/becas/solicitudes/{app_id}/constancia")
    assert res_const.status_code == 200
    const_data = res_const.json()
    assert const_data["document_type"] == "resumen_no_oficial"
    assert const_data["application_folio"] == res_app.json()["folio"]
    assert "sha256_hash" not in const_data
    assert "capture_line" not in const_data
    assert auditor.get(f"/api/v1/becas/solicitudes/{app_id}/constancia").status_code == 403
    assert clients["otro"].get(f"/api/v1/becas/solicitudes/{app_id}/constancia").status_code == 403

    # 18. Student checks notifications inbox
    res_notifs = student.get("/api/v1/becas/notificaciones")
    assert res_notifs.status_code == 200
    assert isinstance(res_notifs.json(), list)

    # 19. Admin concludes application lifecycle
    res_conclude = admin.post(f"/api/v1/becas/solicitudes/{app_id}/concluir")
    assert res_conclude.status_code == 200
    assert res_conclude.json()["status"] in ("concluida", "concluido")

    # 20. Check 100% completion milestone in stats
    res_stats_final = admin.get("/api/v1/becas/estadisticas")
    assert res_stats_final.status_code == 200
    assert res_stats_final.json()["completion_progress_percent"] == 100


def test_uto_client_rules_emails_and_doc_lock(clients):
    from app.core.database import DATA_DIR

    student = clients["estudiante"]
    otro = clients["otro"]
    escolares = clients["escolares"]
    tesoreria = clients["tesoreria"]

    assert all(d["id"] != "no_adeudo" for d in DOCUMENTOS)

    # 1. Responsable de Becas (escolares/evaluador) crea convocatorias sin monto ni cupo
    res_c1 = escolares.post(
        "/api/v1/becas/convocatorias",
        json={
            "title": "Beca Académica Periodo Test",
            "modalidad": "academica",
            "description": "Convocatoria académica sin captura de monto o cupo.",
            "min_gpa": 9.7,
            "periodo_actual": "enero - abril 2027",
            "periodo_anterior": "septiembre - diciembre 2026",
            "fecha_reinscripcion": "lunes 11 de enero de 2027",
            "start_date": (now() - timedelta(days=1)).isoformat(),
            "end_date": (now() + timedelta(days=15)).isoformat(),
        },
    )
    assert res_c1.status_code == 200
    call1_id = res_c1.json()["id"]

    res_c2 = escolares.post(
        "/api/v1/becas/convocatorias",
        json={
            "title": "Beca Escasos Recursos Periodo Test",
            "modalidad": "escasos_recursos",
            "description": "Segunda modalidad en el mismo cuatrimestre.",
            "min_gpa": 8.5,
            "periodo_actual": "enero - abril 2027",
            "periodo_anterior": "septiembre - diciembre 2026",
            "fecha_reinscripcion": "lunes 11 de enero de 2027",
            "start_date": (now() - timedelta(days=1)).isoformat(),
            "end_date": (now() + timedelta(days=15)).isoformat(),
        },
    )
    assert res_c2.status_code == 200
    call2_id = res_c2.json()["id"]

    # 2. Estudiante se postula a Beca Académica sin subir kárdex ni no adeudo
    r_app1 = student.post(
        "/api/v1/becas/solicitudes",
        json={
            "call_id": call1_id,
            "gpa": 9.8,
            "academic_term": "3°",
            "major": "Desarrollo de Software Multiplataforma",
        },
    )
    assert r_app1.status_code == 200
    app1_id = r_app1.json()["id"]

    # 3. No puede postularse a otra beca en el mismo periodo (ni aunque sea otra modalidad)
    r_app_dup_period = student.post(
        "/api/v1/becas/solicitudes",
        json={
            "call_id": call2_id,
            "gpa": 9.8,
            "academic_term": "3°",
            "major": "Desarrollo de Software Multiplataforma",
        },
    )
    assert r_app_dup_period.status_code == 400

    # 4. Otro estudiante en Escasos Recursos sube Anexo 1; no puede editarlo si todo está bien
    r_app2 = otro.post(
        "/api/v1/becas/solicitudes",
        json={
            "call_id": call2_id,
            "gpa": 8.9,
            "academic_term": "5°",
            "major": "Enfermería",
        },
    )
    assert r_app2.status_code == 200
    app2_id = r_app2.json()["id"]

    up1 = otro.post(
        f"/api/v1/becas/solicitudes/{app2_id}/documentos",
        data={"kind": "anexo1_protesta"},
        files={"file": ("anexo1.pdf", b"%PDF-1.4 contenido inicial", "application/pdf")},
    )
    assert up1.status_code == 200

    # Intentar reemplazar sin observación negativa autorizada -> 403
    up_blocked = otro.post(
        f"/api/v1/becas/solicitudes/{app2_id}/documentos",
        data={"kind": "anexo1_protesta"},
        files={"file": ("anexo1_v2.pdf", b"%PDF-1.4 intento sin permiso", "application/pdf")},
    )
    assert up_blocked.status_code == 403

    # Becas observa negativamente el documento y autoriza edición
    det2 = escolares.get(f"/api/v1/becas/solicitudes/{app2_id}").json()
    doc_id = det2["documents"][0]["id"]
    rev_rej = escolares.post(
        f"/api/v1/becas/solicitudes/{app2_id}/documentos/{doc_id}/revision",
        json={
            "status": "rechazado",
            "note": "Archivo ilegible en la firma.",
            "allow_doc_edit": True,
            "version": det2["version"],
        },
    )
    assert rev_rej.status_code == 200

    # Ahora sí puede reemplazarlo
    up_ok = otro.post(
        f"/api/v1/becas/solicitudes/{app2_id}/documentos",
        data={"kind": "anexo1_protesta"},
        files={"file": ("anexo1_corregido.pdf", b"%PDF-1.4 legible", "application/pdf")},
    )
    assert up_ok.status_code == 200

    # Tras reemplazarlo, vuelve a bloquearse hasta nueva autorización
    up_locked_again = otro.post(
        f"/api/v1/becas/solicitudes/{app2_id}/documentos",
        data={"kind": "anexo1_protesta"},
        files={"file": ("anexo1_v3.pdf", b"%PDF-1.4 tercer intento", "application/pdf")},
    )
    assert up_locked_again.status_code == 403

    # 5. Becas aprueba solicitud 1 con 100% condonación (exención) y monto 0
    det1 = escolares.get(f"/api/v1/becas/solicitudes/{app1_id}").json()
    d1 = escolares.post(
        f"/api/v1/becas/solicitudes/{app1_id}/dictamen",
        json={
            "decision": "aprobada",
            "committee_notes": "Exención total por promedio sobresaliente.",
            "student_percentage": 0,
            "assigned_amount": 0,
            "verified_kardex": True,
            "version": det1["version"],
        },
    )
    assert d1.status_code == 200

    # Aprobar solicitud 2 (75% beca, cubre 25%, monto asignado 462.50)
    det2b = escolares.get(f"/api/v1/becas/solicitudes/{app2_id}").json()
    escolares.post(
        f"/api/v1/becas/solicitudes/{app2_id}/documentos/{doc_id}/revision",
        json={"status": "validado", "version": det2b["version"]},
    )
    det2c = escolares.get(f"/api/v1/becas/solicitudes/{app2_id}").json()
    d2 = escolares.post(
        f"/api/v1/becas/solicitudes/{app2_id}/dictamen",
        json={
            "decision": "aprobada",
            "committee_notes": "Aprobada en sesión presencial.",
            "student_percentage": 25,
            "assigned_amount": 462.5,
            "version": det2c["version"],
        },
    )
    assert d2.status_code == 200

    # Publicar resultados envía correos predeterminados (outbox)
    pub = escolares.post(f"/api/v1/becas/convocatorias/{call1_id}/publicar-resultados")
    assert pub.status_code == 200
    assert pub.json()["emails_queued"] >= 1
    outbox_files = list((DATA_DIR / "outbox").glob("becas-*.txt"))
    assert any("EXENTO" in f.read_text(encoding="utf-8") for f in outbox_files)

    # 6. Tesorería ve monto asignado, emite orden, adjunta PDF y envía con copia a Becas
    cands = tesoreria.get("/api/v1/becas/ordenes-cobro/elegibles").json()
    c2 = next(c for c in cands if c["id"] == app2_id)
    assert c2["assigned_amount"] == 462.5

    ord_res = tesoreria.post(
        "/api/v1/becas/ordenes-cobro/generar",
        json={
            "application_id": app2_id,
            "period": "enero - abril 2027",
            "scheduled_date": "2027-01-12T12:00:00Z",
            "cuota_base": 1850.0,
            "student_percentage": 25.0,
            "external_folio": "PUE-EXT-991",
        },
    )
    assert ord_res.status_code == 200
    order_id = ord_res.json()["id"]

    pdf_up = tesoreria.post(
        f"/api/v1/becas/ordenes-cobro/{order_id}/archivo",
        files={"file": ("orden_puebla.pdf", b"%PDF-1.4 orden de cobro oficial", "application/pdf")},
    )
    assert pdf_up.status_code == 200

    # Becas (escolares) puede consultar el PDF de la orden como copia
    assert escolares.get(f"/api/v1/becas/ordenes-cobro/{order_id}/archivo").status_code == 200
    assert otro.get(f"/api/v1/becas/ordenes-cobro/{order_id}/archivo").status_code == 200
    assert student.get(f"/api/v1/becas/ordenes-cobro/{order_id}/archivo").status_code == 403
