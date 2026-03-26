"""Initial long-term care navigator schema.

Revision ID: 20260326_01
Revises:
Create Date: 2026-03-26 15:30:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "20260326_01"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("username", sa.String(length=50), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("failed_login_attempts", sa.Integer(), nullable=False),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("username", name="uq_users_username"),
    )
    op.create_index("ix_users_role", "users", ["role"], unique=False)

    op.create_table(
        "activity_events",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("actor_user_id", sa.String(length=36), nullable=True),
        sa.Column("actor_username", sa.String(length=50), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("entity_type", sa.String(length=32), nullable=False),
        sa.Column("entity_id", sa.String(length=36), nullable=True),
        sa.Column("care_case_id", sa.String(length=36), nullable=True),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_activity_events_action", "activity_events", ["action"], unique=False)
    op.create_index("ix_activity_events_actor_user_id", "activity_events", ["actor_user_id"], unique=False)
    op.create_index("ix_activity_events_care_case_id", "activity_events", ["care_case_id"], unique=False)
    op.create_index("ix_activity_events_created_at", "activity_events", ["created_at"], unique=False)

    op.create_table(
        "care_cases",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=140), nullable=False),
        sa.Column("care_recipient_name", sa.String(length=120), nullable=False),
        sa.Column("care_recipient_age", sa.Integer(), nullable=False),
        sa.Column("primary_contact_name", sa.String(length=120), nullable=False),
        sa.Column("primary_contact_email", sa.String(length=160), nullable=False),
        sa.Column("primary_contact_phone", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("care_level", sa.String(length=24), nullable=False),
        sa.Column("living_setting", sa.String(length=24), nullable=False),
        sa.Column("city", sa.String(length=80), nullable=False),
        sa.Column("state_province", sa.String(length=40), nullable=False),
        sa.Column("conditions_summary", sa.Text(), nullable=False),
        sa.Column("goals", sa.Text(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "support_members",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("care_case_id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("relationship", sa.String(length=80), nullable=False),
        sa.Column("support_role", sa.String(length=80), nullable=False),
        sa.Column("email", sa.String(length=160), nullable=False),
        sa.Column("phone", sa.String(length=40), nullable=False),
        sa.Column("preferred_contact_method", sa.String(length=16), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["care_case_id"], ["care_cases.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("care_case_id", "name", "support_role", name="uq_support_member_identity"),
    )
    op.create_index("ix_support_members_care_case_id", "support_members", ["care_case_id"], unique=False)

    op.create_table(
        "care_tasks",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("care_case_id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("category", sa.String(length=24), nullable=False),
        sa.Column("priority", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("owner_name", sa.String(length=120), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["care_case_id"], ["care_cases.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_care_tasks_care_case_id", "care_tasks", ["care_case_id"], unique=False)
    op.create_index("ix_care_tasks_due_at", "care_tasks", ["due_at"], unique=False)

    op.create_table(
        "appointments",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("care_case_id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("provider_name", sa.String(length=120), nullable=False),
        sa.Column("specialty", sa.String(length=80), nullable=False),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=False),
        sa.Column("location", sa.String(length=160), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("follow_up_required", sa.Boolean(), nullable=False),
        sa.Column("prep_notes", sa.Text(), nullable=False),
        sa.Column("follow_up_notes", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["care_case_id"], ["care_cases.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_appointments_care_case_id", "appointments", ["care_case_id"], unique=False)
    op.create_index("ix_appointments_scheduled_for", "appointments", ["scheduled_for"], unique=False)

    op.create_table(
        "medications",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("care_case_id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("dosage", sa.String(length=80), nullable=False),
        sa.Column("schedule", sa.String(length=120), nullable=False),
        sa.Column("prescribed_for", sa.String(length=160), nullable=False),
        sa.Column("pharmacy", sa.String(length=120), nullable=False),
        sa.Column("refill_due_date", sa.Date(), nullable=True),
        sa.Column("adherence_risk", sa.String(length=16), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["care_case_id"], ["care_cases.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("care_case_id", "name", "dosage", name="uq_medication_identity"),
    )
    op.create_index("ix_medications_care_case_id", "medications", ["care_case_id"], unique=False)
    op.create_index("ix_medications_refill_due_date", "medications", ["refill_due_date"], unique=False)

    op.create_table(
        "guidance_runs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("care_case_id", sa.String(length=36), nullable=False),
        sa.Column("risk_level", sa.String(length=16), nullable=False),
        sa.Column("caregiver_burden_score", sa.Float(), nullable=False),
        sa.Column("care_continuity_score", sa.Float(), nullable=False),
        sa.Column("medication_readiness_score", sa.Float(), nullable=False),
        sa.Column("executive_summary", sa.Text(), nullable=False),
        sa.Column("recommended_actions", sa.JSON(), nullable=False),
        sa.Column("alert_flags", sa.JSON(), nullable=False),
        sa.Column("care_plan_markdown", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["care_case_id"], ["care_cases.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_guidance_runs_care_case_id", "guidance_runs", ["care_case_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_guidance_runs_care_case_id", table_name="guidance_runs")
    op.drop_table("guidance_runs")

    op.drop_index("ix_medications_refill_due_date", table_name="medications")
    op.drop_index("ix_medications_care_case_id", table_name="medications")
    op.drop_table("medications")

    op.drop_index("ix_appointments_scheduled_for", table_name="appointments")
    op.drop_index("ix_appointments_care_case_id", table_name="appointments")
    op.drop_table("appointments")

    op.drop_index("ix_care_tasks_due_at", table_name="care_tasks")
    op.drop_index("ix_care_tasks_care_case_id", table_name="care_tasks")
    op.drop_table("care_tasks")

    op.drop_index("ix_support_members_care_case_id", table_name="support_members")
    op.drop_table("support_members")

    op.drop_table("care_cases")

    op.drop_index("ix_activity_events_created_at", table_name="activity_events")
    op.drop_index("ix_activity_events_care_case_id", table_name="activity_events")
    op.drop_index("ix_activity_events_actor_user_id", table_name="activity_events")
    op.drop_index("ix_activity_events_action", table_name="activity_events")
    op.drop_table("activity_events")

    op.drop_index("ix_users_role", table_name="users")
    op.drop_table("users")
