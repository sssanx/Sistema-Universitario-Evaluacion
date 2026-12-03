"""Servicio de envío de correos predeterminados para el módulo de Becas UTO."""

import os
import secrets
import smtplib
from email.message import EmailMessage
from pathlib import Path
from ...core.database import DATA_DIR
from ...core.security import PRODUCTION


def send_becas_email(
    to_email: str,
    subject: str,
    body: str,
    cc_emails: list[str] | None = None,
    attachment_path: Path | None = None,
    attachment_name: str | None = None,
) -> None:
    """Envía correo institucional vía SMTP o escribe respaldo en outbox en desarrollo."""
    cc_list = [e for e in (cc_emails or []) if e and e != to_email]
    if not os.getenv("SMTP_HOST"):
        if PRODUCTION:
            raise RuntimeError("SMTP no configurado para el envío de correos institucionales.")
        outbox = DATA_DIR / "outbox"
        outbox.mkdir(exist_ok=True)
        cc_line = f"CC: {', '.join(cc_list)}\n" if cc_list else ""
        att_line = f"Adjunto: {attachment_name}\n" if attachment_name else ""
        (outbox / f"becas-{secrets.token_hex(10)}.txt").write_text(
            f"Para: {to_email}\n{cc_line}Asunto: {subject}\n{att_line}\n{body}\n",
            encoding="utf-8",
        )
        return

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = os.environ["SMTP_FROM"]
    message["To"] = to_email
    if cc_list:
        message["Cc"] = ", ".join(cc_list)
    message.set_content(body)

    if attachment_path and attachment_path.exists():
        data = attachment_path.read_bytes()
        message.add_attachment(
            data,
            maintype="application",
            subtype="pdf",
            filename=attachment_name or attachment_path.name,
        )

    with smtplib.SMTP(
        os.environ["SMTP_HOST"], int(os.getenv("SMTP_PORT", "587")), timeout=15
    ) as smtp:
        if os.getenv("SMTP_STARTTLS", "true") == "true":
            smtp.starttls()
        if os.getenv("SMTP_USER"):
            smtp.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
        smtp.send_message(message)


def build_approval_email(
    student_name: str,
    folio: str,
    modalidad_label: str,
    periodo_actual: str,
    fecha_reinscripcion: str,
    discount_percentage: float | None,
    student_percentage: float | None,
    assigned_amount: float | None,
) -> tuple[str, str]:
    """Construye el correo oficial predeterminado según porcentaje de condonación (50%-90% vs 100%)."""
    is_full = discount_percentage is not None and discount_percentage >= 99.9
    pct_txt = f"{discount_percentage:.0f}%" if discount_percentage is not None else "asignado"
    pagar_txt = (
        f"Porcentaje a cubrir por el estudiante: {student_percentage:.0f}%.\n"
        if student_percentage is not None
        else ""
    )
    monto_txt = (
        f"Monto asignado a pagar: ${assigned_amount:,.2f} MXN.\n"
        if assigned_amount is not None
        else ""
    )

    if is_full:
        subject = f"Resultado Beca Institucional (Condonación 100%) · Periodo {periodo_actual} · {folio}"
        body = (
            f"Estimada/o Beneficiaria/o ({student_name})\n"
            f"Beca Institucional ({modalidad_label})\n"
            f"Folio: {folio}\n"
            f"Periodo {periodo_actual}\n\n"
            "Presente\n\n"
            "En seguimiento al proceso de obtención de la Beca Institucional, se informa que, de acuerdo con el "
            f"porcentaje de condonación otorgado (100%), queda EXENTO del pago del cuatrimestre {periodo_actual}.\n\n"
            "Para formalizar la beca, debe realizar lo siguiente:\n\n"
            f"a) Conforme al proceso de reinscripción del cuatrimestre {periodo_actual}, el día {fecha_reinscripcion} "
            "como única fecha, deberá entregar el comprobante fiscal del seguro escolar en el área de tesorería.\n"
            "b) Presentarse en el Departamento de Servicios Escolares para la formalización de la beca y entrega de su "
            "formato de reinscripción.\n\n"
            f"IMPORTANTE: se solicita atentamente respetar la fecha correspondiente de reinscripción establecida en el "
            f"calendario: {fecha_reinscripcion}.\n\n"
            "En caso de tener alguna duda o comentario, quedo a sus órdenes.\n\n"
            "Saludos cordiales.\n"
            "Departamento de Becas · Universidad Tecnológica de Oriental"
        )
        return subject, body

    subject = f"Resultado Beca Institucional (Condonación {pct_txt}) · Periodo {periodo_actual} · {folio}"
    body = (
        f"Estimada/o Beneficiaria/o ({student_name})\n"
        f"Beca Institucional ({modalidad_label})\n"
        f"Folio: {folio}\n"
        f"Periodo {periodo_actual}\n\n"
        "Presente\n\n"
        "En seguimiento a la obtención de la Beca Institucional, se informa que debe realizar el siguiente procedimiento "
        "para la formalización de la beca, la cual será aplicable únicamente sobre el pago de la cuota escolar "
        f"correspondiente al cuatrimestre {periodo_actual}.\n\n"
        f"Detalle asignado: Condonación del {pct_txt}.\n"
        f"{pagar_txt}"
        f"{monto_txt}\n"
        "1. Una vez publicado el listado de resultados, las y los becarios recibirán la orden de cobro a través de su "
        "correo electrónico institucional, posteriormente, deberán realizar el pago correspondiente.\n"
        f"2. De acuerdo al proceso de reinscripción del cuatrimestre {periodo_actual}, el día {fecha_reinscripcion}, "
        "como única fecha, deberá entregar el comprobante fiscal en el área de Tesorería.\n"
        "3. Por último, deberán presentarse en el Departamento de Servicios Escolares para realizar la formalización de "
        "la beca y entregar su formato de reinscripción.\n\n"
        "IMPORTANTE: La orden de cobro será emitida por una sola ocasión y tendrá una vigencia de 24 horas. Una vez "
        "recibida, deberán realizar el pago dentro de dicho periodo. En caso de que la orden de cobro caduque, la beca "
        "será CANCELADA. Asimismo, se exhorta atentamente a respetar la fecha correspondiente para realizar su "
        f"reinscripción, de acuerdo con el calendario establecido ({fecha_reinscripcion}), así como a permanecer "
        "pendientes de su correo electrónico institucional.\n\n"
        "En caso de tener alguna duda o comentario, quedo a sus órdenes.\n\n"
        "Saludos cordiales.\n"
        "Departamento de Becas · Universidad Tecnológica de Oriental"
    )
    return subject, body


def build_rejection_email(
    student_name: str,
    folio: str,
    modalidad_label: str,
    periodo_actual: str,
    committee_notes: str,
) -> tuple[str, str]:
    subject = f"Resultado de Solicitud de Beca · Periodo {periodo_actual} · {folio}"
    body = (
        f"Estimada/o Aspirante ({student_name})\n"
        f"Beca Institucional ({modalidad_label})\n"
        f"Folio: {folio}\n"
        f"Periodo {periodo_actual}\n\n"
        "Presente\n\n"
        "Por medio del presente se informa el resultado emitido respecto a su solicitud de beca institucional para "
        f"el periodo {periodo_actual}.\n\n"
        "Dictamen: Solicitud no aprobada en este periodo.\n"
        f"Observaciones: {committee_notes}\n\n"
        "En caso de tener alguna duda o comentario, quedo a sus órdenes en el área de Becas.\n\n"
        "Saludos cordiales.\n"
        "Departamento de Becas · Universidad Tecnológica de Oriental"
    )
    return subject, body


def build_doc_observation_email(
    student_name: str,
    folio: str,
    doc_name: str,
    observation: str,
    authorized: bool,
) -> tuple[str, str]:
    subject = f"Observación en documentación de beca · Folio {folio}"
    auth_line = (
        "La responsable de Becas autorizó la edición de tu documentación únicamente para corregir este archivo desde el portal.\n"
        if authorized
        else "Por favor consulta las observaciones registradas en tu expediente.\n"
    )
    body = (
        f"Estimada/o Estudiante ({student_name})\n"
        f"Folio: {folio}\n\n"
        "Presente\n\n"
        f"Durante la revisión de tu expediente se detectó una observación en el documento '{doc_name}':\n"
        f"Motivo: {observation}\n\n"
        f"{auth_line}\n"
        "Ingresa al módulo de Becas -> Mis solicitudes -> Ver expediente para revisar el detalle.\n\n"
        "Saludos cordiales.\n"
        "Departamento de Becas · Universidad Tecnológica de Oriental"
    )
    return subject, body


def build_payment_order_email(
    student_name: str,
    folio: str,
    folio_orden: str,
    periodo: str,
    amount: float,
    fecha_reinscripcion: str,
    has_attachment: bool,
) -> tuple[str, str]:
    subject = f"Orden de cobro de Beca Institucional · {folio_orden} · {folio}"
    att_txt = (
        "Se adjunta a este correo el archivo PDF de tu orden de cobro emitida.\n\n"
        if has_attachment
        else "Puedes consultar los detalles de tu orden en el portal institucional en la sección Órdenes de cobro.\n\n"
    )
    body = (
        f"Estimada/o Beneficiaria/o ({student_name})\n"
        f"Folio de beca: {folio}\n"
        f"Folio de orden: {folio_orden}\n"
        f"Periodo: {periodo}\n\n"
        "Presente\n\n"
        f"El área de Tesorería ha emitido tu orden de cobro por un monto de ${amount:,.2f} MXN.\n"
        f"{att_txt}"
        "IMPORTANTE: La orden de cobro será emitida por una sola ocasión y tendrá una vigencia de 24 horas. "
        "Una vez recibida, deberás realizar el pago dentro de dicho periodo. En caso de que la orden caduque, "
        f"la beca será CANCELADA. Recuerda entregar tu comprobante fiscal en Tesorería el {fecha_reinscripcion}.\n\n"
        "Saludos cordiales.\n"
        "Área de Tesorería (con copia a Departamento de Becas) · Universidad Tecnológica de Oriental"
    )
    return subject, body
