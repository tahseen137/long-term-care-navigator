from __future__ import annotations

from datetime import UTC, datetime

from app.models import Appointment, CareCase, CareTask, Medication
from app.schemas import GuidanceSummary


def _format_datetime(value: datetime | None) -> str:
    if value is None:
        return "Not scheduled"
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")


def _format_task_line(task: CareTask) -> str:
    return f"- {task.title} [{task.status}] owner: {task.owner_name or 'Unassigned'} due: {_format_datetime(task.due_at)}"


def _format_appointment_line(appointment: Appointment) -> str:
    provider = appointment.provider_name or "TBD provider"
    specialty = f" ({appointment.specialty})" if appointment.specialty else ""
    return f"- {appointment.title} with {provider}{specialty} on {_format_datetime(appointment.scheduled_for)} [{appointment.status}]"


def _format_medication_line(medication: Medication) -> str:
    refill = medication.refill_due_date.isoformat() if medication.refill_due_date else "No refill date"
    return f"- {medication.name} {medication.dosage} | {medication.schedule} | refill: {refill} | adherence risk: {medication.adherence_risk}"


def generate_care_plan_markdown(care_case: CareCase, guidance: GuidanceSummary) -> str:
    support_lines = [
        f"- {member.name} | {member.support_role} | {member.relationship or 'support contact'} | {member.preferred_contact_method}"
        for member in care_case.support_members
    ] or ["- No support contacts captured yet."]

    task_lines = [_format_task_line(task) for task in care_case.tasks] or ["- No tasks captured yet."]
    appointment_lines = [_format_appointment_line(item) for item in care_case.appointments] or ["- No appointments captured yet."]
    medication_lines = [_format_medication_line(item) for item in care_case.medications] or ["- No medications captured yet."]

    actions = [f"- {action}" for action in guidance.recommended_actions] or ["- No actions recommended yet."]
    alerts = [f"- {flag}" for flag in guidance.alert_flags] or ["- No active alerts."]

    return "\n".join(
        [
            f"# {care_case.title}",
            "",
            f"Care recipient: {care_case.care_recipient_name} ({care_case.care_recipient_age})",
            f"Primary contact: {care_case.primary_contact_name} | {care_case.primary_contact_email or 'No email'} | {care_case.primary_contact_phone or 'No phone'}",
            f"Status: {care_case.status} | Care level: {care_case.care_level} | Living setting: {care_case.living_setting}",
            f"Location: {', '.join(value for value in [care_case.city, care_case.state_province] if value) or 'Not provided'}",
            "",
            "## Executive summary",
            guidance.executive_summary,
            "",
            "## Alert flags",
            *alerts,
            "",
            "## Recommended next actions",
            *actions,
            "",
            "## Goals",
            care_case.goals or "No goals captured yet.",
            "",
            "## Conditions summary",
            care_case.conditions_summary or "No condition summary captured yet.",
            "",
            "## Support team",
            *support_lines,
            "",
            "## Tasks",
            *task_lines,
            "",
            "## Appointments",
            *appointment_lines,
            "",
            "## Medications",
            *medication_lines,
            "",
            "## Notes",
            care_case.notes or "No notes captured yet.",
        ]
    )
