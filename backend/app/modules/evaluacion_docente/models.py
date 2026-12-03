from datetime import datetime

from sqlalchemy import (
    Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func,
)
from sqlalchemy.orm import Mapped, mapped_column
from ...core.database import Base
from ...core.models import now


class Questionnaire(Base):
    __tablename__ = "evaluation_questionnaires"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(150))
    version: Mapped[int] = mapped_column(Integer, default=1)
    definition: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    __table_args__ = (UniqueConstraint("title", "version", name="one_questionnaire_version"),)


class Period(Base):
    __tablename__ = "evaluation_periods"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(150))
    questionnaire_id: Mapped[int] = mapped_column(ForeignKey("evaluation_questionnaires.id"))
    start_date: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    end_date: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20), default="borrador")
    minimum_responses: Mapped[int] = mapped_column(Integer)
    performance_ranges: Mapped[str | None] = mapped_column(Text, nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Assignment(Base):
    __tablename__ = "evaluation_assignments"

    id: Mapped[int] = mapped_column(primary_key=True)

    period_id: Mapped[int] = mapped_column(
        ForeignKey("evaluation_periods.id"),
        index=True,
    )

    student_id: Mapped[str] = mapped_column(
        ForeignKey("users.id"),
        index=True,
    )

    teacher_id: Mapped[str] = mapped_column(
        ForeignKey("users.id"),
        index=True,
    )

    subject: Mapped[str] = mapped_column(String(150))

    group_name: Mapped[str | None] = mapped_column(
            String(80),
            nullable=True,
        )
    group_id: Mapped[int | None] = mapped_column(
        ForeignKey(
            "academic_groups.id",
            name="fk_evaluation_assignments_group",
        ),
        nullable=True,
        index=True,
    )

    __table_args__ = (
        UniqueConstraint(
            "period_id",
            "student_id",
            "teacher_id",
            "subject",
            name="one_evaluation_assignment",
        ),
    )

class Submission(Base):
    __tablename__ = "evaluation_submissions"
    id: Mapped[int] = mapped_column(primary_key=True)
    assignment_id: Mapped[int] = mapped_column(ForeignKey("evaluation_assignments.id"), unique=True)
    answers: Mapped[str] = mapped_column(Text)
    comment: Mapped[str] = mapped_column(Text, default="")
    public_comment: Mapped[str] = mapped_column(Text, default="")
    comment_reviewed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class ImprovementPlan(Base):
    __tablename__ = "evaluation_improvement_plans"

    id: Mapped[int] = mapped_column(primary_key=True)

    period_id: Mapped[int] = mapped_column(
        ForeignKey("evaluation_periods.id")
    )

    teacher_id: Mapped[str] = mapped_column(
        ForeignKey("users.id")
    )

    # Área de oportunidad identificada
    opportunity_area: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    # Acción acordada
    action: Mapped[str] = mapped_column(Text)

    # Responsable del cumplimiento
    responsible: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True,
    )

    # Fecha de implementación
    implementation_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Fecha acordada para el seguimiento
    due_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True)
    )

    # Evidencia esperada por Dirección Académica
    expected_evidence: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    # Evidencia entregada por el docente
    evidence: Mapped[str] = mapped_column(
        Text,
        default="",
    )

    # Observaciones de Dirección Académica
    review_notes: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    # Fecha de revisión
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Estado de cumplimiento
    status: Mapped[str] = mapped_column(
        String(20),
        default="pendiente",
    )

    version: Mapped[int] = mapped_column(
        Integer,
        default=1,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=now,
    )

    __table_args__ = (
        UniqueConstraint(
            "period_id",
            "teacher_id",
            name="one_evaluation_plan",
        ),
    )

class AcademicGroup(Base):
    __tablename__ = "academic_groups"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    career: Mapped[str] = mapped_column(String(150))
    academic_term: Mapped[str] = mapped_column(String(50))
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    previous_group_id: Mapped[int | None] = mapped_column(ForeignKey("academic_groups.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, server_default=func.now())
    __table_args__ = (
        UniqueConstraint("name", "career", "academic_term", name="unique_academic_group_career_term"),
    )


class GroupEnrollment(Base):
    __tablename__ = "group_enrollments"
    id: Mapped[int] = mapped_column(primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("academic_groups.id"), index=True)
    student_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    enrolled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=now, nullable=True)
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    withdrawal_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    __table_args__ = (
        UniqueConstraint("group_id", "student_id", name="unique_group_student"),
    )


class GroupSubject(Base):
    __tablename__ = "group_subjects"
    id: Mapped[int] = mapped_column(primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("academic_groups.id"), index=True)
    teacher_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    subject: Mapped[str] = mapped_column(String(150))
    __table_args__ = (
        UniqueConstraint("group_id", "teacher_id", "subject", name="unique_group_teacher_subject"),
    )


class AcademicFeedback(Base):
    __tablename__ = "evaluation_academic_feedback"
    id: Mapped[int] = mapped_column(primary_key=True)
    period_id: Mapped[int] = mapped_column(ForeignKey("evaluation_periods.id"))
    teacher_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    feedback: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    __table_args__ = (
        UniqueConstraint("period_id", "teacher_id", name="one_academic_feedback_per_teacher_period"),
    )

# ===== ALMACENAMIENTO DE ANÁLISIS DE INTELIGENCIA ARTIFICIAL =====

class EvaluationAIAnalysis(Base):
    """Almacena los análisis de IA por docente, periodo y configuración."""

    __tablename__ = "evaluation_ai_analyses"

    id: Mapped[int] = mapped_column(primary_key=True)

    # Periodo académico evaluado
    period_id: Mapped[int] = mapped_column(
        ForeignKey("evaluation_periods.id"),
        index=True,
    )

    # Docente evaluado
    teacher_id: Mapped[str] = mapped_column(
        ForeignKey("users.id"),
        index=True,
    )

    # Proveedor utilizado realmente: groq u ollama
    provider: Mapped[str] = mapped_column(
        String(30),
    )

    # Modelo utilizado para generar el análisis
    model: Mapped[str] = mapped_column(
        String(150),
    )

    # Versión del motor y sus instrucciones
    analysis_version: Mapped[str] = mapped_column(
        String(50),
    )

    # Huella SHA-256 de los datos analizados
    input_hash: Mapped[str] = mapped_column(
        String(64),
    )

    # Resultado estructurado del análisis en JSON
    result: Mapped[str] = mapped_column(
        Text,
    )

    # Cantidad de comentarios analizados
    comment_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
    )

    # Fecha de generación del análisis
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=now,
        server_default=func.now(),
    )

    # Fecha de actualización del análisis
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=now,
        onupdate=now,
        server_default=func.now(),
    )

    # Evitar análisis duplicados con la misma configuración y datos
    __table_args__ = (
        UniqueConstraint(
            "period_id",
            "teacher_id",
            "provider",
            "model",
            "analysis_version",
            "input_hash",
            name="unique_evaluation_ai_analysis",
        ),
    )