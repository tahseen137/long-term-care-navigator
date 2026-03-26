from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from app.models import CareCase
from app.schemas import GuidanceSummary, ScoreBreakdown


def _now() -> datetime:
    return datetime.now(UTC)


def _coerce_datetime(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _days_until(target: date | None) -> int | None:
    if target is None:
        return None
    return (target - _now().date()).days


def _overdue_task_count(care_case: CareCase) -> int:
    now = _now()
    return sum(
        1
        for task in care_case.tasks
        if task.status != "done" and _coerce_datetime(task.due_at) and _coerce_datetime(task.due_at) < now
    )


def _upcoming_appointment_count(care_case: CareCase, *, within_days: int = 7) -> int:
    now = _now()
    horizon = now + timedelta(days=within_days)
    return sum(
        1
        for appointment in care_case.appointments
        if (scheduled_for := _coerce_datetime(appointment.scheduled_for)) and now <= scheduled_for <= horizon and appointment.status == "scheduled"
    )


def _medications_needing_refill(care_case: CareCase, *, within_days: int = 10) -> int:
    count = 0
    for medication in care_case.medications:
        days = _days_until(medication.refill_due_date)
        if days is not None and days <= within_days:
            count += 1
    return count


def _medication_high_risk_count(care_case: CareCase) -> int:
    return sum(1 for medication in care_case.medications if medication.adherence_risk == "high")


def _follow_up_gap_count(care_case: CareCase) -> int:
    return sum(
        1
        for appointment in care_case.appointments
        if appointment.follow_up_required and appointment.status != "follow_up_needed" and not appointment.follow_up_notes.strip()
    )


def generate_guidance_summary(care_case: CareCase) -> GuidanceSummary:
    overdue_tasks = _overdue_task_count(care_case)
    open_tasks = sum(1 for task in care_case.tasks if task.status != "done")
    urgent_tasks = sum(1 for task in care_case.tasks if task.priority == "urgent" and task.status != "done")
    upcoming_appointments = _upcoming_appointment_count(care_case)
    refill_soon = _medications_needing_refill(care_case)
    high_risk_medications = _medication_high_risk_count(care_case)
    follow_up_gaps = _follow_up_gap_count(care_case)

    caregiver_burden = max(0.0, min(100.0, 35 + (open_tasks * 4) + (overdue_tasks * 10) + (urgent_tasks * 12)))
    if care_case.care_level in {"high_touch", "memory_support"}:
        caregiver_burden = min(100.0, caregiver_burden + 8)

    care_continuity = max(0.0, 92 - (overdue_tasks * 8) - (follow_up_gaps * 12) - (0 if upcoming_appointments else 5))
    if care_case.living_setting == "skilled_nursing":
        care_continuity = min(100.0, care_continuity + 4)

    medication_readiness = max(0.0, 94 - (refill_soon * 11) - (high_risk_medications * 9))

    alert_flags: list[str] = []
    if overdue_tasks:
        alert_flags.append(f"{overdue_tasks} overdue care task(s) need attention.")
    if urgent_tasks:
        alert_flags.append(f"{urgent_tasks} urgent task(s) are still open.")
    if refill_soon:
        alert_flags.append(f"{refill_soon} medication refill(s) are due within 10 days.")
    if high_risk_medications:
        alert_flags.append(f"{high_risk_medications} medication(s) carry high adherence risk.")
    if follow_up_gaps:
        alert_flags.append(f"{follow_up_gaps} appointment(s) need follow-up planning.")
    if not care_case.support_members:
        alert_flags.append("No support contacts are documented for this care case.")

    if caregiver_burden >= 80 or len(alert_flags) >= 4:
        risk_level = "urgent"
    elif caregiver_burden >= 55 or len(alert_flags) >= 2:
        risk_level = "watch"
    else:
        risk_level = "stable"

    recommended_actions: list[str] = []
    if overdue_tasks:
        recommended_actions.append("Clear overdue tasks first and reassign owners where accountability is unclear.")
    if refill_soon or high_risk_medications:
        recommended_actions.append("Confirm medication refills and adherence routines with the pharmacy or primary caregiver.")
    if upcoming_appointments:
        recommended_actions.append("Prepare appointment logistics, questions, and transportation for the next 7 days.")
    if follow_up_gaps:
        recommended_actions.append("Document follow-up owners and deadlines after recent visits.")
    if not care_case.support_members:
        recommended_actions.append("Add at least one backup support contact to reduce single-caregiver risk.")
    if not recommended_actions:
        recommended_actions.append("Maintain the current plan and review the case after the next appointment or major change.")

    summary = (
        f"{care_case.care_recipient_name}'s case is currently {risk_level}. "
        f"There are {open_tasks} open task(s), {upcoming_appointments} appointment(s) in the next week, "
        f"and {len(care_case.medications)} tracked medication(s)."
    )
    if care_case.goals:
        summary += f" Current goals center on {care_case.goals[:140]}."

    return GuidanceSummary(
        risk_level=risk_level,  # type: ignore[arg-type]
        score_breakdown=ScoreBreakdown(
            caregiver_burden=round(caregiver_burden, 1),
            care_continuity=round(care_continuity, 1),
            medication_readiness=round(medication_readiness, 1),
        ),
        executive_summary=summary,
        alert_flags=alert_flags,
        recommended_actions=recommended_actions[:5],
        care_plan_markdown="",
    )
