from __future__ import annotations

from datetime import UTC, date, datetime
from uuid import uuid4

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship as orm_relationship
from sqlalchemy.types import JSON

from app.db import Base


def _timestamp() -> datetime:
    return datetime.now(UTC)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_timestamp)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_timestamp, onupdate=_timestamp)


class User(TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("username", name="uq_users_username"),
        Index("ix_users_role", "role"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    username: Mapped[str] = mapped_column(String(50), nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(16), default="navigator", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    failed_login_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    activity_events: Mapped[list["ActivityEvent"]] = orm_relationship(back_populates="actor")


class ActivityEvent(Base):
    __tablename__ = "activity_events"
    __table_args__ = (
        Index("ix_activity_events_created_at", "created_at"),
        Index("ix_activity_events_actor_user_id", "actor_user_id"),
        Index("ix_activity_events_action", "action"),
        Index("ix_activity_events_care_case_id", "care_case_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    actor_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    actor_username: Mapped[str] = mapped_column(String(50), nullable=False, default="system")
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(32), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    care_case_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    details: Mapped[dict[str, object]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_timestamp)

    actor: Mapped[User | None] = orm_relationship(back_populates="activity_events")


class CareCase(TimestampMixin, Base):
    __tablename__ = "care_cases"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    care_recipient_name: Mapped[str] = mapped_column(String(120), nullable=False)
    care_recipient_age: Mapped[int] = mapped_column(Integer, nullable=False)
    primary_contact_name: Mapped[str] = mapped_column(String(120), nullable=False)
    primary_contact_email: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    primary_contact_phone: Mapped[str] = mapped_column(String(40), default="", nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="active", nullable=False)
    care_level: Mapped[str] = mapped_column(String(24), default="moderate", nullable=False)
    living_setting: Mapped[str] = mapped_column(String(24), default="at_home", nullable=False)
    city: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    state_province: Mapped[str] = mapped_column(String(40), default="", nullable=False)
    conditions_summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    goals: Mapped[str] = mapped_column(Text, default="", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)

    support_members: Mapped[list["SupportMember"]] = orm_relationship(
        back_populates="care_case",
        cascade="all, delete-orphan",
        order_by="SupportMember.created_at",
    )
    tasks: Mapped[list["CareTask"]] = orm_relationship(
        back_populates="care_case",
        cascade="all, delete-orphan",
        order_by="CareTask.created_at",
    )
    appointments: Mapped[list["Appointment"]] = orm_relationship(
        back_populates="care_case",
        cascade="all, delete-orphan",
        order_by="Appointment.scheduled_for",
    )
    medications: Mapped[list["Medication"]] = orm_relationship(
        back_populates="care_case",
        cascade="all, delete-orphan",
        order_by="Medication.created_at",
    )
    guidance_runs: Mapped[list["GuidanceRun"]] = orm_relationship(
        back_populates="care_case",
        cascade="all, delete-orphan",
        order_by="desc(GuidanceRun.created_at)",
    )


class SupportMember(TimestampMixin, Base):
    __tablename__ = "support_members"
    __table_args__ = (
        Index("ix_support_members_care_case_id", "care_case_id"),
        UniqueConstraint("care_case_id", "name", "support_role", name="uq_support_member_identity"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    care_case_id: Mapped[str] = mapped_column(ForeignKey("care_cases.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    relationship: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    support_role: Mapped[str] = mapped_column(String(80), nullable=False)
    email: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    phone: Mapped[str] = mapped_column(String(40), default="", nullable=False)
    preferred_contact_method: Mapped[str] = mapped_column(String(16), default="phone", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)

    care_case: Mapped[CareCase] = orm_relationship(back_populates="support_members")


class CareTask(TimestampMixin, Base):
    __tablename__ = "care_tasks"
    __table_args__ = (
        Index("ix_care_tasks_care_case_id", "care_case_id"),
        Index("ix_care_tasks_due_at", "due_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    care_case_id: Mapped[str] = mapped_column(ForeignKey("care_cases.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(24), default="care_coordination", nullable=False)
    priority: Mapped[str] = mapped_column(String(16), default="medium", nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="todo", nullable=False)
    owner_name: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)

    care_case: Mapped[CareCase] = orm_relationship(back_populates="tasks")


class Appointment(TimestampMixin, Base):
    __tablename__ = "appointments"
    __table_args__ = (
        Index("ix_appointments_care_case_id", "care_case_id"),
        Index("ix_appointments_scheduled_for", "scheduled_for"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    care_case_id: Mapped[str] = mapped_column(ForeignKey("care_cases.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    provider_name: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    specialty: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    scheduled_for: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    location: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="scheduled", nullable=False)
    follow_up_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    prep_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    follow_up_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)

    care_case: Mapped[CareCase] = orm_relationship(back_populates="appointments")


class Medication(TimestampMixin, Base):
    __tablename__ = "medications"
    __table_args__ = (
        Index("ix_medications_care_case_id", "care_case_id"),
        Index("ix_medications_refill_due_date", "refill_due_date"),
        UniqueConstraint("care_case_id", "name", "dosage", name="uq_medication_identity"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    care_case_id: Mapped[str] = mapped_column(ForeignKey("care_cases.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    dosage: Mapped[str] = mapped_column(String(80), nullable=False)
    schedule: Mapped[str] = mapped_column(String(120), nullable=False)
    prescribed_for: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    pharmacy: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    refill_due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    adherence_risk: Mapped[str] = mapped_column(String(16), default="low", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)

    care_case: Mapped[CareCase] = orm_relationship(back_populates="medications")


class GuidanceRun(Base):
    __tablename__ = "guidance_runs"
    __table_args__ = (Index("ix_guidance_runs_care_case_id", "care_case_id"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    care_case_id: Mapped[str] = mapped_column(ForeignKey("care_cases.id", ondelete="CASCADE"), nullable=False)
    risk_level: Mapped[str] = mapped_column(String(16), nullable=False)
    caregiver_burden_score: Mapped[float] = mapped_column(nullable=False)
    care_continuity_score: Mapped[float] = mapped_column(nullable=False)
    medication_readiness_score: Mapped[float] = mapped_column(nullable=False)
    executive_summary: Mapped[str] = mapped_column(Text, nullable=False)
    recommended_actions: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    alert_flags: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    care_plan_markdown: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_timestamp)

    care_case: Mapped[CareCase] = orm_relationship(back_populates="guidance_runs")
